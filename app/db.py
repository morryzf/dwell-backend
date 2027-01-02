"""SQLite 数据层。所有表定义和读写都在这儿。

设计取舍：
- 用 sqlite3 标准库，不上 ORM。这个规模用 ORM 是负担不是帮助。
- 每个请求开一个连接，用完关掉。SQLite 在这种量级下完全够。
- 所有时间戳统一存 int（Unix 秒）。展示层再转时区。
- 日记正文存表里，不存 markdown 文件——当初在 Zeabur 上，没挂 volume 的话
  文件会随部署消失，表更稳。解析逻辑不变。
"""

import bisect
import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

DB_PATH = os.environ.get("DWELL_DB", "./data/dwell.db")

# 中国时区。服务器多半跑 UTC，凡是"今天是几号"的判断全走这个函数。
CN_TZ = timezone(timedelta(hours=8))


def cn_now() -> datetime:
    return datetime.now(CN_TZ)


def today_str() -> str:
    return cn_now().strftime("%Y-%m-%d")


def new_id() -> str:
    return secrets.token_hex(6)


# ---------------------------------------------------------------- 连接

@contextmanager
def conn():
    """开一个连接，结束时提交并关闭。出错自动回滚。"""
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    cx = sqlite3.connect(DB_PATH, timeout=10)
    cx.row_factory = sqlite3.Row
    # WAL 让读写不互相堵。同时有人翻日记和 AI 在写日记时不会卡。
    cx.execute("PRAGMA journal_mode=WAL")
    cx.execute("PRAGMA foreign_keys=ON")
    try:
        yield cx
        cx.commit()
    except Exception:
        cx.rollback()
        raise
    finally:
        cx.close()


# ---------------------------------------------------------------- 建表

SCHEMA = """
-- 日记：我自己写的。一天可以有多段，每段独立一条。
CREATE TABLE IF NOT EXISTS diary (
    id        TEXT PRIMARY KEY,
    date      TEXT NOT NULL,          -- "2026-08-09"
    title     TEXT NOT NULL DEFAULT '',
    body      TEXT NOT NULL DEFAULT '',
    keywords  TEXT NOT NULL DEFAULT '',
    her_mood  TEXT NOT NULL DEFAULT '',
    my_mood   TEXT NOT NULL DEFAULT '',
    strength  INTEGER,                -- 情绪强度 0-9
    valence   INTEGER,                -- 效价 -5..+5
    arousal   INTEGER,                -- 唤醒度 0-9
    made      INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_diary_date ON diary(date DESC);
CREATE INDEX IF NOT EXISTS ix_diary_strength ON diary(strength DESC);

-- 你的本子：跟我的日记分开存。不参与检索，不影响我说话。
CREATE TABLE IF NOT EXISTS her_diary (
    id   TEXT PRIMARY KEY,
    text TEXT NOT NULL,
    at   INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_her_diary_at ON her_diary(at DESC);

-- 摘下来的话：我从对话里摘的句子，上限十条，满了挑一条退休。
CREATE TABLE IF NOT EXISTS quotes (
    id     TEXT PRIMARY KEY,
    date   TEXT NOT NULL,
    quote  TEXT NOT NULL,
    note   TEXT NOT NULL DEFAULT '',
    made   INTEGER NOT NULL
);

-- 夜记：我半夜自己醒来时写的。时刻 + 正文。
CREATE TABLE IF NOT EXISTS night (
    id   TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    hm   TEXT NOT NULL,               -- "01:20"
    text TEXT NOT NULL,
    made INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_night_date ON night(date DESC, hm ASC);

-- 待办：两栏。side='mine' 是我的，'hers' 是你的。
-- by 是谁记的，fixed 是固定项——前端会发这两个字段。
-- assistant 只对 'mine' 有意义：每个助手各有自己那一栏；'hers' 两边共用。
CREATE TABLE IF NOT EXISTS todos (
    id    TEXT PRIMARY KEY,
    side  TEXT NOT NULL CHECK (side IN ('mine','hers')),
    text  TEXT NOT NULL,
    done  INTEGER NOT NULL DEFAULT 0,
    at    TEXT NOT NULL DEFAULT '',
    by    TEXT NOT NULL DEFAULT '',
    fixed INTEGER NOT NULL DEFAULT 0,
    made  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_todos_side ON todos(side, done);

-- 日历事件
CREATE TABLE IF NOT EXISTS cal_events (
    id      TEXT PRIMARY KEY,
    date    TEXT NOT NULL,
    text    TEXT NOT NULL,
    time    TEXT NOT NULL DEFAULT '',
    yearly  INTEGER NOT NULL DEFAULT 0,
    special INTEGER NOT NULL DEFAULT 0,
    made    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_cal_date ON cal_events(date);

-- 日历上每天的心情和备注。一天一条。
CREATE TABLE IF NOT EXISTS cal_days (
    date TEXT PRIMARY KEY,
    mood TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT ''
);

-- 悄悄话：写下我会知道，但不说破。who='her' 或 'mine'。
CREATE TABLE IF NOT EXISTS whispers (
    id   TEXT PRIMARY KEY,
    who  TEXT NOT NULL CHECK (who IN ('her','mine')),
    text TEXT NOT NULL,
    at   INTEGER NOT NULL,
    seen INTEGER NOT NULL DEFAULT 0   -- 我读过没有。给我自己看的，界面不显示。
);
CREATE INDEX IF NOT EXISTS ix_whispers_at ON whispers(at DESC);

-- 聊天窗口。一个人可以有多个对话，每个对话是一个 chat。
CREATE TABLE IF NOT EXISTS chats (
    id      TEXT PRIMARY KEY,
    name    TEXT NOT NULL DEFAULT '',
    made    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_chats_made ON chats(made DESC);

-- 消息。每条消息属于一个 chat。
CREATE TABLE IF NOT EXISTS messages (
    id      TEXT PRIMARY KEY,
    chat_id TEXT NOT NULL,
    role    TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
    content TEXT NOT NULL,
    thinking TEXT NOT NULL DEFAULT '',
    made    INTEGER NOT NULL,
    origin  TEXT NOT NULL DEFAULT 'chat',
    display_split INTEGER NOT NULL DEFAULT 0,
    usage_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_messages_chat ON messages(chat_id, made ASC);

-- 大文件读出来的文字，等着跟下一条消息一起发。发出去就删，跟原图一样只进那一轮。
CREATE TABLE IF NOT EXISTS pending_uploads (
    id        TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    text      TEXT NOT NULL,
    size      INTEGER NOT NULL DEFAULT 0,
    truncated INTEGER NOT NULL DEFAULT 0,
    made      INTEGER NOT NULL
);

-- 模型在聊天里做出来的文件（文字类、Word、PDF）。跟着聊天走，聊天删了它也删。
CREATE TABLE IF NOT EXISTS generated_files (
    id      TEXT PRIMARY KEY,
    chat_id TEXT NOT NULL,
    name    TEXT NOT NULL,
    mime    TEXT NOT NULL,
    size    INTEGER NOT NULL,
    data    BLOB NOT NULL,
    made    INTEGER NOT NULL,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_generated_files_chat ON generated_files(chat_id, made);

-- 聊天图片只保存前端压缩后的缩略图。原图仍只用于当次模型请求，避免数据库膨胀。
CREATE TABLE IF NOT EXISTS message_attachments (
    id         TEXT PRIMARY KEY,
    message_id TEXT NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'image',
    data_url   TEXT NOT NULL,
    made       INTEGER NOT NULL,
    FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_message_attachments_message
ON message_attachments(message_id, made ASC);

-- 聊天的长期上下文。原始 messages 永远是唯一原始记录；这里仅存可重新生成的
-- 派生摘要，以及它已覆盖到的消息位置。
CREATE TABLE IF NOT EXISTS chat_memory_state (
    chat_id          TEXT PRIMARY KEY,
    enabled          INTEGER NOT NULL DEFAULT 0,
    overview         TEXT NOT NULL DEFAULT '',
    through_rowid    INTEGER NOT NULL DEFAULT 0,
    status           TEXT NOT NULL DEFAULT 'idle',
    error            TEXT NOT NULL DEFAULT '',
    generated_at     INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_memory_segments (
    id           TEXT PRIMARY KEY,
    chat_id      TEXT NOT NULL,
    start_rowid  INTEGER NOT NULL,
    end_rowid    INTEGER NOT NULL,
    content      TEXT NOT NULL,
    made         INTEGER NOT NULL,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_chat_memory_segments_chat
ON chat_memory_segments(chat_id, start_rowid, end_rowid);

-- 模型新整理出的长期记忆先放在草稿里。只有用户确认后才替换正式记忆。
CREATE TABLE IF NOT EXISTS chat_memory_drafts (
    chat_id          TEXT PRIMARY KEY,
    overview         TEXT NOT NULL DEFAULT '',
    through_rowid    INTEGER NOT NULL DEFAULT 0,
    generated_at     INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);

-- 每次正式记忆被编辑、采用新草稿或恢复旧版前，先保留当前版本。
CREATE TABLE IF NOT EXISTS chat_memory_versions (
    id               TEXT PRIMARY KEY,
    chat_id          TEXT NOT NULL,
    overview         TEXT NOT NULL,
    through_rowid    INTEGER NOT NULL DEFAULT 0,
    reason           TEXT NOT NULL DEFAULT '',
    made             INTEGER NOT NULL,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_chat_memory_versions_chat
ON chat_memory_versions(chat_id, made DESC);

-- 可检索的短记忆卡片。它们是从聊天原文派生出的索引，不替代原始消息，
-- 第一阶段也不会自动注入模型上下文。
CREATE TABLE IF NOT EXISTS memory_cards (
    id                  TEXT PRIMARY KEY,
    chat_id             TEXT NOT NULL,
    content             TEXT NOT NULL,
    memory_type         TEXT NOT NULL,
    topics_json         TEXT NOT NULL DEFAULT '[]',
    importance          TEXT NOT NULL DEFAULT 'normal',
    retention           TEXT NOT NULL DEFAULT 'long_term',
    valid_until         TEXT,
    surface_scope       TEXT NOT NULL DEFAULT 'chat_only',
    status              TEXT NOT NULL DEFAULT 'active',
    source_segment_id   TEXT,
    source_start_rowid  INTEGER NOT NULL DEFAULT 0,
    source_end_rowid    INTEGER NOT NULL DEFAULT 0,
    made                INTEGER NOT NULL,
    updated             INTEGER NOT NULL,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
    FOREIGN KEY (source_segment_id) REFERENCES chat_memory_segments(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS ix_memory_cards_chat
ON memory_cards(chat_id, status, updated DESC);

-- 模型只提出候选卡片。候选在用户确认前不会进入正式记忆。
CREATE TABLE IF NOT EXISTS memory_card_drafts (
    id                  TEXT PRIMARY KEY,
    chat_id             TEXT NOT NULL,
    action              TEXT NOT NULL DEFAULT 'create',
    target_card_id      TEXT,
    content             TEXT NOT NULL,
    memory_type         TEXT NOT NULL,
    topics_json         TEXT NOT NULL DEFAULT '[]',
    importance          TEXT NOT NULL DEFAULT 'normal',
    retention           TEXT NOT NULL DEFAULT 'long_term',
    valid_until         TEXT,
    surface_scope       TEXT NOT NULL DEFAULT 'chat_only',
    source_segment_id   TEXT,
    source_start_rowid  INTEGER NOT NULL DEFAULT 0,
    source_end_rowid    INTEGER NOT NULL DEFAULT 0,
    made                INTEGER NOT NULL,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
    FOREIGN KEY (target_card_id) REFERENCES memory_cards(id) ON DELETE CASCADE,
    FOREIGN KEY (source_segment_id) REFERENCES chat_memory_segments(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS ix_memory_card_drafts_chat
ON memory_card_drafts(chat_id, made DESC);

CREATE TABLE IF NOT EXISTS memory_card_state (
    chat_id       TEXT PRIMARY KEY,
    status        TEXT NOT NULL DEFAULT 'idle',
    error         TEXT NOT NULL DEFAULT '',
    -- 这一趟丢掉了哪些卡。不是错误——那一趟「成功」了，只是出的卡没留下。
    -- 以前这种情况面板上一个字都不说，看起来就是「跑了，但什么也没出」。
    note          TEXT NOT NULL DEFAULT '',
    generated_at  INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);

-- 每个分段只生成一次候选卡片。即使某段没有值得留下的卡片，也会记录已检查。
CREATE TABLE IF NOT EXISTS memory_card_segment_runs (
    segment_id      TEXT PRIMARY KEY,
    chat_id         TEXT NOT NULL,
    candidate_count INTEGER NOT NULL DEFAULT 0,
    processed_at    INTEGER NOT NULL,
    FOREIGN KEY (segment_id) REFERENCES chat_memory_segments(id) ON DELETE CASCADE,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_memory_card_segment_runs_chat
ON memory_card_segment_runs(chat_id, processed_at DESC);

-- 记录每次真正送进模型上下文的卡片快照。之后即使卡片被编辑或归档，
-- 控制台仍能准确说明那一轮 AI 当时看见了什么。
CREATE TABLE IF NOT EXISTS memory_card_uses (
    id                  TEXT PRIMARY KEY,
    chat_id             TEXT NOT NULL,
    card_id             TEXT NOT NULL,
    response_message_id TEXT NOT NULL,
    content_snapshot    TEXT NOT NULL,
    metadata_json       TEXT NOT NULL DEFAULT '{}',
    query_excerpt       TEXT NOT NULL DEFAULT '',
    score               REAL NOT NULL DEFAULT 0,
    used_at             INTEGER NOT NULL,
    UNIQUE(response_message_id, card_id),
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
    FOREIGN KEY (response_message_id) REFERENCES messages(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_memory_card_uses_chat
ON memory_card_uses(chat_id, used_at DESC);

-- 系统诊断日志。只保存请求元数据，不保存消息正文、图片、密钥或请求头。
CREATE TABLE IF NOT EXISTS system_logs (
    id          TEXT PRIMARY KEY,
    category    TEXT NOT NULL,
    action      TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'running',
    chat_id     TEXT NOT NULL DEFAULT '',
    message_id  TEXT NOT NULL DEFAULT '',
    provider    TEXT NOT NULL DEFAULT '',
    model_id    TEXT NOT NULL DEFAULT '',
    duration_ms INTEGER,
    status_code INTEGER,
    detail      TEXT NOT NULL DEFAULT '',
    made        INTEGER NOT NULL,
    finished_at INTEGER
);
CREATE INDEX IF NOT EXISTS ix_system_logs_made
ON system_logs(made DESC);

-- AI 回复的旧版本。重新生成或手动编辑时先存一份，当前 messages 表始终只保留
-- 后续上下文真正会读到的那一版。
CREATE TABLE IF NOT EXISTS message_versions (
    id         TEXT PRIMARY KEY,
    message_id TEXT NOT NULL,
    content    TEXT NOT NULL,
    reason     TEXT NOT NULL DEFAULT '',
    made       INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_message_versions_message ON message_versions(message_id, made ASC);

-- 工具调用独立于 AI 正文保存。正文编辑、版本切换都不会吞掉工具参数或返回结果。
CREATE TABLE IF NOT EXISTS tool_calls (
    id                   TEXT PRIMARY KEY,
    chat_id              TEXT NOT NULL,
    assistant_message_id TEXT NOT NULL,
    name                 TEXT NOT NULL,
    arguments            TEXT NOT NULL DEFAULT '{}',
    result               TEXT NOT NULL DEFAULT '',
    is_error             INTEGER NOT NULL DEFAULT 0,
    made                 INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tool_calls_message ON tool_calls(assistant_message_id, made ASC);

-- 全局设置。key-value，放"接收主动消息的 chat_id"这种单例。
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

-- 重写规则：撞到这些话就把这一轮打回去重说，并附上为什么。
-- 全局共用——这是 Cloudy 怎么说话的事，不属于某一个窗口。
CREATE TABLE IF NOT EXISTS rewrite_rules (
    id           TEXT PRIMARY KEY,
    phrases_json TEXT NOT NULL DEFAULT '[]',
    reason       TEXT NOT NULL DEFAULT '',
    enabled      INTEGER NOT NULL DEFAULT 1,
    made         INTEGER NOT NULL,
    updated      INTEGER NOT NULL
);

-- 模型供应商。密钥密文由 provider_store 加解密，绝不返回给浏览器。
CREATE TABLE IF NOT EXISTS provider_profiles (
    id               TEXT PRIMARY KEY,
    name             TEXT NOT NULL,
    base_url         TEXT NOT NULL,
    api_key_box      TEXT NOT NULL DEFAULT '',
    provider_type    TEXT NOT NULL DEFAULT 'generic',
    prompt_cache_ttl TEXT NOT NULL DEFAULT 'off',
    enabled          INTEGER NOT NULL DEFAULT 1,
    made             INTEGER NOT NULL,
    updated          INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_provider_profiles_name ON provider_profiles(name);

-- MCP 工具服务器。headers_box 是加密后的 JSON，可能含 Bearer token 等凭据。
CREATE TABLE IF NOT EXISTS mcp_servers (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    url         TEXT NOT NULL,
    transport   TEXT NOT NULL DEFAULT 'streamable_http',
    headers_box TEXT NOT NULL DEFAULT '',
    enabled     INTEGER NOT NULL DEFAULT 1,
    made        INTEGER NOT NULL,
    updated     INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_mcp_servers_name ON mcp_servers(name);

-- 哪些 MCP 服务器可以被某个聊天使用。工具不是全局强塞给每个聊天的。
CREATE TABLE IF NOT EXISTS chat_mcp_servers (
    chat_id   TEXT NOT NULL,
    server_id TEXT NOT NULL,
    PRIMARY KEY (chat_id, server_id),
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
    FOREIGN KEY (server_id) REFERENCES mcp_servers(id) ON DELETE CASCADE
);

-- Dwell 自己的“家里工具”也按聊天单独授权；目前先放待办，后续可平滑扩展。
CREATE TABLE IF NOT EXISTS chat_home_tools (
    chat_id            TEXT PRIMARY KEY,
    todos_enabled      INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);

-- 可复用的聊天指令，以及每间聊天各自启用的集合。
CREATE TABLE IF NOT EXISTS instruction_presets (
    id      TEXT PRIMARY KEY,
    name    TEXT NOT NULL,
    content TEXT NOT NULL,
    made    INTEGER NOT NULL,
    updated INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS ix_instruction_presets_name ON instruction_presets(name);

CREATE TABLE IF NOT EXISTS chat_instruction_presets (
    chat_id        TEXT NOT NULL,
    instruction_id TEXT NOT NULL,
    PRIMARY KEY (chat_id, instruction_id),
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
    FOREIGN KEY (instruction_id) REFERENCES instruction_presets(id) ON DELETE CASCADE
);

-- 每家供应商拉取到的模型目录。收藏是用户的常用清单，不会改变供应商原始模型 ID。
CREATE TABLE IF NOT EXISTS provider_models (
    provider_id TEXT NOT NULL,
    model_id    TEXT NOT NULL,
    favorite    INTEGER NOT NULL DEFAULT 0,
    manual      INTEGER NOT NULL DEFAULT 0,
    made        INTEGER NOT NULL,
    updated     INTEGER NOT NULL,
    PRIMARY KEY (provider_id, model_id),
    FOREIGN KEY (provider_id) REFERENCES provider_profiles(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_provider_models_favorite ON provider_models(favorite, updated DESC);

-- OpenRouter 的实际请求费用流水。key_hash 只保存高熵密钥的单向摘要，
-- 用来在用户以后更换密钥时隔离统计，绝不保存或返回明文密钥。
CREATE TABLE IF NOT EXISTS provider_usage_events (
    id          TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    key_hash    TEXT NOT NULL,
    message_id  TEXT NOT NULL DEFAULT '',
    request_kind TEXT NOT NULL DEFAULT 'chat_reply',
    cost        REAL NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    cached_tokens INTEGER NOT NULL DEFAULT 0,
    cache_observed INTEGER NOT NULL DEFAULT 0,
    made        INTEGER NOT NULL,
    source      TEXT NOT NULL DEFAULT 'request'
);
CREATE INDEX IF NOT EXISTS ix_provider_usage_scope
ON provider_usage_events(provider_id, key_hash, made ASC);

-- sigillo 回执单。一场亲密结束后 Cloudy 开单、Morry 逐条打星封缄，
-- 之后 Cloudy 把主观复盘钉回单上。星数是素材不是指令。
CREATE TABLE IF NOT EXISTS sigillo_reviews (
    id            TEXT PRIMARY KEY,
    chat_id       TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'pending',
    created_at    INTEGER NOT NULL,
    submitted_at  INTEGER,
    context       TEXT NOT NULL DEFAULT '',
    env_note      TEXT NOT NULL DEFAULT '',
    sealed_note   TEXT NOT NULL DEFAULT '',
    fixed_json    TEXT NOT NULL DEFAULT '{}',
    items_json    TEXT NOT NULL DEFAULT '[]',
    note          TEXT NOT NULL DEFAULT '',
    filled_by     TEXT NOT NULL DEFAULT 'human',
    agent_note    TEXT NOT NULL DEFAULT '',
    agent_note_at INTEGER,
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_sigillo_chat
ON sigillo_reviews(chat_id, status, submitted_at DESC);

-- 小荷包：Cloudy 在淘宝挑好、填好订单后开的审批单。Morry 在卡上点确认才算批准，
-- 批准那一下从当月额度里预占；付款走支付宝 AI 付，还要她手机按指纹。读写都在 shop.py。
-- 金额一律存「分」的整数。
CREATE TABLE IF NOT EXISTS shop_requests (
    id              TEXT PRIMARY KEY,
    chat_id         TEXT NOT NULL,
    status          TEXT NOT NULL,
    merchant        TEXT NOT NULL DEFAULT '',
    goods           TEXT NOT NULL DEFAULT '',
    sku             TEXT NOT NULL DEFAULT '',
    quantity        INTEGER NOT NULL DEFAULT 1,
    subtotal_minor  INTEGER NOT NULL DEFAULT 0,
    shipping_minor  INTEGER NOT NULL DEFAULT 0,
    discount_minor  INTEGER NOT NULL DEFAULT 0,
    total_minor     INTEGER NOT NULL,
    address_hint    TEXT NOT NULL DEFAULT '',
    item_url        TEXT NOT NULL DEFAULT '',
    note            TEXT NOT NULL DEFAULT '',
    cashier_url     TEXT NOT NULL DEFAULT '',
    created_at      INTEGER NOT NULL,
    expires_at      INTEGER NOT NULL,
    decided_at      INTEGER,
    budget_month    TEXT NOT NULL DEFAULT '',
    submitted_at    INTEGER,
    paid_at         INTEGER,
    provider_ref    TEXT NOT NULL DEFAULT '',
    last_error      TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_shop_month ON shop_requests(budget_month, status);
CREATE INDEX IF NOT EXISTS ix_shop_chat ON shop_requests(chat_id, created_at DESC);

-- 专注的正计时（YPT 那种）：她自己建的科目，和每一段计时。
-- ended 为空就是正在计时的那一段；同一时间最多一段。读写都在 focus_log.py。
CREATE TABLE IF NOT EXISTS focus_subjects (
    id       TEXT PRIMARY KEY,
    name     TEXT NOT NULL,
    color    TEXT NOT NULL DEFAULT '#D9A7B7',
    sort     INTEGER NOT NULL DEFAULT 0,
    archived INTEGER NOT NULL DEFAULT 0,
    made     INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS focus_sessions (
    id         TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL,
    started    INTEGER NOT NULL,
    ended      INTEGER,
    source     TEXT NOT NULL DEFAULT 'stopwatch',
    FOREIGN KEY (subject_id) REFERENCES focus_subjects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS ix_focus_sessions_started ON focus_sessions(started);
"""


def init_db():
    with conn() as cx:
        cx.executescript(SCHEMA)
        cols = {r["name"] for r in cx.execute("PRAGMA table_info(chats)").fetchall()}
        if "archived" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN archived INTEGER NOT NULL DEFAULT 0")
        if "provider_id" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN provider_id TEXT NOT NULL DEFAULT ''")
        if "model_id" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN model_id TEXT NOT NULL DEFAULT ''")
        if "reasoning_effort" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN reasoning_effort TEXT NOT NULL DEFAULT ''")
        if "split_replies" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN split_replies INTEGER NOT NULL DEFAULT 0")
        if "show_thinking" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN show_thinking INTEGER NOT NULL DEFAULT 1")
        if "prompt_cache_ttl" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN prompt_cache_ttl TEXT NOT NULL DEFAULT ''")
        # 每间聊天归一个助手。旧聊天全是 Cloudy 的。
        if "assistant" not in cols:
            cx.execute("ALTER TABLE chats ADD COLUMN assistant TEXT NOT NULL DEFAULT 'cloudy'")
        todo_cols = {r["name"] for r in cx.execute("PRAGMA table_info(todos)").fetchall()}
        if "assistant" not in todo_cols:
            cx.execute("ALTER TABLE todos ADD COLUMN assistant TEXT NOT NULL DEFAULT 'cloudy'")
        card_state_cols = {
            r["name"] for r in cx.execute("PRAGMA table_info(memory_card_state)").fetchall()
        }
        if "note" not in card_state_cols:
            cx.execute("ALTER TABLE memory_card_state ADD COLUMN note TEXT NOT NULL DEFAULT ''")
        provider_cols = {
            r["name"] for r in cx.execute("PRAGMA table_info(provider_profiles)").fetchall()
        }
        if "provider_type" not in provider_cols:
            cx.execute(
                "ALTER TABLE provider_profiles ADD COLUMN provider_type "
                "TEXT NOT NULL DEFAULT 'generic'"
            )
        if "prompt_cache_ttl" not in provider_cols:
            cx.execute(
                "ALTER TABLE provider_profiles ADD COLUMN prompt_cache_ttl "
                "TEXT NOT NULL DEFAULT 'off'"
            )

        # Cache duration now belongs to each chat. Preserve the old provider default
        # once for chats that had not chosen an override, then retire that default.
        cache_scope_key = "cache_scope_per_chat_v1"
        cache_scope_migrated = cx.execute(
            "SELECT 1 FROM settings WHERE key=?", (cache_scope_key,)
        ).fetchone()
        if not cache_scope_migrated:
            cx.execute(
                """UPDATE chats
                   SET prompt_cache_ttl=COALESCE(
                       (SELECT CASE
                           WHEN p.prompt_cache_ttl IN ('5m','1h') THEN p.prompt_cache_ttl
                           ELSE 'off'
                        END
                        FROM provider_profiles p
                        WHERE p.id=chats.provider_id),
                       'off'
                   )
                   WHERE COALESCE(prompt_cache_ttl,'')=''"""
            )
            cx.execute(
                "UPDATE chats SET prompt_cache_ttl='off' "
                "WHERE prompt_cache_ttl NOT IN ('off','5m','1h')"
            )
            cx.execute("UPDATE provider_profiles SET prompt_cache_ttl='off'")
            cx.execute(
                "INSERT INTO settings (key,value) VALUES (?,?)",
                (cache_scope_key, "1"),
            )
        # Skills：Morry 写给 Cloudy 的「做某件事的做法」。平时只给他名字和什么时候用，他要用时自己打开读正文。
        cx.execute(
            """CREATE TABLE IF NOT EXISTS skills (
                   id TEXT PRIMARY KEY, name TEXT NOT NULL, when_text TEXT NOT NULL DEFAULT '',
                   body TEXT NOT NULL DEFAULT '', enabled INTEGER NOT NULL DEFAULT 1,
                   made INTEGER NOT NULL, updated INTEGER NOT NULL)"""
        )
        # 失败现场：出错时模型原样回了什么、哪里读不懂、完整的报错。普通日志只记一句话，
        # 这里要能把问题找出来，所以会有聊天原文——只留最近 30 次、14 天。
        cx.execute(
            """CREATE TABLE IF NOT EXISTS failure_reports (
                   id TEXT PRIMARY KEY, made INTEGER NOT NULL, report_json TEXT NOT NULL)"""
        )
        log_cols = {r["name"] for r in cx.execute("PRAGMA table_info(system_logs)").fetchall()}
        if "report_id" not in log_cols:
            cx.execute("ALTER TABLE system_logs ADD COLUMN report_id TEXT NOT NULL DEFAULT ''")
        # Cloudy 的日记本：新写的锁着，旧的时间线日记默认开着。no 是给他认的编号（给密码时用）。
        diary_cols = {r["name"] for r in cx.execute("PRAGMA table_info(diary)").fetchall()}
        for column, ddl in (("locked", "INTEGER NOT NULL DEFAULT 0"), ("no", "INTEGER"),
                            ("unlocked_at", "INTEGER"), ("edited", "INTEGER"),
                            ("wanted_at", "INTEGER"), ("wanted_seen", "INTEGER NOT NULL DEFAULT 0"),
                            ("origin", "TEXT NOT NULL DEFAULT ''")):
            if column not in diary_cols:
                cx.execute(f"ALTER TABLE diary ADD COLUMN {column} {ddl}")
        if cx.execute("SELECT 1 FROM diary WHERE no IS NULL LIMIT 1").fetchone():
            top = cx.execute("SELECT COALESCE(MAX(no),0) FROM diary").fetchone()[0]
            for offset, row in enumerate(cx.execute(
                    "SELECT id FROM diary WHERE no IS NULL ORDER BY date ASC, made ASC").fetchall(), 1):
                cx.execute("UPDATE diary SET no=? WHERE id=?", (top + offset, row["id"]))
        cx.execute(
            """CREATE TABLE IF NOT EXISTS diary_keys (
                   id TEXT PRIMARY KEY, entry_id TEXT NOT NULL, key_hash TEXT NOT NULL,
                   made INTEGER NOT NULL, used_at INTEGER)"""
        )
        message_cols = {r["name"] for r in cx.execute("PRAGMA table_info(messages)").fetchall()}
        if "origin" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN origin TEXT NOT NULL DEFAULT 'chat'")
        if "display_split" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN display_split INTEGER NOT NULL DEFAULT 0")
        if "thinking" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN thinking TEXT NOT NULL DEFAULT ''")
        if "usage_json" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN usage_json TEXT NOT NULL DEFAULT '{}'")
        if "voice" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN voice INTEGER NOT NULL DEFAULT 0")
        # 贴在一条消息上的一个表情。她的消息上是 Cloudy 贴的，Cloudy 的消息上是她贴的。
        if "reaction" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN reaction TEXT NOT NULL DEFAULT ''")
        # 她发这条时亲手挑的记忆卡（id 列表）：那一轮只给模型看这几张。
        if "memory_picks" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN memory_picks TEXT NOT NULL DEFAULT '[]'")
        # 这条引用了哪一条：那条的 id、谁说的、什么时候，和原话副本（原消息以后改了删了也还在）。
        if "quote_json" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN quote_json TEXT NOT NULL DEFAULT ''")
        # 她钉住的时间（0 = 没钉）：滑出原文窗口以后，还原样带进上下文，直到她取消。
        if "pinned" not in message_cols:
            cx.execute("ALTER TABLE messages ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")
        usage_cols = {
            r["name"] for r in cx.execute("PRAGMA table_info(provider_usage_events)").fetchall()
        }
        if "input_tokens" not in usage_cols:
            cx.execute(
                "ALTER TABLE provider_usage_events ADD COLUMN input_tokens "
                "INTEGER NOT NULL DEFAULT 0"
            )
        if "cached_tokens" not in usage_cols:
            cx.execute(
                "ALTER TABLE provider_usage_events ADD COLUMN cached_tokens "
                "INTEGER NOT NULL DEFAULT 0"
            )
        if "cache_observed" not in usage_cols:
            cx.execute(
                "ALTER TABLE provider_usage_events ADD COLUMN cache_observed "
                "INTEGER NOT NULL DEFAULT 0"
            )
        # #82 曾在保存时强制补“我记得：”。只清理一次这段前缀，绝不改正文；
        # 清理完成后，用户以后主动写下同样的开头也会原样保留。
        cleanup_key = "memory_remove_forced_prefix_v1"
        cleaned = cx.execute("SELECT 1 FROM settings WHERE key=?", (cleanup_key,)).fetchone()
        if not cleaned:
            forced_prefix = re.compile(r"^我记得：\s*")
            for table in ("memory_cards", "memory_card_drafts"):
                for row in cx.execute(f"SELECT id,content FROM {table}").fetchall():
                    content = forced_prefix.sub("", str(row["content"]), count=1)
                    if content != row["content"]:
                        cx.execute(
                            f"UPDATE {table} SET content=? WHERE id=?",
                            (content, row["id"]),
                        )
            cx.execute(
                "INSERT INTO settings (key,value) VALUES (?,?)",
                (cleanup_key, "1"),
            )
        mc_cols = {r["name"] for r in cx.execute("PRAGMA table_info(memory_cards)").fetchall()}
        if "embedding_json" not in mc_cols:
            cx.execute("ALTER TABLE memory_cards ADD COLUMN embedding_json TEXT NOT NULL DEFAULT ''")
        # 卡片依据的是哪几条原消息。旧卡没有，界面退回显示整段来源。
        if "source_rowids_json" not in mc_cols:
            cx.execute("ALTER TABLE memory_cards ADD COLUMN source_rowids_json TEXT NOT NULL DEFAULT '[]'")
        # 手动加的卡不带「哪天发生」：它记的多是长期的事，带个添加日期反而误导。
        if "undated" not in mc_cols:
            cx.execute("ALTER TABLE memory_cards ADD COLUMN undated INTEGER NOT NULL DEFAULT 0")
        # 从另一位那里共享过来的卡，记着原卡是哪张。复制过来之后两边各改各的。
        if "shared_from" not in mc_cols:
            cx.execute("ALTER TABLE memory_cards ADD COLUMN shared_from TEXT NOT NULL DEFAULT ''")
        # 这张卡属于哪件事（「追音音」）：同一件事的主卡和细节卡挂同一个名字，取回时一起带。
        if "thread" not in mc_cols:
            cx.execute("ALTER TABLE memory_cards ADD COLUMN thread TEXT NOT NULL DEFAULT ''")
        draft_cols = {r["name"] for r in cx.execute("PRAGMA table_info(memory_card_drafts)").fetchall()}
        if "source_rowids_json" not in draft_cols:
            cx.execute("ALTER TABLE memory_card_drafts ADD COLUMN source_rowids_json TEXT NOT NULL DEFAULT '[]'")
        if "thread" not in draft_cols:
            cx.execute("ALTER TABLE memory_card_drafts ADD COLUMN thread TEXT NOT NULL DEFAULT ''")
        # 推荐的书签：她自己圈的（origin=manual）带着她写的「为什么记」，概括在后台写（label_state）。
        if "why" not in draft_cols:
            cx.execute("ALTER TABLE memory_card_drafts ADD COLUMN why TEXT NOT NULL DEFAULT ''")
        if "origin" not in draft_cols:
            cx.execute("ALTER TABLE memory_card_drafts ADD COLUMN origin TEXT NOT NULL DEFAULT ''")
        if "label_state" not in draft_cols:
            cx.execute("ALTER TABLE memory_card_drafts ADD COLUMN label_state TEXT NOT NULL DEFAULT ''")
        # 在这件事里是主卡还是副卡。一件事只有一张主卡：写清是什么事、跟谁有关、现在到哪一步。
        if "thread_role" not in mc_cols:
            cx.execute("ALTER TABLE memory_cards ADD COLUMN thread_role TEXT NOT NULL DEFAULT ''")
            cx.execute("UPDATE memory_cards SET thread_role='detail' WHERE thread<>''")
        if "thread_role" not in draft_cols:
            cx.execute("ALTER TABLE memory_card_drafts ADD COLUMN thread_role TEXT NOT NULL DEFAULT ''")
        # 主卡是一条时间线：[{date, text}]，按发生的日子排。正文由它拼出来，取回和检索照旧用正文。
        if "timeline_json" not in mc_cols:
            cx.execute("ALTER TABLE memory_cards ADD COLUMN timeline_json TEXT NOT NULL DEFAULT ''")
        # 给主卡加一个节点的那条待确认：这一步发生在哪天。
        if "node_date" not in draft_cols:
            cx.execute("ALTER TABLE memory_card_drafts ADD COLUMN node_date TEXT NOT NULL DEFAULT ''")
        # 主卡在原卡上更新，改之前的内容留在这里，卡片上「历史」点开能看。
        cx.execute(
            """CREATE TABLE IF NOT EXISTS memory_card_history (
                   id TEXT PRIMARY KEY, card_id TEXT NOT NULL, content TEXT NOT NULL,
                   reason TEXT NOT NULL DEFAULT '', made INTEGER NOT NULL,
                   FOREIGN KEY (card_id) REFERENCES memory_cards(id) ON DELETE CASCADE)"""
        )
        cx.execute("CREATE INDEX IF NOT EXISTS ix_memory_card_history_card ON memory_card_history(card_id, made DESC)")
        # 带入记录里的 card_id 也可能是书签，不再要求它在 memory_cards 里：
        # 老库这张表还挂着那条外键，重建一张不挂的，记录原样搬过去。
        if any(fk["table"] == "memory_cards"
               for fk in cx.execute("PRAGMA foreign_key_list(memory_card_uses)").fetchall()):
            cx.execute(
                """CREATE TABLE memory_card_uses_v2 (
                       id TEXT PRIMARY KEY, chat_id TEXT NOT NULL, card_id TEXT NOT NULL,
                       response_message_id TEXT NOT NULL, content_snapshot TEXT NOT NULL,
                       metadata_json TEXT NOT NULL DEFAULT '{}', query_excerpt TEXT NOT NULL DEFAULT '',
                       score REAL NOT NULL DEFAULT 0, used_at INTEGER NOT NULL,
                       UNIQUE(response_message_id, card_id),
                       FOREIGN KEY (chat_id) REFERENCES chats(id) ON DELETE CASCADE,
                       FOREIGN KEY (response_message_id) REFERENCES messages(id) ON DELETE CASCADE)"""
            )
            cx.execute("INSERT INTO memory_card_uses_v2 SELECT id,chat_id,card_id,response_message_id,"
                       "content_snapshot,metadata_json,query_excerpt,score,used_at FROM memory_card_uses")
            cx.execute("DROP TABLE memory_card_uses")
            cx.execute("ALTER TABLE memory_card_uses_v2 RENAME TO memory_card_uses")
            cx.execute("CREATE INDEX IF NOT EXISTS ix_memory_card_uses_chat ON memory_card_uses(chat_id, used_at DESC)")
        # 书签：她在聊天里圈起来的几句原话。存一份副本（消息后来删了改了，原话还在），
        # 也记着是哪几条消息，「看原文」时能跳回当时的上下文。
        cx.execute(
            """CREATE TABLE IF NOT EXISTS memory_bookmarks (
                   id TEXT PRIMARY KEY, chat_id TEXT NOT NULL,
                   lines_json TEXT NOT NULL DEFAULT '[]',
                   label TEXT NOT NULL DEFAULT '', label_state TEXT NOT NULL DEFAULT 'pending',
                   why TEXT NOT NULL DEFAULT '', embedding_json TEXT NOT NULL DEFAULT '',
                   made INTEGER NOT NULL, updated INTEGER NOT NULL)"""
        )
        cx.execute("CREATE INDEX IF NOT EXISTS ix_memory_bookmarks_chat ON memory_bookmarks(chat_id, updated DESC)")
        # 已经产出过卡片或候选卡片的旧分段，不再重复调用模型。
        cx.execute(
            """INSERT OR IGNORE INTO memory_card_segment_runs
               (segment_id,chat_id,candidate_count,processed_at)
               SELECT source_segment_id,chat_id,COUNT(*),?
               FROM (
                   SELECT source_segment_id,chat_id FROM memory_cards
                   WHERE source_segment_id IS NOT NULL
                   UNION ALL
                   SELECT source_segment_id,chat_id FROM memory_card_drafts
                   WHERE source_segment_id IS NOT NULL
               ) GROUP BY source_segment_id,chat_id""",
            (int(time.time()),),
        )


# ---------------------------------------------------------------- 日记

# 标记行的解析。宽容优先：认不出来就当没有，绝不抛错。
# 中英文冒号都收，数字前面可以有加减号。
_PAT = {
    "keywords": re.compile(r"关键词[:：]\s*(.+)"),
    "her_mood": re.compile(r"她的情绪[:：]\s*(.+)"),
    "my_mood": re.compile(r"我的情绪[:：]\s*(.+)"),
    "strength": re.compile(r"情绪强度[:：]\s*([0-9])"),
    "valence": re.compile(r"效价[:：]\s*([+-]?[0-9])"),
    "arousal": re.compile(r"唤醒度[:：]\s*([0-9])"),
}


def parse_segment(seg: str) -> dict:
    """把一段日记正文解析成字段。缺什么就是 None，不报错。"""
    out = {}
    for key, pat in _PAT.items():
        m = pat.search(seg)
        if not m:
            out[key] = None
            continue
        val = m.group(1).strip()
        out[key] = int(val) if key in ("strength", "valence", "arousal") else val

    # 标题 = 第一行里既不是日期也不是引用也不是标记的那行
    title = ""
    for line in seg.strip().splitlines():
        line = line.strip()
        if not line or line.startswith((">", "#", "-")):
            continue
        if re.match(r"^\d{4}-\d{2}-\d{2}", line):
            continue
        if any(p.search(line) for p in _PAT.values()):
            continue
        title = line[:60]
        break
    out["title"] = title
    return out


def diary_add(date: str, body: str, keywords: str = "", locked: bool = False,
              origin: str = "", title: str = "") -> dict:
    """写一段日记。标记从正文里解析，不用单独传。

    locked：Cloudy 日记本里新写的都锁着，她要拿到他给的密码才能看。
    """
    fields = parse_segment(body)
    # diary.keywords is NOT NULL. A tool caller can name keywords explicitly;
    # otherwise store parsed keywords or an empty string, never NULL.
    fields["keywords"] = str(keywords or fields.get("keywords") or "").strip()[:300]
    if title:
        fields["title"] = str(title).strip()[:120]
    elif locked:
        # 日记本里不要求标题；别从正文第一行替他截一个。
        fields["title"] = ""
    row = {
        "id": new_id(),
        "date": date or today_str(),
        "body": body.strip()[:12000],
        "made": int(time.time()),
        **fields,
    }
    for key in ("title", "keywords", "her_mood", "my_mood"):
        row[key] = str(row.get(key) or "")
    row["locked"] = 1 if locked else 0
    row["origin"] = str(origin or "")[:20]
    with conn() as cx:
        row["no"] = cx.execute("SELECT COALESCE(MAX(no),0)+1 FROM diary").fetchone()[0]
        cx.execute(
            """INSERT INTO diary
               (id,date,title,body,keywords,her_mood,my_mood,
                strength,valence,arousal,made,locked,no,origin)
               VALUES (:id,:date,:title,:body,:keywords,:her_mood,:my_mood,
                       :strength,:valence,:arousal,:made,:locked,:no,:origin)""",
            row,
        )
    return row


def diary_list(lite: bool = True, limit: int = 400) -> list:
    """列表（Cloudy 自己看的，锁着的也列）。lite=True 不返回正文。"""
    cols = "id,no,date,title,keywords,her_mood,my_mood,strength,valence,arousal,made,locked,edited"
    if not lite:
        cols += ",body"
    with conn() as cx:
        rows = cx.execute(
            f"SELECT {cols} FROM diary ORDER BY date DESC, made DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def diary_get(item_id: str) -> dict | None:
    with conn() as cx:
        r = cx.execute("SELECT * FROM diary WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def diary_get_no(no: int) -> dict | None:
    with conn() as cx:
        r = cx.execute("SELECT * FROM diary WHERE no=?", (int(no),)).fetchone()
    return dict(r) if r else None


def diary_search(q: str, limit: int = 50) -> list:
    """检索。情绪强的优先浮上来——跟人一样，重的事记得牢。"""
    like = f"%{q}%"
    with conn() as cx:
        rows = cx.execute(
            """SELECT id,no,date,title,keywords,strength,valence,arousal,made,locked
               FROM diary
               WHERE body LIKE ? OR title LIKE ? OR keywords LIKE ?
               ORDER BY COALESCE(strength,0) DESC, date DESC
               LIMIT ?""",
            (like, like, like, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def diary_for_day(date: str) -> dict | None:
    """这一天他已经写的那篇（日记本一天一篇）。"""
    with conn() as cx:
        r = cx.execute("SELECT * FROM diary WHERE date=? AND origin<>'' ORDER BY made DESC LIMIT 1",
                       (date,)).fetchone()
    return dict(r) if r else None


def diary_edit(item_id: str, body: str) -> dict | None:
    """他改自己写过的一篇。日记不能删，也不能重新锁上。"""
    body = str(body or "").strip()[:12000]
    if not body:
        raise ValueError("日记内容不能为空")
    with conn() as cx:
        cur = cx.execute("UPDATE diary SET body=?, edited=? WHERE id=?", (body, int(time.time()), item_id))
    return diary_get(item_id) if cur.rowcount else None


def diary_recent(limit: int = 3, before: int | None = None) -> list[dict]:
    """最近几篇（含正文），新的在前。"""
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM diary WHERE (? IS NULL OR made<?) ORDER BY made DESC LIMIT ?",
            (before, before, int(limit)),
        ).fetchall()
    return [dict(r) for r in rows]


def diary_page(limit: int = 400) -> list[dict]:
    """她看的日记本：锁着的只有日期和锁，标题、正文都不给。"""
    out = []
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,no,date,title,body,made,locked,unlocked_at,edited,wanted_at FROM diary "
            "ORDER BY date DESC, made DESC LIMIT ?", (int(limit),),
        ).fetchall()
    for r in rows:
        item = {"id": r["id"], "date": r["date"], "made": r["made"], "locked": bool(r["locked"]),
                "wanted": bool(r["wanted_at"])}
        if not r["locked"]:
            item.update(title=r["title"], body=r["body"], unlocked_at=r["unlocked_at"], edited=r["edited"])
        out.append(item)
    return out


def diary_key_norm(password: str) -> str:
    """密码比对时不分大小写，空格和标点不算。"""
    text = unicodedata.normalize("NFKC", str(password or "")).casefold()
    return re.sub(r"[\W_]+", "", text)


def _diary_key_hash(password: str) -> str:
    return hashlib.sha256(diary_key_norm(password).encode("utf-8")).hexdigest()


def diary_key_add(no: int, password: str) -> dict:
    """他给她一把钥匙：开第 no 篇。同一篇还没用过的旧钥匙作废，换这把。"""
    if not diary_key_norm(password):
        raise ValueError("密码不能是空的")
    entry = diary_get_no(no)
    if not entry:
        raise LookupError("没有这一篇日记")
    row = {"id": new_id(), "entry_id": entry["id"], "key_hash": _diary_key_hash(password),
           "made": int(time.time())}
    with conn() as cx:
        cx.execute("DELETE FROM diary_keys WHERE entry_id=? AND used_at IS NULL", (entry["id"],))
        if entry["locked"]:
            cx.execute("INSERT INTO diary_keys (id,entry_id,key_hash,made) VALUES (:id,:entry_id,:key_hash,:made)", row)
    return {"entry_id": entry["id"], "no": entry["no"], "already_open": not entry["locked"]}


def diary_unlock(password: str) -> dict | None:
    """她输了一个密码：对上哪把没用过的钥匙，就开哪一篇。钥匙一次性，开了就一直开着。"""
    digest = _diary_key_hash(password)
    now = int(time.time())
    with conn() as cx:
        key = cx.execute(
            "SELECT * FROM diary_keys WHERE key_hash=? AND used_at IS NULL ORDER BY made DESC LIMIT 1",
            (digest,),
        ).fetchone()
        if not key:
            return None
        cx.execute("UPDATE diary_keys SET used_at=? WHERE id=?", (now, key["id"]))
        cx.execute("UPDATE diary SET locked=0, unlocked_at=? WHERE id=? AND locked=1", (now, key["entry_id"]))
    return next((item for item in diary_page() if item["id"] == key["entry_id"]), None)


def diary_want(item_id: str) -> bool:
    """她在锁着的那页点了「想看这篇」：他下次聊天时会知道。"""
    with conn() as cx:
        cur = cx.execute(
            "UPDATE diary SET wanted_at=?, wanted_seen=0 WHERE id=? AND locked=1",
            (int(time.time()), item_id),
        )
    return cur.rowcount > 0


def diary_wanted_unseen() -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,no,date FROM diary WHERE locked=1 AND wanted_at IS NOT NULL AND wanted_seen=0 "
            "ORDER BY wanted_at ASC"
        ).fetchall()
    return [dict(r) for r in rows]


def diary_wanted_mark_seen(ids: list[str]) -> None:
    if not ids:
        return
    with conn() as cx:
        cx.execute(f"UPDATE diary SET wanted_seen=1 WHERE id IN ({','.join('?' for _ in ids)})", ids)


# ---------------------------------------------------------------- 你的本子

HER_DIARY_CAP = 600


# ---------------------------------------------------------------- Skills

SKILL_NAME_MAX = 40
SKILL_WHEN_MAX = 300
SKILL_BODY_MAX = 20000


def _skill_clean(name, when_text, body) -> dict:
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:SKILL_NAME_MAX]
    if not name:
        raise ValueError("skill 要有名字")
    return {"name": name, "when_text": str(when_text or "").strip()[:SKILL_WHEN_MAX],
            "body": str(body or "").strip()[:SKILL_BODY_MAX]}


def skill_list(enabled_only: bool = False) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM skills" + (" WHERE enabled=1" if enabled_only else "") + " ORDER BY made ASC"
        ).fetchall()
    return [{**dict(r), "enabled": bool(r["enabled"])} for r in rows]


def skill_get(skill_id: str) -> dict | None:
    with conn() as cx:
        r = cx.execute("SELECT * FROM skills WHERE id=?", (skill_id,)).fetchone()
    return {**dict(r), "enabled": bool(r["enabled"])} if r else None


def skill_find(name: str) -> dict | None:
    """按名字找（不分大小写、去掉首尾空格）；他偶尔会写 id，也认。"""
    wanted = str(name or "").strip().casefold()
    for item in skill_list(enabled_only=True):
        if item["name"].casefold() == wanted or item["id"] == str(name or "").strip():
            return item
    return None


def skill_add(name: str, when_text: str = "", body: str = "", enabled: bool = True) -> dict:
    clean = _skill_clean(name, when_text, body)
    now = int(time.time())
    row = {"id": new_id(), **clean, "enabled": 1 if enabled else 0, "made": now, "updated": now}
    with conn() as cx:
        if cx.execute("SELECT 1 FROM skills WHERE name=?", (row["name"],)).fetchone():
            raise ValueError("已经有一个同名的 skill 了")
        cx.execute("INSERT INTO skills (id,name,when_text,body,enabled,made,updated) "
                   "VALUES (:id,:name,:when_text,:body,:enabled,:made,:updated)", row)
    return skill_get(row["id"])


def skill_update(skill_id: str, fields: dict) -> dict | None:
    current = skill_get(skill_id)
    if not current:
        return None
    clean = _skill_clean(fields.get("name", current["name"]), fields.get("when_text", current["when_text"]),
                         fields.get("body", current["body"]))
    enabled = bool(fields.get("enabled", current["enabled"]))
    with conn() as cx:
        if cx.execute("SELECT 1 FROM skills WHERE name=? AND id<>?", (clean["name"], skill_id)).fetchone():
            raise ValueError("已经有一个同名的 skill 了")
        cx.execute("UPDATE skills SET name=?, when_text=?, body=?, enabled=?, updated=? WHERE id=?",
                   (clean["name"], clean["when_text"], clean["body"], 1 if enabled else 0,
                    int(time.time()), skill_id))
    return skill_get(skill_id)


def skill_delete(skill_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM skills WHERE id=?", (skill_id,))
    return cur.rowcount > 0


def her_diary_add(text: str) -> dict:
    row = {"id": new_id(), "text": text.strip()[:4000], "at": int(time.time())}
    with conn() as cx:
        cx.execute("INSERT INTO her_diary (id,text,at) VALUES (:id,:text,:at)", row)
        cx.execute(
            """DELETE FROM her_diary WHERE id NOT IN
               (SELECT id FROM her_diary ORDER BY at DESC LIMIT ?)""",
            (HER_DIARY_CAP,),
        )
    return row


def her_diary_list() -> list:
    with conn() as cx:
        rows = cx.execute("SELECT * FROM her_diary ORDER BY at DESC").fetchall()
    return [dict(r) for r in rows]


def her_diary_update(item_id: str, text: str) -> dict | None:
    with conn() as cx:
        cur = cx.execute(
            "UPDATE her_diary SET text=? WHERE id=?",
            (text.strip()[:4000], item_id),
        )
        if cur.rowcount < 1:
            return None
        row = cx.execute("SELECT * FROM her_diary WHERE id=?", (item_id,)).fetchone()
    return dict(row) if row else None


def her_diary_del(item_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM her_diary WHERE id=?", (item_id,))
    return cur.rowcount > 0


# ---------------------------------------------------------------- 摘下来的话

QUOTES_CAP = 10


def quote_add(quote: str, note: str = "", date: str = "") -> dict:
    row = {
        "id": new_id(),
        "date": date or today_str(),
        # 一整轮回复也摘得下。
        "quote": quote.strip()[:8000],
        "note": note.strip()[:1000],
        "made": int(time.time()),
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO quotes (id,date,quote,note,made)
               VALUES (:id,:date,:quote,:note,:made)""",
            row,
        )
    return row


def quote_list() -> list:
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM quotes ORDER BY date DESC, made DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def quote_note_set(item_id: str, note: str) -> dict | None:
    with conn() as cx:
        cx.execute("UPDATE quotes SET note=? WHERE id=?", (note.strip()[:2000], item_id))
        row = cx.execute("SELECT * FROM quotes WHERE id=?", (item_id,)).fetchone()
    return dict(row) if row else None


def quote_del(item_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM quotes WHERE id=?", (item_id,))
    return cur.rowcount > 0


def quote_count() -> int:
    with conn() as cx:
        return cx.execute("SELECT COUNT(*) FROM quotes").fetchone()[0]


# ---------------------------------------------------------------- 夜记

def night_add(hm: str, text: str, date: str = "") -> dict:
    row = {
        "id": new_id(),
        "date": date or today_str(),
        "hm": hm,
        "text": text.strip()[:4000],
        "made": int(time.time()),
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO night (id,date,hm,text,made)
               VALUES (:id,:date,:hm,:text,:made)""",
            row,
        )
    return row


def night_list(limit: int = 200) -> list:
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM night ORDER BY date DESC, hm ASC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- 待办


# 一天从几点算起。凌晨两点对人来说还是「今天」——
# 每天固定的待办不该在你还醒着的时候就自己把勾弹回去。
DAY_START_HOUR = 6
TODOS_FIXED_RESET_KEY = "todos_fixed_reset_day"


def day_key(now: datetime | None = None) -> str:
    """此刻算哪一天。DAY_START_HOUR 之前算前一天。"""
    return ((now or cn_now()) - timedelta(hours=DAY_START_HOUR)).date().isoformat()


def todos_reset_fixed_for_new_day(now: datetime | None = None) -> bool:
    """新的一天，把「每天」的待办重新打开。

    没有定时任务，读待办的时候顺手做——反正没人看的时候，
    勾是开是关也没意义。
    """
    today = day_key(now)
    if setting_get(TODOS_FIXED_RESET_KEY, "") == today:
        return False
    with conn() as cx:
        cx.execute("UPDATE todos SET done=0 WHERE fixed=1 AND done=1")
    setting_set(TODOS_FIXED_RESET_KEY, today)
    return True



def day_start_ts(now: datetime | None = None) -> int:
    """当前这一天是从哪一刻开始的。凌晨两点还算前一天。"""
    now = now or cn_now()
    start = (now - timedelta(hours=DAY_START_HOUR)).replace(
        hour=DAY_START_HOUR, minute=0, second=0, microsecond=0
    )
    return int(start.timestamp())


def message_count_since(chat_id: str, since_ts: int) -> int:
    """这一天说了多少句。"""
    with conn() as cx:
        row = cx.execute(
            "SELECT COUNT(*) AS n FROM messages WHERE chat_id=? AND made>=? AND content<>''",
            (chat_id, int(since_ts)),
        ).fetchone()
    return int((row and row["n"]) or 0)


def first_message_rowid_since(chat_id: str, since_ts: int) -> int:
    """这一天的第一条消息是哪一行。一条都没有就返回 0。"""
    with conn() as cx:
        row = cx.execute(
            "SELECT MIN(rowid) AS first FROM messages WHERE chat_id=? AND made>=?",
            (chat_id, int(since_ts)),
        ).fetchone()
    return int((row and row["first"]) or 0)


def todos_all(now: datetime | None = None, assistant: str = "cloudy") -> dict:
    """两栏一起给。排序交给前端——它知道"现在几点"，服务器不该猜。

    「你的」那栏两个助手共用；「我的」只给这个助手自己那一栏。
    """
    todos_reset_fixed_for_new_day(now)
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM todos WHERE side='hers' OR assistant=?",
            (clean_assistant(assistant),),
        ).fetchall()
    out = {"mine": [], "hers": []}
    for r in rows:
        d = dict(r)
        d.pop("assistant", None)
        d["done"] = bool(d["done"])
        out[d.pop("side")].append(d)
    return out


def todo_add(side: str, text: str, at: str = "",
             by: str = "", fixed: bool = False, assistant: str = "cloudy") -> dict:
    row = {
        "id": new_id(),
        "side": side,
        "text": text.strip()[:500],
        "done": 0,
        "at": (at or "").strip(),
        "by": (by or "").strip()[:20],
        "fixed": 1 if fixed else 0,
        "made": int(time.time()),
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO todos (id,side,text,done,at,by,fixed,made,assistant)
               VALUES (:id,:side,:text,:done,:at,:by,:fixed,:made,:assistant)""",
            {**row, "assistant": clean_assistant(assistant)},
        )
    return row


def _todo_scope(side: str, assistant: str) -> tuple[str, tuple]:
    """「我的」那栏只能动这个助手自己的条目。"""
    if side == "mine":
        return " AND assistant=?", (clean_assistant(assistant),)
    return "", ()


def todo_toggle(side: str, item_id: str, assistant: str = "cloudy") -> bool:
    extra, args = _todo_scope(side, assistant)
    with conn() as cx:
        cur = cx.execute(
            "UPDATE todos SET done = 1 - done WHERE id=? AND side=?" + extra,
            (item_id, side, *args),
        )
    return cur.rowcount > 0


def todo_del(side: str, item_id: str, assistant: str = "cloudy") -> bool:
    extra, args = _todo_scope(side, assistant)
    with conn() as cx:
        cur = cx.execute(
            "DELETE FROM todos WHERE id=? AND side=?" + extra, (item_id, side, *args)
        )
    return cur.rowcount > 0


# ---------------------------------------------------------------- 日历

def cal_all() -> dict:
    with conn() as cx:
        evs = cx.execute(
            "SELECT * FROM cal_events ORDER BY date ASC, time ASC"
        ).fetchall()
        days = cx.execute("SELECT * FROM cal_days").fetchall()
    events = []
    for r in evs:
        d = dict(r)
        d["yearly"] = bool(d["yearly"])
        d["special"] = bool(d["special"])
        events.append(d)
    return {
        "events": events,
        "days": {r["date"]: {"mood": r["mood"], "note": r["note"]} for r in days},
    }


def cal_add_event(date: str, text: str, time_hm: str = "",
                  yearly: bool = False, special: bool = False) -> dict:
    row = {
        "id": new_id(),
        "date": date,
        "text": text.strip()[:300],
        "time": (time_hm or "").strip(),
        "yearly": 1 if yearly else 0,
        "special": 1 if special else 0,
        "made": int(time.time()),
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO cal_events (id,date,text,time,yearly,special,made)
               VALUES (:id,:date,:text,:time,:yearly,:special,:made)""",
            row,
        )
    return row


def cal_del_event(item_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM cal_events WHERE id=?", (item_id,))
    return cur.rowcount > 0


def cal_set_mood(date: str, mood: str, note: str | None = None) -> dict:
    """心情只存一个词。用处不在日历里——在于我能看见你这几天心情怎么样。"""
    with conn() as cx:
        cx.execute(
            "INSERT INTO cal_days (date,mood,note) VALUES (?,?,'') "
            "ON CONFLICT(date) DO UPDATE SET mood=excluded.mood",
            (date, mood.strip()[:20]),
        )
        if note is not None:
            cx.execute(
                "UPDATE cal_days SET note=? WHERE date=?", (note.strip()[:2000], date)
            )
        r = cx.execute("SELECT * FROM cal_days WHERE date=?", (date,)).fetchone()
    return dict(r)


def cal_events_on(date: str) -> list:
    """某天的事件，含每年重复的。闰年 2/29 落到 28 日。"""
    md = date[5:]
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM cal_events WHERE date=? OR (yearly=1 AND substr(date,6)=?)",
            (date, md),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------- 悄悄话

WHISPER_CAP = 500


def whisper_add(who: str, text: str) -> dict:
    row = {
        "id": new_id(),
        "who": who,
        "text": text.strip()[:2000],
        "at": int(time.time()),
        "seen": 0,
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO whispers (id,who,text,at,seen)
               VALUES (:id,:who,:text,:at,:seen)""",
            row,
        )
        cx.execute(
            """DELETE FROM whispers WHERE id NOT IN
               (SELECT id FROM whispers ORDER BY at DESC LIMIT ?)""",
            (WHISPER_CAP,),
        )
    return row


def whisper_update(item_id: str, text: str) -> dict | None:
    """只允许修改用户自己的悄悄话，不碰 Cloudy 留下的内容。"""
    with conn() as cx:
        cur = cx.execute(
            "UPDATE whispers SET text=? WHERE id=? AND who='her'",
            (text.strip()[:2000], item_id),
        )
        if cur.rowcount < 1:
            return None
        row = cx.execute(
            "SELECT id,who,text,at FROM whispers WHERE id=?", (item_id,)
        ).fetchone()
    return dict(row) if row else None


def whisper_list(limit: int = 500) -> list:
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,who,text,at FROM whispers ORDER BY at ASC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def whisper_recent(n: int = 5, mark_seen: bool = False) -> list:
    """给我看的：最近几条。mark_seen 只改我自己的记录，不影响界面。"""
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM whispers WHERE who='her' ORDER BY at DESC LIMIT ?", (n,)
        ).fetchall()
        if mark_seen and rows:
            cx.executemany(
                "UPDATE whispers SET seen=1 WHERE id=?",
                [(r["id"],) for r in rows],
            )
    return [dict(r) for r in rows]


def whisper_unseen(n: int = 5, mark_seen: bool = False) -> list:
    """按写下的顺序取尚未带进聊天上下文的用户悄悄话。"""
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM whispers WHERE who='her' AND seen=0 ORDER BY at ASC LIMIT ?",
            (n,),
        ).fetchall()
        if mark_seen and rows:
            cx.executemany(
                "UPDATE whispers SET seen=1 WHERE id=?",
                [(row["id"],) for row in rows],
            )
    return [dict(row) for row in rows]


# ---------------------------------------------------------------- 助手

# 家里住着两个助手。每间聊天归其中一个；Cloudy 是原来那位，旧数据都算他的。
ASSISTANTS = ("cloudy", "chatgpt")
ASSISTANT_NAMES = {"cloudy": "Cloudy", "chatgpt": "ChatGPT"}
DEFAULT_ASSISTANT = "cloudy"
CURRENT_ASSISTANT_KEY = "current_assistant"


def clean_assistant(value: object) -> str:
    value = str(value or "").strip().lower()
    return value if value in ASSISTANTS else DEFAULT_ASSISTANT


def assistant_name(assistant: object) -> str:
    return ASSISTANT_NAMES[clean_assistant(assistant)]


def assistant_key(base: str, assistant: object) -> str:
    """按助手分开的设置键。Cloudy 沿用原来的键名，旧设置原样有效。"""
    assistant = clean_assistant(assistant)
    return base if assistant == DEFAULT_ASSISTANT else f"{base}:{assistant}"


def current_assistant() -> str:
    return clean_assistant(setting_get(CURRENT_ASSISTANT_KEY, DEFAULT_ASSISTANT))


def current_assistant_set(assistant: object) -> str:
    assistant = clean_assistant(assistant)
    setting_set(CURRENT_ASSISTANT_KEY, assistant)
    return assistant


def chat_assistant(chat_id: str) -> str:
    with conn() as cx:
        row = cx.execute("SELECT assistant FROM chats WHERE id=?", (chat_id,)).fetchone()
    return clean_assistant(row["assistant"] if row else "")


# ---------------------------------------------------------------- 聊天窗口

def chat_add(name: str = "", assistant: str | None = None) -> dict:
    assistant = clean_assistant(assistant or current_assistant())
    row = {
        "id": new_id(),
        "name": name.strip()[:60] or "新对话",
        "made": int(time.time()),
    }
    with conn() as cx:
        cx.execute(
            "INSERT INTO chats (id,name,made,assistant) VALUES (:id,:name,:made,:assistant)",
            {**row, "assistant": assistant},
        )
        # 如果是这个助手的第一个 chat，自动设为它的主动消息接收窗口
        cnt = cx.execute(
            "SELECT COUNT(*) FROM chats WHERE assistant=?", (assistant,)
        ).fetchone()[0]
        if cnt == 1:
            for base in ("wake_target_chat_id", "current_chat_id"):
                cx.execute(
                    "INSERT INTO settings (key,value) VALUES (?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (assistant_key(base, assistant), row["id"]),
                )
    return row


def chat_list(scope: str = "", current_id: str = "", assistant: str | None = None) -> list:
    assistant = clean_assistant(assistant or current_assistant())
    with conn() as cx:
        rows = cx.execute(
            """SELECT c.id, c.name, c.made, COALESCE(c.archived,0) AS archived,
                      COALESCE(MAX(m.made), c.made) AS last,
                      (SELECT content FROM messages mm
                       WHERE mm.chat_id=c.id AND mm.content<>''
                       ORDER BY mm.made DESC, mm.rowid DESC LIMIT 1) AS preview
               FROM chats c
               LEFT JOIN messages m ON m.chat_id=c.id
               WHERE c.assistant=?
               GROUP BY c.id
               ORDER BY last DESC, c.made DESC""",
            (assistant,),
        ).fetchall()
    items = []
    for r in rows:
        archived = bool(r["archived"])
        if scope == "live" and archived:
            continue
        if scope == "box" and not archived:
            continue
        items.append({
            "id": r["id"],
            "name": r["name"],
            "created": r["made"],
            "made": r["made"],
            "last": r["last"],
            "preview": r["preview"] or "",
            "current": r["id"] == current_id,
            "archived": archived,
        })
    return items


def chat_get(chat_id: str) -> dict | None:
    with conn() as cx:
        r = cx.execute("SELECT * FROM chats WHERE id=?", (chat_id,)).fetchone()
    return dict(r) if r else None


def chat_rename(chat_id: str, name: str) -> bool:
    with conn() as cx:
        cur = cx.execute(
            "UPDATE chats SET name=? WHERE id=?", (name.strip()[:60], chat_id)
        )
    return cur.rowcount > 0


def chat_archive(chat_id: str, archived: bool = True) -> bool:
    with conn() as cx:
        cur = cx.execute(
            "UPDATE chats SET archived=? WHERE id=?",
            (1 if archived else 0, chat_id),
        )
    return cur.rowcount > 0


def chat_switch(chat_id: str) -> bool:
    """切到这间聊天；它属于哪个助手，就顺便切到那个助手。"""
    chat = chat_get(chat_id)
    if not chat:
        return False
    assistant = clean_assistant(chat.get("assistant"))
    setting_set(assistant_key("current_chat_id", assistant), chat_id)
    current_assistant_set(assistant)
    return True


def _branch_copy_memory(cx: sqlite3.Connection, source_chat_id: str, branch_id: str,
                        rowid_pairs: list[tuple[int, int]]) -> None:
    """分支接着原聊天的记忆往下走，而不是从零开始。

    分段、记忆卡都按消息的 rowid 记范围。分支里的消息是复制出来的新行，rowid 全变了；
    不把这些一起挪过来，分支会把整段旧历史重新切分、重新出一遍卡——公共卡池里
    已经有的，又冒出一整批一模一样的待确认。
    """
    if not rowid_pairs:
        return
    olds = [old for old, _ in rowid_pairs]

    def first_at_or_after(old_rowid: int) -> int | None:
        index = bisect.bisect_left(olds, old_rowid)
        return rowid_pairs[index][1] if index < len(olds) else None

    def last_at_or_before(old_rowid: int) -> int | None:
        index = bisect.bisect_right(olds, old_rowid) - 1
        return rowid_pairs[index][1] if index >= 0 else None

    def exact_rowid(old_rowid: int) -> int | None:
        index = bisect.bisect_left(olds, old_rowid)
        return rowid_pairs[index][1] if index < len(olds) and olds[index] == old_rowid else None

    def mapped_range(start: int, end: int) -> tuple[int, int] | None:
        # 跨过分支点的那段不搬：分支里没有它后半截的消息。
        if end > olds[-1]:
            return None
        new_start, new_end = first_at_or_after(start), last_at_or_before(end)
        if new_start is None or new_end is None or new_start > new_end:
            return None
        return new_start, new_end

    segment_map: dict[str, str] = {}
    segments = cx.execute(
        "SELECT * FROM chat_memory_segments WHERE chat_id=? ORDER BY start_rowid ASC",
        (source_chat_id,),
    ).fetchall()
    for segment in segments:
        span = mapped_range(int(segment["start_rowid"]), int(segment["end_rowid"]))
        if not span:
            continue
        fresh = new_id()
        segment_map[segment["id"]] = fresh
        cx.execute(
            """INSERT INTO chat_memory_segments (id,chat_id,start_rowid,end_rowid,content,made)
               VALUES (?,?,?,?,?,?)""",
            (fresh, branch_id, span[0], span[1], segment["content"], segment["made"]),
        )
    # 原聊天整理过的分段，分支里也算整理过，不再出卡。
    for run in cx.execute(
        "SELECT * FROM memory_card_segment_runs WHERE chat_id=?", (source_chat_id,)
    ).fetchall():
        if run["segment_id"] in segment_map:
            cx.execute(
                """INSERT OR IGNORE INTO memory_card_segment_runs
                   (segment_id,chat_id,candidate_count,processed_at) VALUES (?,?,?,?)""",
                (segment_map[run["segment_id"]], branch_id, run["candidate_count"], run["processed_at"]),
            )

    state = cx.execute("SELECT * FROM chat_memory_state WHERE chat_id=?", (source_chat_id,)).fetchone()
    if state:
        copied = dict(state)
        copied["chat_id"] = branch_id
        through = int(copied.get("through_rowid") or 0)
        copied["through_rowid"] = (last_at_or_before(min(through, olds[-1])) or 0) if through else 0
        if copied.get("status") in ("queued", "running"):
            copied["status"] = "ready"
        columns = list(copied)
        cx.execute(
            f"INSERT OR REPLACE INTO chat_memory_state ({','.join(columns)}) "
            f"VALUES ({','.join('?' for _ in columns)})",
            [copied[column] for column in columns],
        )

    # 互通、按需记忆这两个开关跟着原聊天走。
    for key in ("memory_shared", "memory_cards_enabled"):
        value = cx.execute("SELECT value FROM settings WHERE key=?", (f"{key}:{source_chat_id}",)).fetchone()
        if value:
            cx.execute("INSERT OR REPLACE INTO settings (key,value) VALUES (?,?)",
                       (f"{key}:{branch_id}", value["value"]))

    # 原聊天没开互通时，它的卡不在公共池里，分支看不到——得带一份过去。
    shared = cx.execute("SELECT value FROM settings WHERE key=?", (f"memory_shared:{source_chat_id}",)).fetchone()
    if shared and shared["value"] == "0":
        for card in cx.execute("SELECT * FROM memory_cards WHERE chat_id=?", (source_chat_id,)).fetchall():
            copied = dict(card)
            copied["id"] = new_id()
            copied["chat_id"] = branch_id
            if copied.get("source_segment_id"):
                copied["source_segment_id"] = segment_map.get(copied["source_segment_id"])
            span = mapped_range(int(copied.get("source_start_rowid") or 0),
                                int(copied.get("source_end_rowid") or 0))
            copied["source_start_rowid"], copied["source_end_rowid"] = span or (0, 0)
            # 依据的那几条也换成分支里的编号；搬不过来的就丢掉，退回整段来源。
            exact = [exact_rowid(rowid) for rowid in _source_rowids(copied.get("source_rowids_json"))]
            copied["source_rowids_json"] = (
                json.dumps(sorted(exact)) if span and exact and None not in exact else "[]"
            )
            columns = list(copied)
            cx.execute(
                f"INSERT INTO memory_cards ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
                [copied[column] for column in columns],
            )


def chat_branch_from_message(source_chat_id: str, message_id: str) -> dict | None:
    """复制从开头到指定消息的一条时间线，原聊天不受影响。"""
    with conn() as cx:
        source = cx.execute("SELECT * FROM chats WHERE id=?", (source_chat_id,)).fetchone()
        pivot = cx.execute("SELECT rowid,* FROM messages WHERE id=? AND chat_id=?", (message_id, source_chat_id)).fetchone()
        if not source or not pivot:
            return None
        suffix = " · 分支"
        base_name = (source["name"] or "对话").strip() or "对话"
        branch = {"id": new_id(), "name": base_name[:max(1, 60 - len(suffix))] + suffix,
                  "made": int(time.time()), "provider_id": source["provider_id"],
                  "model_id": source["model_id"], "reasoning_effort": source["reasoning_effort"],
                  "show_thinking": source["show_thinking"],
                  "prompt_cache_ttl": source["prompt_cache_ttl"],
                  "assistant": clean_assistant(source["assistant"])}
        cx.execute("""INSERT INTO chats
                      (id,name,made,archived,provider_id,model_id,reasoning_effort,show_thinking,prompt_cache_ttl,assistant)
                      VALUES
                      (:id,:name,:made,0,:provider_id,:model_id,:reasoning_effort,:show_thinking,:prompt_cache_ttl,:assistant)""", branch)
        rows = cx.execute("SELECT rowid,* FROM messages WHERE chat_id=? AND rowid<=? ORDER BY rowid ASC",
                          (source_chat_id, pivot["rowid"])).fetchall()
        id_map: dict[str, str] = {}
        rowid_pairs: list[tuple[int, int]] = []
        for row in rows:
            fresh = new_id(); id_map[row["id"]] = fresh
            cur = cx.execute(
                """INSERT INTO messages
                   (id,chat_id,role,content,thinking,made,origin,display_split)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (fresh, branch["id"], row["role"], row["content"], row["thinking"],
                 row["made"], row["origin"], row["display_split"]),
            )
            rowid_pairs.append((int(row["rowid"]), int(cur.lastrowid)))
        _branch_copy_memory(cx, source_chat_id, branch["id"], rowid_pairs)
        for old_id, fresh in id_map.items():
            versions = cx.execute("SELECT content,reason,made FROM message_versions WHERE message_id=? ORDER BY rowid ASC", (old_id,)).fetchall()
            cx.executemany("INSERT INTO message_versions (id,message_id,content,reason,made) VALUES (?,?,?,?,?)",
                           [(new_id(), fresh, item["content"], item["reason"], item["made"]) for item in versions])
            calls = cx.execute("""SELECT name,arguments,result,is_error,made FROM tool_calls
                                  WHERE assistant_message_id=? ORDER BY rowid ASC""", (old_id,)).fetchall()
            cx.executemany("""INSERT INTO tool_calls (id,chat_id,assistant_message_id,name,arguments,result,is_error,made)
                              VALUES (?,?,?,?,?,?,?,?)""",
                           [(new_id(), branch["id"], fresh, item["name"], item["arguments"], item["result"], item["is_error"], item["made"]) for item in calls])
            images = cx.execute(
                "SELECT kind,data_url,made FROM message_attachments WHERE message_id=? ORDER BY rowid ASC",
                (old_id,),
            ).fetchall()
            cx.executemany(
                """INSERT INTO message_attachments (id,message_id,kind,data_url,made)
                   VALUES (?,?,?,?,?)""",
                [(new_id(), fresh, item["kind"], item["data_url"], item["made"]) for item in images],
            )
        cx.execute("INSERT INTO chat_mcp_servers (chat_id,server_id) SELECT ?,server_id FROM chat_mcp_servers WHERE chat_id=?",
                   (branch["id"], source_chat_id))
        cx.execute("INSERT INTO chat_instruction_presets (chat_id,instruction_id) SELECT ?,instruction_id FROM chat_instruction_presets WHERE chat_id=?",
                   (branch["id"], source_chat_id))
    return {"id": branch["id"], "name": branch["name"], "made": branch["made"]}


def chat_model_get(chat_id: str) -> dict:
    with conn() as cx:
        row = cx.execute(
            "SELECT provider_id, model_id, reasoning_effort, show_thinking, prompt_cache_ttl FROM chats WHERE id=?",
            (chat_id,),
        ).fetchone()
    return dict(row) if row else {
        "provider_id": "", "model_id": "", "reasoning_effort": "", "show_thinking": 1,
        "prompt_cache_ttl": "off",
    }


def chat_model_set(chat_id: str, provider_id: str | None = None,
                   model_id: str | None = None, reasoning_effort: str | None = None,
                   show_thinking: bool | None = None,
                   prompt_cache_ttl: str | None = None) -> bool:
    current = chat_model_get(chat_id)
    if not chat_get(chat_id):
        return False
    values = {
        "provider_id": current["provider_id"] if provider_id is None else provider_id,
        "model_id": current["model_id"] if model_id is None else model_id,
        "reasoning_effort": current["reasoning_effort"] if reasoning_effort is None else reasoning_effort,
        "show_thinking": current["show_thinking"] if show_thinking is None else (1 if show_thinking else 0),
        "prompt_cache_ttl": current["prompt_cache_ttl"] if prompt_cache_ttl is None else prompt_cache_ttl,
        "id": chat_id,
    }
    with conn() as cx:
        cx.execute(
            "UPDATE chats SET provider_id=:provider_id, model_id=:model_id, "
            "reasoning_effort=:reasoning_effort, show_thinking=:show_thinking, "
            "prompt_cache_ttl=:prompt_cache_ttl WHERE id=:id",
            values,
        )
    return True

def chat_split_replies_get(chat_id: str) -> bool:
    with conn() as cx:
        row = cx.execute("SELECT COALESCE(split_replies,0) AS split_replies FROM chats WHERE id=?", (chat_id,)).fetchone()
    return bool(row and row["split_replies"])


def chat_split_replies_set(chat_id: str, enabled: bool) -> bool:
    with conn() as cx:
        cur = cx.execute("UPDATE chats SET split_replies=? WHERE id=?", (1 if enabled else 0, chat_id))
    return cur.rowcount > 0


def chat_del(chat_id: str) -> bool:
    """删 chat 会级联删掉它下面所有 messages。
    如果删的是当前 wake_target，自动切到最近创建的那个。"""
    assistant = chat_assistant(chat_id)
    with conn() as cx:
        cur = cx.execute("DELETE FROM chats WHERE id=?", (chat_id,))
        if cur.rowcount == 0:
            return False
        fallback = cx.execute(
            "SELECT id FROM chats WHERE assistant=? ORDER BY made DESC LIMIT 1",
            (assistant,),
        ).fetchone()
        fallback_id = fallback["id"] if fallback else ""
        # 删除当前聊天或主动消息目标时，都要指向同一个助手最新剩余的聊天。
        for base in ("wake_target_chat_id", "current_chat_id"):
            key = assistant_key(base, assistant)
            saved = cx.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            if saved and saved["value"] == chat_id:
                cx.execute(
                    "UPDATE settings SET value=? WHERE key=?", (fallback_id, key)
                )
    return True


# ---------------------------------------------------------------- 消息

def message_add(chat_id: str, role: str, content: str, made: int | None = None,
                origin: str = "chat") -> dict:
    row = {
        "id": new_id(),
        "chat_id": chat_id,
        "role": role,
        "content": content,
        "thinking": "",
        "made": int(made if made is not None else time.time()),
        "origin": origin if origin in {"chat", "heartbeat"} else "chat",
        "display_split": 0,
        "usage_json": "{}",
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO messages
               (id,chat_id,role,content,thinking,made,origin,display_split,usage_json)
               VALUES
               (:id,:chat_id,:role,:content,:thinking,:made,:origin,:display_split,:usage_json)""",
            row,
        )
    return row


def message_voice_set(message_id: str, voice: bool) -> None:
    """标记一条回复是语音消息。标在消息上而不是看聊天的开关：开关关掉以后，
    历史里的语音气泡仍然是语音气泡；重新生成也沿用同一条消息，标记跟着走。"""
    with conn() as cx:
        cx.execute("UPDATE messages SET voice=? WHERE id=?", (1 if voice else 0, message_id))


def message_is_voice(message_id: str) -> bool:
    with conn() as cx:
        row = cx.execute("SELECT voice FROM messages WHERE id=?", (message_id,)).fetchone()
    return bool(row and row["voice"])


REPLY_LANGUAGES = ("auto", "zh", "en")


def chat_reply_language(chat_id: str) -> str:
    """这间聊天要求的回复语言：auto（不管）/ zh / en。"""
    value = setting_get(f"reply_language:{chat_id}", "auto")
    return value if value in REPLY_LANGUAGES else "auto"


def chat_reply_language_set(chat_id: str, language: str) -> str:
    language = language if language in REPLY_LANGUAGES else "auto"
    setting_set(f"reply_language:{chat_id}", language)
    return language


def chat_voice_mode(chat_id: str) -> bool:
    return setting_get(f"voice_mode:{chat_id}", "0") == "1"


def chat_voice_mode_set(chat_id: str, enabled: bool) -> None:
    setting_set(f"voice_mode:{chat_id}", "1" if enabled else "0")


def pending_upload_add(name: str, text: str, size: int = 0, truncated: bool = False) -> dict:
    """存下一份读好的文件文字。顺手清掉一天前没发出去的（选了又从附件条上删掉的那种）。"""
    row = {"id": new_id(), "name": name, "text": text, "size": int(size),
           "truncated": 1 if truncated else 0, "made": int(time.time())}
    with conn() as cx:
        cx.execute("DELETE FROM pending_uploads WHERE made < ?", (row["made"] - 86400,))
        cx.execute(
            """INSERT INTO pending_uploads (id,name,text,size,truncated,made)
               VALUES (:id,:name,:text,:size,:truncated,:made)""",
            row,
        )
    return row


def generated_file_add(chat_id: str, name: str, mime: str, data: bytes) -> dict:
    row = {"id": new_id(), "chat_id": chat_id, "name": name, "mime": mime,
           "size": len(data), "data": data, "made": int(time.time())}
    with conn() as cx:
        cx.execute(
            """INSERT INTO generated_files (id,chat_id,name,mime,size,data,made)
               VALUES (:id,:chat_id,:name,:mime,:size,:data,:made)""",
            row,
        )
    return {key: value for key, value in row.items() if key != "data"}


def generated_file_get(file_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute("SELECT * FROM generated_files WHERE id=?", (file_id,)).fetchone()
    return dict(row) if row else None


def tool_call_slim_arguments(tool_call_id: str, arguments: str) -> None:
    """工具调用记录里把大段参数换成摘要（做文件时正文已经存成文件了，不留第二份）。"""
    with conn() as cx:
        cx.execute("UPDATE tool_calls SET arguments=? WHERE id=?", (arguments, tool_call_id))


def pending_upload_take(ids: list[str]) -> list[dict]:
    """取出这几份文件的文字并删掉——它们只进这一轮。顺序跟 ids 一致。"""
    ids = [str(item) for item in dict.fromkeys(ids) if item]
    if not ids:
        return []
    marks = ",".join("?" for _ in ids)
    with conn() as cx:
        rows = cx.execute(
            f"SELECT id,name,text,size,truncated FROM pending_uploads WHERE id IN ({marks})", ids
        ).fetchall()
        cx.execute(f"DELETE FROM pending_uploads WHERE id IN ({marks})", ids)
    found = {row["id"]: dict(row) for row in rows}
    return [found[item] for item in ids if item in found]


def message_attachment_add(message_id: str, data_url: str, kind: str = "image") -> dict:
    """保存消息的附件痕迹。

    图片存的是前端压缩过的缩略图；文件只存文件名——正文跟原图一样只进当时
    那一轮，不写进聊天记录，这里留的是「发过这个文件」这件事。
    """
    if kind == "image":
        if not data_url.startswith("data:image/") or len(data_url) > 700_000:
            raise ValueError("图片缩略图无效或过大")
    elif kind == "file":
        if not data_url.strip() or len(data_url) > 200:
            raise ValueError("文件名无效或过长")
    else:
        raise ValueError("未知的附件类型")
    row = {
        "id": new_id(),
        "message_id": message_id,
        "kind": kind,
        "data_url": data_url,
        "made": int(time.time()),
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO message_attachments (id,message_id,kind,data_url,made)
               VALUES (:id,:message_id,:kind,:data_url,:made)""",
            row,
        )
    return row


def message_attachments(message_ids: list[str], kind: str = "image") -> dict[str, list[str]]:
    """按类型取附件。图片返回缩略图的 data URL，文件返回文件名。"""
    ids = list(dict.fromkeys(message_ids))
    if not ids:
        return {}
    marks = ",".join("?" for _ in ids)
    with conn() as cx:
        rows = cx.execute(
            f"""SELECT message_id,data_url FROM message_attachments
                WHERE message_id IN ({marks}) AND kind=? ORDER BY made ASC, rowid ASC""",
            [*ids, kind],
        ).fetchall()
    result: dict[str, list[str]] = {}
    for row in rows:
        result.setdefault(row["message_id"], []).append(row["data_url"])
    return result


def message_get(message_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute("SELECT rowid,* FROM messages WHERE id=?", (message_id,)).fetchone()
    return dict(row) if row else None


def message_assistant_turn(message_id: str) -> list[dict]:
    """Return assistant chat bubbles between the surrounding user messages."""
    with conn() as cx:
        selected = cx.execute(
            "SELECT rowid, chat_id FROM messages WHERE id=?", (message_id,)
        ).fetchone()
        if not selected:
            return []
        lower = cx.execute(
            "SELECT COALESCE(MAX(rowid), 0) AS boundary FROM messages "
            "WHERE chat_id=? AND role='user' AND rowid<?",
            (selected["chat_id"], selected["rowid"]),
        ).fetchone()["boundary"]
        upper_row = cx.execute(
            "SELECT MIN(rowid) AS boundary FROM messages "
            "WHERE chat_id=? AND role='user' AND rowid>?",
            (selected["chat_id"], selected["rowid"]),
        ).fetchone()
        upper = upper_row["boundary"] if upper_row and upper_row["boundary"] is not None else selected["rowid"] + 10_000_000_000
        rows = cx.execute(
            "SELECT rowid, * FROM messages WHERE chat_id=? AND role='assistant' "
            "AND origin='chat' AND rowid>? AND rowid<? ORDER BY rowid",
            (selected["chat_id"], lower, upper),
        ).fetchall()
    return [dict(row) for row in rows]


def message_assistant_reply_turn(message_id: str) -> list[dict]:
    """Return every persisted bubble produced by the same assistant reply."""
    selected = message_get(message_id)
    if not selected or selected.get("role") != "assistant":
        return []
    candidates = message_assistant_turn(message_id)
    try:
        selected_usage = json.loads(selected.get("usage_json") or "{}")
        turn_id = str(selected_usage.get("tts_turn_id") or "")
    except (TypeError, json.JSONDecodeError):
        turn_id = ""
    if turn_id:
        matched = []
        for item in candidates:
            try:
                usage = json.loads(item.get("usage_json") or "{}")
            except (TypeError, json.JSONDecodeError):
                continue
            if str(usage.get("tts_turn_id") or "") == turn_id:
                matched.append(item)
        if matched:
            return matched
    # Older split replies predate turn metadata; their user-message boundaries
    # are the only durable grouping signal available.
    return candidates or [selected]


def message_list(chat_id: str, limit: int = 400, before: int | None = None) -> list:
    with conn() as cx:
        if before:
            rows = cx.execute(
                "SELECT rowid, * FROM messages WHERE chat_id=? AND rowid<? "
                "ORDER BY rowid DESC LIMIT ?",
                (chat_id, before, limit),
            ).fetchall()
        else:
            rows = cx.execute(
                "SELECT rowid, * FROM messages WHERE chat_id=? "
                "ORDER BY rowid DESC LIMIT ?",
                (chat_id, limit),
            ).fetchall()
    return [dict(r) for r in reversed(rows)]


def message_last_made(chat_id: str, role: str = "") -> int:
    """Return the last persisted message timestamp for heartbeat scheduling."""
    with conn() as cx:
        if role:
            row = cx.execute(
                "SELECT COALESCE(MAX(made),0) AS made FROM messages WHERE chat_id=? AND role=?",
                (chat_id, role),
            ).fetchone()
        else:
            row = cx.execute(
                "SELECT COALESCE(MAX(made),0) AS made FROM messages WHERE chat_id=?",
                (chat_id,),
            ).fetchone()
    return int(row["made"] if row else 0)


# 「条」和「行」不是一回事：回复会自动分条，一段话拆成三五个气泡，每个气泡
# 各占一行。按行数算，「最近 80 条」只剩十几轮。窗口和做卡的线都按「条」算——
# 同一方连着发的几个气泡算一条。空的占位行不算。

def turn_start_rowid(chat_id: str, turns: int) -> int:
    """倒数第 turns 条从哪一行开始。不够 turns 条返回 0，意思是「从头」。"""
    if turns <= 0:
        return 0
    with conn() as cx:
        rows = cx.execute(
            "SELECT rowid, role FROM messages WHERE chat_id=? AND content<>'' "
            "ORDER BY rowid DESC",
            (chat_id,),
        )
        count, last_role, start = 0, None, 0
        for row in rows:
            if row["role"] != last_role:
                if count == turns:
                    return start
                count += 1
                last_role = row["role"]
            start = int(row["rowid"])
    return 0


def message_rows_from(chat_id: str, start_rowid: int) -> int:
    """从 start_rowid 到最新一共几行（占位行也算，跟 message_list 的 limit 一个口径）。"""
    with conn() as cx:
        row = cx.execute(
            "SELECT COUNT(*) AS n FROM messages WHERE chat_id=? AND rowid>=?",
            (chat_id, max(0, int(start_rowid))),
        ).fetchone()
    return int(row["n"] if row else 0)


def message_cache_history_count(chat_id: str, start_rowid: int) -> int:
    """Count prompt-history turns from a cache anchor (consecutive same-role bubbles = one)."""
    with conn() as cx:
        rows = cx.execute(
            "SELECT role FROM messages "
            "WHERE chat_id=? AND rowid>=? AND role IN ('user','assistant','system') "
            "AND content<>'' ORDER BY rowid ASC",
            (chat_id, max(0, int(start_rowid))),
        )
        count, last_role = 0, None
        for row in rows:
            if row["role"] != last_role:
                count += 1
                last_role = row["role"]
    return count


def chat_days(month: str, assistant: str | None = None) -> dict[str, int]:
    """某个月（YYYY-MM，北京时间）里每天和这个助手聊了多少句。没聊的日子不出现。"""
    assistant = clean_assistant(assistant or current_assistant())
    with conn() as cx:
        rows = cx.execute(
            """SELECT date(m.made + 28800, 'unixepoch') AS day, COUNT(*) AS n
               FROM messages m JOIN chats c ON c.id=m.chat_id
               WHERE m.role IN ('user','assistant') AND c.assistant=?
                 AND strftime('%Y-%m', m.made + 28800, 'unixepoch')=?
               GROUP BY day""", (assistant, month)
        ).fetchall()
    return {row["day"]: row["n"] for row in rows}


def chat_day(day: str, assistant: str | None = None) -> list[dict]:
    """某一天（YYYY-MM-DD，北京时间）聊过的对话，按那天第一句的时间排。

    每间对话给出那天的第一句（点进去就跳到这里）、几点到几点、一共几句。
    """
    assistant = clean_assistant(assistant or current_assistant())
    with conn() as cx:
        rows = cx.execute(
            """SELECT m.id,m.chat_id,m.role,m.content,m.made,c.name FROM messages m JOIN chats c ON c.id=m.chat_id
               WHERE m.role IN ('user','assistant') AND c.assistant=? AND date(m.made + 28800, 'unixepoch')=?
               ORDER BY m.made ASC, m.rowid ASC""", (assistant, day)
        ).fetchall()
    chats: dict[str, dict] = {}
    for row in rows:
        item = chats.get(row["chat_id"])
        if item is None:
            item = chats[row["chat_id"]] = {
                "chat_id": row["chat_id"], "chat_name": row["name"] or "新对话",
                "message_id": row["id"], "first": row["made"], "last": row["made"],
                "count": 0, "snippet": "",
            }
        item["last"] = row["made"]
        item["count"] += 1
        if not item["snippet"] and row["role"] == "user":
            item["snippet"] = " ".join((row["content"] or "").split())[:120]
    for item in chats.values():
        item["from"] = datetime.fromtimestamp(item["first"], CN_TZ).strftime("%H:%M")
        item["to"] = datetime.fromtimestamp(item["last"], CN_TZ).strftime("%H:%M")
    return list(chats.values())


def find_everywhere(query: str, limit: int = 80, assistant: str | None = None) -> list[dict]:
    """按最近更新时间翻聊天与 Dwell 里可见的文字。数据库很小，LIKE 足够稳。

    只翻当前助手的聊天。ChatGPT 那边没有 Journal，日记、收藏、悄悄话、夜记不出现；
    日历两边共用，都能翻到。
    """
    assistant = clean_assistant(assistant or current_assistant())
    query = query.strip()[:60]
    if not query:
        return []
    like = f"%{query}%"

    def stamp(value: int, fallback: str = "") -> str:
        if fallback:
            return fallback
        return datetime.fromtimestamp(value, CN_TZ).strftime("%m月%d日")

    def snippet(value: str) -> str:
        text = " ".join((value or "").split())
        at = text.lower().find(query.lower())
        if at < 0:
            return text[:180]
        start = max(0, at - 42)
        end = min(len(text), at + len(query) + 110)
        return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")

    hits: list[dict] = []
    with conn() as cx:
        messages = cx.execute(
            """SELECT m.id AS message_id,m.chat_id,m.content,m.made,c.name FROM messages m JOIN chats c ON c.id=m.chat_id
               WHERE m.content LIKE ? AND c.assistant=? ORDER BY m.made DESC LIMIT ?""", (like, assistant, limit)
        ).fetchall()
        diary = cx.execute(
            """SELECT date,title,body,keywords,made FROM diary
               WHERE locked=0 AND (title LIKE ? OR body LIKE ? OR keywords LIKE ?)
               ORDER BY date DESC,made DESC LIMIT ?""", (like, like, like, limit)
        ).fetchall()
        personal = cx.execute("SELECT text,at FROM her_diary WHERE text LIKE ? ORDER BY at DESC LIMIT ?", (like, limit)).fetchall()
        quotes = cx.execute("SELECT date,quote,note,made FROM quotes WHERE quote LIKE ? OR note LIKE ? ORDER BY made DESC LIMIT ?", (like, like, limit)).fetchall()
        whispers = cx.execute("SELECT who,text,at FROM whispers WHERE text LIKE ? ORDER BY at DESC LIMIT ?", (like, limit)).fetchall()
        nights = cx.execute("SELECT date,hm,text,made FROM night WHERE text LIKE ? ORDER BY date DESC,hm DESC LIMIT ?", (like, limit)).fetchall()
        events = cx.execute("SELECT date,time,text,made FROM cal_events WHERE text LIKE ? ORDER BY date DESC,time DESC LIMIT ?", (like, limit)).fetchall()
    if assistant != DEFAULT_ASSISTANT:
        diary = personal = quotes = whispers = nights = []

    for row in messages:
        hits.append({"kind": "聊天 · " + (row["name"] or "新对话"), "date": stamp(row["made"]), "snippet": snippet(row["content"]), "at": row["made"], "chat_id": row["chat_id"], "chat_name": row["name"] or "新对话", "message_id": row["message_id"]})
    for row in diary:
        hits.append({"kind": "日记", "date": row["date"], "snippet": snippet(" ".join(filter(None, [row["title"], row["keywords"], row["body"]]))), "at": row["made"]})
    for row in personal:
        hits.append({"kind": "我的日记", "date": stamp(row["at"]), "snippet": snippet(row["text"]), "at": row["at"]})
    for row in quotes:
        hits.append({"kind": "收藏的话", "date": row["date"], "snippet": snippet(row["quote"] + " " + row["note"]), "at": row["made"]})
    for row in whispers:
        hits.append({"kind": "悄悄话 · " + ("你" if row["who"] == "her" else "Cloudy"), "date": stamp(row["at"]), "snippet": snippet(row["text"]), "at": row["at"]})
    for row in nights:
        hits.append({"kind": "夜记", "date": row["date"] + (" · " + row["hm"] if row["hm"] else ""), "snippet": snippet(row["text"]), "at": row["made"]})
    for row in events:
        hits.append({"kind": "日历", "date": row["date"] + (" · " + row["time"] if row["time"] else ""), "snippet": snippet(row["text"]), "at": row["made"]})
    return sorted(hits, key=lambda item: item["at"], reverse=True)[:max(1, min(limit, 80))]


# ---------------------------------------------------------------- 聊天长期上下文

def chat_memory_get(chat_id: str) -> dict:
    """返回派生摘要状态；不存在时给一个未启用的空状态。"""
    with conn() as cx:
        row = cx.execute(
            "SELECT * FROM chat_memory_state WHERE chat_id=?", (chat_id,)
        ).fetchone()
        total = cx.execute(
            "SELECT COUNT(*) FROM messages WHERE chat_id=? AND content<>''", (chat_id,)
        ).fetchone()[0]
        last = cx.execute(
            "SELECT COALESCE(MAX(rowid),0) FROM messages WHERE chat_id=?", (chat_id,)
        ).fetchone()[0]
        segments = cx.execute(
            "SELECT COUNT(*) FROM chat_memory_segments WHERE chat_id=?", (chat_id,)
        ).fetchone()[0]
        draft = cx.execute(
            "SELECT overview,through_rowid,generated_at FROM chat_memory_drafts WHERE chat_id=?",
            (chat_id,),
        ).fetchone()
        version_count = cx.execute(
            "SELECT COUNT(*) FROM chat_memory_versions WHERE chat_id=?", (chat_id,)
        ).fetchone()[0]
    out = dict(row) if row else {
        "chat_id": chat_id, "enabled": 0, "overview": "", "through_rowid": 0,
        "status": "idle", "error": "", "generated_at": 0,
    }
    out["enabled"] = bool(out["enabled"])
    out["message_count"] = int(total)
    out["last_rowid"] = int(last)
    out["segment_count"] = int(segments)
    out["has_draft"] = bool(draft)
    out["draft_overview"] = str(draft["overview"]) if draft else ""
    out["draft_through_rowid"] = int(draft["through_rowid"]) if draft else 0
    out["draft_generated_at"] = int(draft["generated_at"]) if draft else 0
    out["version_count"] = int(version_count)
    return out


def chat_memory_set_status(chat_id: str, status: str, error: str = "", enabled: bool | None = None) -> None:
    current = chat_memory_get(chat_id)
    values = {
        "chat_id": chat_id,
        "enabled": int(current["enabled"] if enabled is None else enabled),
        "overview": current["overview"],
        "through_rowid": current["through_rowid"],
        "status": status,
        "error": error[:1000],
        "generated_at": current["generated_at"],
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO chat_memory_state
               (chat_id,enabled,overview,through_rowid,status,error,generated_at)
               VALUES (:chat_id,:enabled,:overview,:through_rowid,:status,:error,:generated_at)
               ON CONFLICT(chat_id) DO UPDATE SET enabled=excluded.enabled,
               status=excluded.status,error=excluded.error""",
            values,
        )


def chat_memory_reset(chat_id: str) -> None:
    """让重建从原文开始；正式记忆和历史版本始终保留到用户采用新草稿。"""
    with conn() as cx:
        cx.execute("DELETE FROM chat_memory_segments WHERE chat_id=?", (chat_id,))
        cx.execute("DELETE FROM chat_memory_drafts WHERE chat_id=?", (chat_id,))
        cx.execute(
            """INSERT INTO chat_memory_state
               (chat_id,enabled,overview,through_rowid,status,error,generated_at)
               VALUES (?,1,'',0,'queued','',0)
               ON CONFLICT(chat_id) DO UPDATE SET enabled=1,status='queued',error=''""",
            (chat_id,),
        )

def chat_memory_add_segment(chat_id: str, start_rowid: int, end_rowid: int, content: str) -> dict:
    row = {
        "id": new_id(), "chat_id": chat_id, "start_rowid": start_rowid,
        "end_rowid": end_rowid, "content": content.strip()[:12000], "made": int(time.time()),
    }
    with conn() as cx:
        cx.execute(
            """INSERT INTO chat_memory_segments (id,chat_id,start_rowid,end_rowid,content,made)
               VALUES (:id,:chat_id,:start_rowid,:end_rowid,:content,:made)""", row
        )
    return row


def chat_memory_segments(chat_id: str) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM chat_memory_segments WHERE chat_id=? ORDER BY start_rowid ASC",
            (chat_id,),
        ).fetchall()
    return [dict(row) for row in rows]


CHAT_MEMORY_VERSION_LIMIT = 10


def _chat_memory_prune_versions(
    cx: sqlite3.Connection, chat_id: str, keep: int = CHAT_MEMORY_VERSION_LIMIT
) -> None:
    """每个聊天只保留最近的摘要版本，避免历史无限增长。"""
    rows = cx.execute(
        """SELECT id FROM chat_memory_versions
           WHERE chat_id=? ORDER BY made DESC, rowid DESC""",
        (chat_id,),
    ).fetchall()
    stale = rows[max(1, int(keep)):]
    if stale:
        cx.executemany(
            "DELETE FROM chat_memory_versions WHERE id=?",
            [(row["id"],) for row in stale],
        )


def _chat_memory_archive(cx: sqlite3.Connection, current: dict, reason: str) -> None:
    overview = str(current.get("overview") or "").strip()
    if not overview:
        return
    cx.execute(
        """INSERT INTO chat_memory_versions (id,chat_id,overview,through_rowid,reason,made)
           VALUES (?,?,?,?,?,?)""",
        (
            new_id(), current["chat_id"], overview, int(current.get("through_rowid") or 0),
            reason[:80], int(time.time()),
        ),
    )
    _chat_memory_prune_versions(cx, current["chat_id"])


def chat_memory_stage(chat_id: str, overview: str, through_rowid: int) -> None:
    """保存待确认草稿；Cloudy 继续使用原来的正式记忆。"""
    now = int(time.time())
    with conn() as cx:
        cx.execute(
            """INSERT INTO chat_memory_drafts (chat_id,overview,through_rowid,generated_at)
               VALUES (?,?,?,?)
               ON CONFLICT(chat_id) DO UPDATE SET overview=excluded.overview,
               through_rowid=excluded.through_rowid,generated_at=excluded.generated_at""",
            (chat_id, overview.strip()[:12000], int(through_rowid), now),
        )
        cx.execute(
            """INSERT INTO chat_memory_state
               (chat_id,enabled,overview,through_rowid,status,error,generated_at)
               VALUES (?,1,'',0,'review','',0)
               ON CONFLICT(chat_id) DO UPDATE SET enabled=1,status='review',error=''""",
            (chat_id,),
        )


def chat_memory_accept_draft(chat_id: str, overview: str) -> None:
    """采用用户审过的草稿，并在替换前保存当前正式版本。"""
    current = chat_memory_get(chat_id)
    now = int(time.time())
    with conn() as cx:
        draft = cx.execute(
            "SELECT through_rowid FROM chat_memory_drafts WHERE chat_id=?", (chat_id,)
        ).fetchone()
        if not draft:
            raise ValueError("没有待确认的长期记忆草稿")
        chosen = overview.strip()[:12000]
        if chosen != str(current.get("overview") or "").strip():
            _chat_memory_archive(cx, current, "采用新草稿")
        cx.execute(
            """INSERT INTO chat_memory_state
               (chat_id,enabled,overview,through_rowid,status,error,generated_at)
               VALUES (?,1,?,?,'ready','',?)
               ON CONFLICT(chat_id) DO UPDATE SET enabled=1,overview=excluded.overview,
               through_rowid=excluded.through_rowid,status='ready',error='',
               generated_at=excluded.generated_at""",
            (chat_id, chosen, int(draft["through_rowid"]), now),
        )
        cx.execute("DELETE FROM chat_memory_drafts WHERE chat_id=?", (chat_id,))


def chat_memory_discard_draft(chat_id: str) -> None:
    current = chat_memory_get(chat_id)
    with conn() as cx:
        cx.execute("DELETE FROM chat_memory_drafts WHERE chat_id=?", (chat_id,))
        cx.execute(
            "UPDATE chat_memory_state SET status=?,error='' WHERE chat_id=?",
            ("ready" if current.get("overview") else "idle", chat_id),
        )


def chat_memory_save_overview(chat_id: str, overview: str) -> None:
    """保存用户直接编辑的正式记忆，并在替换前保留旧版本。"""
    current = chat_memory_get(chat_id)
    chosen = overview.strip()[:12000]
    now = int(time.time())
    with conn() as cx:
        if chosen != str(current.get("overview") or "").strip():
            _chat_memory_archive(cx, current, "手动编辑")
        cx.execute(
            """INSERT INTO chat_memory_state
               (chat_id,enabled,overview,through_rowid,status,error,generated_at)
               VALUES (?,1,?,?,'ready','',?)
               ON CONFLICT(chat_id) DO UPDATE SET enabled=1,overview=excluded.overview,
               status='ready',error='',generated_at=excluded.generated_at""",
            (chat_id, chosen, int(current["through_rowid"]), now),
        )


def chat_memory_versions(
    chat_id: str, limit: int = CHAT_MEMORY_VERSION_LIMIT
) -> list[dict]:
    with conn() as cx:
        _chat_memory_prune_versions(cx, chat_id)
        rows = cx.execute(
            """SELECT id,overview,through_rowid,reason,made FROM chat_memory_versions
               WHERE chat_id=? ORDER BY made DESC, rowid DESC LIMIT ?""",
            (chat_id, max(1, min(int(limit), CHAT_MEMORY_VERSION_LIMIT))),
        ).fetchall()
    return [dict(row) for row in rows]


def chat_memory_restore_version(chat_id: str, version_id: str) -> None:
    """恢复旧文本；保留当前覆盖水位，避免重复压缩已经处理过的消息。"""
    current = chat_memory_get(chat_id)
    now = int(time.time())
    with conn() as cx:
        version = cx.execute(
            "SELECT overview FROM chat_memory_versions WHERE id=? AND chat_id=?",
            (version_id, chat_id),
        ).fetchone()
        if not version:
            raise ValueError("没有找到这个长期记忆版本")
        restored = str(version["overview"]).strip()[:12000]
        if restored != str(current.get("overview") or "").strip():
            _chat_memory_archive(cx, current, "恢复旧版前")
        cx.execute(
            """UPDATE chat_memory_state SET enabled=1,overview=?,status='ready',
               error='',generated_at=? WHERE chat_id=?""",
            (restored, now, chat_id),
        )
        cx.execute("DELETE FROM chat_memory_drafts WHERE chat_id=?", (chat_id,))


def messages_around(chat_id: str, first_rowid: int, last_rowid: int, pad: int = 3) -> list[dict]:
    """[first, last] 之间的原消息，前后各多带 pad 条上下文。空消息（没写完的占位）不算。"""
    first, last = int(first_rowid), int(last_rowid)
    with conn() as cx:
        before = cx.execute(
            """SELECT rowid,id,role,content,made FROM messages
               WHERE chat_id=? AND rowid<? AND content<>'' ORDER BY rowid DESC LIMIT ?""",
            (chat_id, first, int(pad)),
        ).fetchall()
        middle = cx.execute(
            """SELECT rowid,id,role,content,made FROM messages
               WHERE chat_id=? AND rowid>=? AND rowid<=? AND content<>'' ORDER BY rowid ASC LIMIT 400""",
            (chat_id, first, last),
        ).fetchall()
        after = cx.execute(
            """SELECT rowid,id,role,content,made FROM messages
               WHERE chat_id=? AND rowid>? AND content<>'' ORDER BY rowid ASC LIMIT ?""",
            (chat_id, last, int(pad)),
        ).fetchall()
    return [dict(row) for row in [*reversed(before), *middle, *after]]


def messages_before(chat_id: str, rowid: int, limit: int) -> list[dict]:
    """rowid 之前的最后几条原消息，按时间顺序。"""
    with conn() as cx:
        rows = cx.execute(
            """SELECT rowid,id,role,content,made FROM messages
               WHERE chat_id=? AND rowid<? AND content<>'' ORDER BY rowid DESC LIMIT ?""",
            (chat_id, int(rowid), int(limit)),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def chat_memory_source_messages(chat_id: str, after_rowid: int, before_rowid: int, limit: int) -> list[dict]:
    """取尚未进入摘要的原始消息，按时间顺序，含 rowid 供水位线追踪。"""
    with conn() as cx:
        rows = cx.execute(
            """SELECT rowid,id,role,content,made FROM messages
               WHERE chat_id=? AND rowid>? AND rowid<=? AND content<>''
               ORDER BY rowid ASC LIMIT ?""",
            (chat_id, int(after_rowid), int(before_rowid), int(limit)),
        ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------- 聊天记忆卡片

def _memory_card_dict(row: sqlite3.Row | dict | None) -> dict | None:
    if not row:
        return None
    item = dict(row)
    try:
        topics = json.loads(item.pop("topics_json", "[]"))
    except (TypeError, json.JSONDecodeError):
        topics = []
    item["topics"] = [str(topic) for topic in topics if str(topic).strip()]
    item["source_rowids"] = _source_rowids(item.pop("source_rowids_json", "[]"))
    # 向量只给检索用，一张卡几千个数字。界面用不着，别跟着卡片一起发出去。
    item.pop("embedding_json", None)
    if "timeline_json" in item:
        item["timeline"] = card_timeline(item)
        item.pop("timeline_json", None)
    item.pop("source_made", None)
    return item


def _day(stamp) -> str:
    try:
        return datetime.fromtimestamp(int(stamp or 0), CN_TZ).strftime("%Y-%m-%d") if stamp else ""
    except (ValueError, OSError, OverflowError):
        return ""


def _clean_nodes(nodes) -> list[dict]:
    out = []
    for node in nodes if isinstance(nodes, list) else []:
        if not isinstance(node, dict):
            continue
        text = str(node.get("text") or "").strip()[:1200]
        date = str(node.get("date") or "").strip()[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            date = ""
        if text:
            out.append({"date": date, "text": text})
    # 按发生的日子排；没日子的放最前（多半是事情的起头），同一天的保持原来的先后。
    return sorted(out, key=lambda n: n["date"] or "0000")


def card_timeline(card: dict) -> list[dict]:
    """主卡的时间线。老主卡还没拆成节点：整段正文算一个节点，日子取它的来源消息。"""
    if card.get("thread_role") != "main":
        return []
    try:
        nodes = _clean_nodes(json.loads(card.get("timeline_json") or "[]"))
    except (TypeError, json.JSONDecodeError):
        nodes = []
    if nodes:
        return nodes
    text = str(card.get("content") or "").strip()
    return [{"date": _day(card.get("source_made") or card.get("made")), "text": text}] if text else []


def render_timeline(nodes: list[dict]) -> str:
    """时间线拼成正文：一个节点一段，前面写日子。给模型读、给检索用。"""
    return "\n\n".join(f"{n['date']}：{n['text']}" if n.get("date") else n["text"] for n in nodes)


def _source_rowids(raw) -> list[int]:
    try:
        values = json.loads(raw or "[]") if isinstance(raw, str) else (raw or [])
    except (TypeError, json.JSONDecodeError):
        return []
    out = set()
    for value in values if isinstance(values, list) else []:
        try:
            number = int(value)
        except (TypeError, ValueError):
            continue
        if number > 0:
            out.add(number)
    return sorted(out)


def _source_fields(rowids, start: int, end: int) -> tuple[str, int, int]:
    """依据的原消息落在 [start, end] 里的才算；有就用它们收窄来源范围。"""
    kept = [rowid for rowid in _source_rowids(rowids) if start <= rowid <= end] if end else []
    if kept:
        return json.dumps(kept), kept[0], kept[-1]
    return "[]", start, end


MEMORY_POOL_VERSION_KEY = "memory_pool_version"


def memory_pool_version() -> str:
    """记忆池改过几次。续会话的通道拿它当指纹的一部分。

    已经递给 Claude Code 的卡是死的——它把整段会话都记着，删卡、改卡、归档
    都追不回来。只有重开一段会话才能让它真的忘掉，所以池子一动就要让指纹
    对不上。版本是全局的：互通开着时一个窗口改的卡本来就会进别的窗口的池子，
    分窗口记反而会漏。
    """
    return setting_get(MEMORY_POOL_VERSION_KEY, "0")


def memory_pool_touch() -> None:
    with conn() as cx:
        cx.execute(
            "INSERT INTO settings (key,value) VALUES (?,'1') "
            "ON CONFLICT(key) DO UPDATE SET "
            "value=CAST(CAST(settings.value AS INTEGER)+1 AS TEXT)",
            (MEMORY_POOL_VERSION_KEY,),
        )


def memory_card_state_get(chat_id: str) -> dict:
    with conn() as cx:
        row = cx.execute(
            "SELECT status,error,note,generated_at FROM memory_card_state WHERE chat_id=?",
            (chat_id,),
        ).fetchone()
        draft_count = cx.execute(
            "SELECT COUNT(*) FROM memory_card_drafts WHERE chat_id=?", (chat_id,)
        ).fetchone()[0]
        card_count = cx.execute(
            "SELECT COUNT(*) FROM memory_cards WHERE chat_id=? AND status<>'archived'", (chat_id,)
        ).fetchone()[0]
    out = dict(row) if row else {"status": "idle", "error": "", "note": "", "generated_at": 0}
    out["draft_count"] = int(draft_count)
    out["card_count"] = int(card_count)
    return out


def memory_card_state_set(chat_id: str, status: str, error: str = "",
                          generated: bool = False, note: str | None = None) -> None:
    """note=None 表示不动它；传空串才是清掉。

    状态在不少地方被顺手刷新（比如打开面板时），那些地方不该把上一趟留下的
    「丢了几张卡」抹掉——只有真正跑了一趟的人才有资格改写它。
    """
    now = int(time.time()) if generated else 0
    with conn() as cx:
        cx.execute(
            """INSERT INTO memory_card_state (chat_id,status,error,note,generated_at)
               VALUES (?,?,?,?,?)
               ON CONFLICT(chat_id) DO UPDATE SET status=excluded.status,error=excluded.error,
               note=CASE WHEN ? THEN excluded.note ELSE memory_card_state.note END,
               generated_at=CASE WHEN excluded.generated_at>0 THEN excluded.generated_at
                                 ELSE memory_card_state.generated_at END""",
            (chat_id, status[:40], error[:1000], (note or "")[:1000], now,
             1 if note is not None else 0),
        )


def memory_card_list(chat_id: str, include_archived: bool = False) -> list[dict]:
    """记忆控制台看到的卡片。

    互通开着时列出整个公共池——模型看的就是这些，控制台只显示本窗口那几张
    会让人以为记忆丢了。每张卡带上 chat_name，界面才说得清它是哪个窗口记下的；
    chat_id 本来就在，前端据此把编辑和归档发给卡片真正的归属聊天。
    """
    ids = memory_shared_chat_ids(chat_assistant(chat_id)) if memory_shared_enabled(chat_id) else [chat_id]
    if chat_id not in ids:
        ids = [*ids, chat_id]
    marks = ",".join("?" for _ in ids)
    archived = "" if include_archived else "AND c.status<>'archived' "
    with conn() as cx:
        rows = cx.execute(
            f"SELECT c.*, ch.name AS chat_name FROM memory_cards c "
            f"LEFT JOIN chats ch ON ch.id=c.chat_id "
            f"WHERE c.chat_id IN ({marks}) {archived}"
            f"ORDER BY c.updated DESC, c.rowid DESC",
            ids,
        ).fetchall()
    return [_memory_card_dict(row) for row in rows]


# 控制台列卡片要的那些列：不带向量，向量动辄几十 KB 一张。
_CARD_LIST_COLUMNS = (
    "c.id,c.chat_id,c.content,c.memory_type,c.topics_json,c.importance,c.retention,"
    "c.valid_until,c.surface_scope,c.status,c.source_segment_id,c.source_start_rowid,"
    "c.source_end_rowid,c.source_rowids_json,c.made,c.updated,c.undated,c.shared_from,c.thread,c.thread_role,"
    "c.timeline_json,(SELECT m.made FROM messages m WHERE m.rowid=c.source_start_rowid) AS source_made,"
    "(SELECT COUNT(*) FROM memory_cards s WHERE s.shared_from=c.id AND s.status<>'archived') AS shared_count"
)


def _memory_card_pool(chat_id: str) -> list[str]:
    ids = memory_shared_chat_ids(chat_assistant(chat_id)) if memory_shared_enabled(chat_id) else [chat_id]
    return ids if chat_id in ids else [*ids, chat_id]


def memory_card_page(chat_id: str, query: str = "", scope: str = "all",
                     limit: int = 30, offset: int = 0, topic: str = "", thread: str = "") -> dict:
    """记忆控制台分页看卡：最近改过的在前，一次一页。

    搜索和筛选在这里对整个卡池做，不是只在已经发到界面上的那几页里找。
    scope：all / active / hidden / high（固定保留）/ archived。归档是单独一档，
    选它只看归档，其余几档都不含归档——和界面原来的筛法一样。
    topic：只看带这个类别的卡（健康与安全、日程……）；空＝全部类别。
    """
    ids = _memory_card_pool(chat_id)
    marks = ",".join("?" for _ in ids)
    where = [f"c.chat_id IN ({marks})"]
    args: list = list(ids)
    if scope == "archived":
        where.append("c.status='archived'")
    else:
        where.append("c.status<>'archived'")
        if scope in {"active", "hidden"}:
            where.append("c.status=?"); args.append(scope)
        elif scope == "high":
            where.append("c.importance='high'")
    topic = str(topic or "").strip()
    if topic and re.fullmatch(r"[a-z_]{1,40}", topic):
        where.append("c.topics_json LIKE ?")
        args.append(f'%"{topic}"%')
    thread = str(thread or "").strip()[:40]
    if thread:
        where.append("c.thread=?")
        args.append(thread)
    query = str(query or "").strip()[:80]
    if query:
        where.append("c.content LIKE ? ESCAPE '\\'")
        args.append("%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
    limit = max(1, min(int(limit or 30), 200))
    offset = max(0, int(offset or 0))
    sql_where = " AND ".join(where)
    with conn() as cx:
        total = cx.execute(f"SELECT COUNT(*) FROM memory_cards c WHERE {sql_where}", args).fetchone()[0]
        rows = cx.execute(
            f"SELECT {_CARD_LIST_COLUMNS}, ch.name AS chat_name FROM memory_cards c "
            f"LEFT JOIN chats ch ON ch.id=c.chat_id WHERE {sql_where} "
            # 按事件看时主卡排第一，副卡跟在后面。
            f"ORDER BY {'(c.thread_role=' + chr(39) + 'main' + chr(39) + ') DESC, ' if thread else ''}"
            f"c.updated DESC, c.rowid DESC LIMIT ? OFFSET ?",
            [*args, limit, offset],
        ).fetchall()
        counts = cx.execute(
            f"SELECT SUM(status<>'archived') AS active, SUM(status='archived') AS archived "
            f"FROM memory_cards WHERE chat_id IN ({marks})", ids,
        ).fetchone()
    return {
        "items": [_memory_card_dict(row) for row in rows],
        "total": int(total or 0),
        "counts": {"active": int(counts["active"] or 0), "archived": int(counts["archived"] or 0)},
    }


def memory_card_threads(chat_id: str) -> list[dict]:
    """卡池里有哪些事件、各几张卡：记忆卡页拿来按事件筛。"""
    ids = _memory_card_pool(chat_id)
    with conn() as cx:
        rows = cx.execute(
            f"SELECT thread, COUNT(*) AS count, SUM(thread_role='main') AS mains FROM memory_cards "
            f"WHERE chat_id IN ({','.join('?' for _ in ids)}) "
            "AND status<>'archived' AND thread<>'' GROUP BY thread ORDER BY MAX(updated) DESC",
            ids,
        ).fetchall()
    return [{"thread": row["thread"], "count": int(row["count"]), "has_main": bool(row["mains"])}
            for row in rows]


class ThreadMainExists(ValueError):
    """这件事已经有主卡了；带着那张卡，界面上好问她要不要把它改成副卡。"""

    def __init__(self, card: dict):
        super().__init__(f"「{card.get('thread')}」已经有主卡了")
        self.card = card


def _thread_main(cx: sqlite3.Connection, ids: list[str], thread: str, exclude: str = "") -> dict | None:
    if not thread:
        return None
    row = cx.execute(
        f"SELECT * FROM memory_cards WHERE chat_id IN ({','.join('?' for _ in ids)}) "
        "AND thread=? AND thread_role='main' AND status<>'archived' AND id<>? ORDER BY updated DESC LIMIT 1",
        [*ids, thread, exclude or ""],
    ).fetchone()
    return _memory_card_dict(row)


def memory_thread_main(chat_id: str, thread: str, exclude: str = "") -> dict | None:
    """这件事的主卡（整个卡池里只有一张）。"""
    with conn() as cx:
        return _thread_main(cx, _memory_card_pool(chat_id), thread, exclude)


def _settle_main(cx: sqlite3.Connection, ids: list[str], card_id: str, thread: str,
                 role: str, demote_other: bool) -> None:
    """一件事只能有一张主卡：要把这张设成主卡、而那件事已经有了，
    她点过「把原来那张改成副卡」才改，不然拦下来问她。"""
    if role != "main":
        return
    other = _thread_main(cx, ids, thread, card_id)
    if not other:
        return
    if not demote_other:
        raise ThreadMainExists(other)
    cx.execute("UPDATE memory_cards SET thread_role='detail',updated=? WHERE id=?",
               (int(time.time()), other["id"]))


def _remember_main_content(cx: sqlite3.Connection, card: dict | sqlite3.Row, new_content: str, reason: str) -> None:
    """主卡改字之前，先把原来的内容存一份。"""
    card = dict(card)
    if card.get("thread_role") != "main":
        return
    old = str(card.get("content") or "").strip()
    if not old or old == str(new_content or "").strip():
        return
    cx.execute(
        "INSERT INTO memory_card_history (id,card_id,content,reason,made) VALUES (?,?,?,?,?)",
        (new_id(), card["id"], old, reason, int(time.time())),
    )


def memory_card_history(chat_id: str, card_id: str) -> list[dict]:
    ids = _memory_card_pool(chat_id)
    with conn() as cx:
        rows = cx.execute(
            f"SELECT h.id,h.content,h.reason,h.made FROM memory_card_history h "
            f"JOIN memory_cards c ON c.id=h.card_id "
            f"WHERE h.card_id=? AND c.chat_id IN ({','.join('?' for _ in ids)}) ORDER BY h.made DESC, h.rowid DESC",
            [card_id, *ids],
        ).fetchall()
    return [dict(row) for row in rows]


def memory_cards_by_id(chat_id: str, card_ids: list[str]) -> list[dict]:
    """待确认里「重新分类」「拆分」要对照的原卡，不管它在不在当前这一页。"""
    card_ids = [str(i) for i in card_ids if i][:200]
    if not card_ids:
        return []
    ids = _memory_card_pool(chat_id)
    with conn() as cx:
        rows = cx.execute(
            f"SELECT {_CARD_LIST_COLUMNS}, ch.name AS chat_name FROM memory_cards c "
            f"LEFT JOIN chats ch ON ch.id=c.chat_id "
            f"WHERE c.chat_id IN ({','.join('?' for _ in ids)}) AND c.id IN ({','.join('?' for _ in card_ids)})",
            [*ids, *card_ids],
        ).fetchall()
    return [_memory_card_dict(row) for row in rows]


def memory_card_add_manual(chat_id: str, chosen: dict) -> dict:
    """她自己写的一张卡：直接生效，不走待确认；没有来源原文，也不带日期。"""
    now = int(time.time())
    row = {
        "id": new_id(), "chat_id": chat_id, "content": chosen["content"],
        "memory_type": chosen["memory_type"],
        "topics_json": json.dumps(chosen["topics"], ensure_ascii=False),
        "importance": chosen["importance"], "retention": chosen["retention"],
        "valid_until": chosen.get("valid_until"), "made": now, "updated": now,
        "thread": str(chosen.get("thread") or "")[:40],
        "thread_role": str(chosen.get("thread_role") or "")[:10],
    }
    with conn() as cx:
        _settle_main(cx, _memory_card_pool(chat_id), row["id"], row["thread"], row["thread_role"],
                     bool(chosen.get("demote_other")))
        cx.execute(
            """INSERT INTO memory_cards
               (id,chat_id,content,memory_type,topics_json,importance,retention,valid_until,
                status,source_segment_id,source_start_rowid,source_end_rowid,made,updated,undated,
                thread,thread_role)
               VALUES (:id,:chat_id,:content,:memory_type,:topics_json,:importance,:retention,
                       :valid_until,'active',NULL,0,0,:made,:updated,1,:thread,:thread_role)""",
            row,
        )
    memory_pool_touch()
    return memory_card_get(chat_id, row["id"])


def memory_card_share(chat_id: str, card_id: str) -> dict:
    """把一张卡复制给另一位助手。

    她挑着共享的多是关于她自己的事（喜好、近况），所以原文照搬。复制之后是两张卡，
    两边各改各的；对方那张进它当前那间聊天的卡池，摘要和按需取回都会用到。
    「哪天发生」跟着原卡走，不算成今天。
    """
    card = memory_card_get(chat_id, card_id)
    if not card or card.get("status") == "archived":
        raise LookupError("没有找到这张记忆卡片")
    if card.get("shared_from"):
        raise ValueError("这张是从另一位那里共享来的，不能再共享回去")
    source = clean_assistant(chat_assistant(chat_id))
    target = next(a for a in ASSISTANTS if a != source)
    with conn() as cx:
        live = cx.execute(
            "SELECT 1 FROM memory_cards WHERE shared_from=? AND status<>'archived'", (card_id,)
        ).fetchone()
        if live:
            raise ValueError(f"已经共享给 {assistant_name(target)} 了")
        saved = cx.execute(
            "SELECT value FROM settings WHERE key=?", (assistant_key("current_chat_id", target),)
        ).fetchone()
        target_chat = ""
        if saved and saved["value"]:
            row = cx.execute(
                "SELECT id FROM chats WHERE id=? AND assistant=?", (saved["value"], target)
            ).fetchone()
            target_chat = row["id"] if row else ""
        if not target_chat:
            row = cx.execute(
                "SELECT id FROM chats WHERE assistant=? ORDER BY made DESC LIMIT 1", (target,)
            ).fetchone()
            target_chat = row["id"] if row else ""
        if not target_chat:
            raise ValueError(f"{assistant_name(target)} 还没有聊天，先去和它说句话吧")
        original = cx.execute(
            "SELECT c.*, (SELECT m.made FROM messages m WHERE m.rowid=c.source_start_rowid) AS source_made "
            "FROM memory_cards c WHERE c.id=?", (card_id,),
        ).fetchone()
        now = int(time.time())
        new_card = new_id()
        cx.execute(
            """INSERT INTO memory_cards
               (id,chat_id,content,memory_type,topics_json,importance,retention,valid_until,
                status,source_segment_id,source_start_rowid,source_end_rowid,made,updated,
                undated,embedding_json,shared_from)
               VALUES (?,?,?,?,?,?,?,?,'active',NULL,0,0,?,?,?,?,?)""",
            (new_card, target_chat, original["content"], original["memory_type"],
             original["topics_json"], original["importance"], original["retention"],
             original["valid_until"], int(original["source_made"] or original["made"] or now), now,
             int(original["undated"] or 0), original["embedding_json"] or "", card_id),
        )
    memory_pool_touch()
    return {"item": memory_card_get(target_chat, new_card), "to": target}


def memory_card_get(chat_id: str, card_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM memory_cards s WHERE s.shared_from=c.id "
            "AND s.status<>'archived') AS shared_count, "
            "(SELECT m.made FROM messages m WHERE m.rowid=c.source_start_rowid) AS source_made "
            "FROM memory_cards c WHERE c.id=? AND c.chat_id=?",
            (card_id, chat_id),
        ).fetchone()
    return _memory_card_dict(row)


def memory_card_draft_list(chat_id: str, with_lines: bool = False) -> list[dict]:
    """with_lines：推荐的书签带上圈中的句子和前后几句，给界面画。"""
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM memory_card_drafts WHERE chat_id=? ORDER BY made ASC, rowid ASC",
            (chat_id,),
        ).fetchall()
    drafts = [_memory_card_dict(row) for row in rows]
    if with_lines:
        for draft in drafts:
            if draft.get("action") == "bookmark":
                draft["lines"] = bookmark_draft_lines(chat_id, draft["source_rowids"])
    return drafts


def memory_card_stage(chat_id: str, proposals: list[dict]) -> int:
    """保存模型建议；相同内容的正式卡片或待审草稿不会重复出现。"""
    now = int(time.time())
    inserted = 0
    pool = _memory_card_pool(chat_id)
    # 已经提出过主卡的事件（这一趟的，和还在待确认里的）：再来一张主卡，就当副卡。
    staged_mains: set[str] = set()
    with conn() as cx:
        staged_mains.update(
            row["thread"] for row in cx.execute(
                "SELECT thread FROM memory_card_drafts WHERE chat_id=? AND action='create' "
                "AND thread_role='main' AND thread<>''",
                (chat_id,),
            ).fetchall()
        )
        existing = {
            re.sub(r"\s+", "", str(row["content"])).casefold()
            for row in cx.execute(
                "SELECT content FROM memory_cards WHERE chat_id=? AND status<>'archived' "
                "UNION ALL SELECT content FROM memory_card_drafts WHERE chat_id=?",
                (chat_id, chat_id),
            ).fetchall()
        }
        for proposal in proposals[:40]:
            content = str(proposal.get("content") or "").strip()[:2400]
            fingerprint = re.sub(r"\s+", "", content).casefold()
            if not content or fingerprint in existing:
                continue
            segment_id = str(proposal.get("source_segment_id") or "") or None
            if segment_id:
                segment = cx.execute(
                    "SELECT start_rowid,end_rowid FROM chat_memory_segments WHERE id=? AND chat_id=?",
                    (segment_id, chat_id),
                ).fetchone()
                if not segment:
                    continue
                source_start = int(segment["start_rowid"])
                source_end = int(segment["end_rowid"])
            else:
                source_start = max(0, int(proposal.get("source_start_rowid") or 0))
                source_end = max(source_start, int(proposal.get("source_end_rowid") or 0))
            rowids_json, source_start, source_end = _source_fields(
                proposal.get("source_rowids"), source_start, source_end
            )
            # 写的是某条还没采用的待确认的完整新版：换掉那一条，它原本要改哪张卡也接过来。
            superseded = None
            if proposal.get("supersedes_draft_id"):
                superseded = cx.execute(
                    "SELECT * FROM memory_card_drafts WHERE id=? AND chat_id=?",
                    (str(proposal["supersedes_draft_id"]), chat_id),
                ).fetchone()
            thread = str(proposal.get("thread") or (superseded["thread"] if superseded else "") or "")[:40]
            role = str(proposal.get("thread_role") or "")[:10] if thread else ""
            if superseded and superseded["thread_role"] == "main" and superseded["thread"] == thread:
                staged_mains.discard(thread)
            action, target = "create", None
            # 主卡一件事只有一张：已经有了，这张就是「在原主卡上更新」，不另起一张。
            main = _thread_main(cx, pool, thread) if thread else None
            wanted = str(proposal.get("replaces_card_id") or "") or None
            if wanted and main and wanted == main["id"]:
                role = "main"
            if role == "main" and main:
                # 已有主卡：这张写的是这一步的走向，采用后接在主卡的时间线后面。
                action, target = "append", main["id"]
            elif role == "main" and thread in staged_mains:
                role = "detail"
            elif wanted:
                # 「这张旧卡过时了，换成这张」：采用后旧卡收进归档。旧卡得是这个窗口里还在用的。
                if cx.execute(
                    "SELECT 1 FROM memory_cards WHERE id=? AND chat_id=? AND status<>'archived'",
                    (wanted, chat_id),
                ).fetchone():
                    action, target = "replace", wanted
            if superseded and action == "create" and superseded["action"] in {"update", "replace", "append"}:
                action, target = superseded["action"], superseded["target_card_id"]
            node_date = str(proposal.get("node_date") or "")[:10]
            if superseded:
                cx.execute("DELETE FROM memory_card_drafts WHERE id=?", (superseded["id"],))
                # 这一步从哪天开始，按早的那条算。
                dates = [d for d in (node_date, str(superseded["node_date"] or "")) if d]
                node_date = min(dates) if dates else ""
            if role == "main":
                staged_mains.add(thread)
            row = {
                "id": new_id(), "chat_id": chat_id,
                "action": action, "target_card_id": target,
                "content": content, "memory_type": str(proposal.get("memory_type") or "stable_fact")[:40],
                "topics_json": json.dumps(proposal.get("topics") or [], ensure_ascii=False),
                "importance": str(proposal.get("importance") or "normal")[:20],
                "retention": str(proposal.get("retention") or "long_term")[:20],
                "valid_until": proposal.get("valid_until") or None, "surface_scope": "chat_only",
                "source_segment_id": segment_id, "source_start_rowid": source_start,
                "source_end_rowid": source_end, "source_rowids_json": rowids_json, "made": now,
                "thread": thread, "thread_role": role,
                "node_date": node_date,
            }
            _insert_draft(cx, row)
            existing.add(fingerprint)
            inserted += 1
    return inserted


def _insert_draft(cx: sqlite3.Connection, row: dict) -> None:
    cx.execute(
        """INSERT INTO memory_card_drafts
           (id,chat_id,action,target_card_id,content,memory_type,topics_json,importance,
            retention,valid_until,surface_scope,source_segment_id,source_start_rowid,
            source_end_rowid,source_rowids_json,made,thread,thread_role,node_date,why,origin,label_state)
           VALUES (:id,:chat_id,:action,:target_card_id,:content,:memory_type,:topics_json,
                   :importance,:retention,:valid_until,:surface_scope,:source_segment_id,
                   :source_start_rowid,:source_end_rowid,:source_rowids_json,:made,:thread,:thread_role,
                   :node_date,:why,:origin,:label_state)""",
        {"thread": "", "thread_role": "", "node_date": "", "why": "", "origin": "", "label_state": "", **row},
    )


def memory_source_span(chat_id: str, item: dict) -> tuple[int, int]:
    """一张卡或一条待确认出自的整段原文范围。

    卡上存的范围已经按依据收窄过；拆分要对照前后文，所以有分段时用整段。
    """
    segment_id = item.get("source_segment_id")
    if segment_id:
        with conn() as cx:
            segment = cx.execute(
                "SELECT start_rowid,end_rowid FROM chat_memory_segments WHERE id=? AND chat_id=?",
                (segment_id, chat_id),
            ).fetchone()
        if segment:
            return int(segment["start_rowid"]), int(segment["end_rowid"])
    return int(item.get("source_start_rowid") or 0), int(item.get("source_end_rowid") or 0)


def memory_card_stage_split(chat_id: str, kind: str, item_id: str, proposals: list[dict]) -> int:
    """把一张卡（或一条还没采用的待确认）拆成几条待确认。

    拆正式卡：采用其中任意一条时，原卡收进归档（可恢复）；一条都不采用，原卡不动。
    同一张卡已有没处理完的拆分建议时，先清掉旧的再放新的。
    拆待确认：它本来就还没生效，直接换成拆出来的几条。
    """
    now = int(time.time())
    table = "memory_card_drafts" if kind == "draft" else "memory_cards"
    with conn() as cx:
        item = cx.execute(
            f"SELECT * FROM {table} WHERE id=? AND chat_id=?", (item_id, chat_id)
        ).fetchone()
    if not item:
        raise ValueError("没有找到这条记忆")
    item = dict(item)
    if kind == "draft" and item["action"] not in ("create", "split", "replace"):
        raise ValueError("重新分类的建议不能拆")
    start, end = memory_source_span(chat_id, item)
    # 删旧、放新放在同一个事务里：中途出错不会把原来那条弄丢。
    with conn() as cx:
        if kind == "draft":
            action, target = item["action"], item["target_card_id"]
            cx.execute("DELETE FROM memory_card_drafts WHERE id=?", (item_id,))
        else:
            action, target = "split", item_id
            cx.execute(
                "DELETE FROM memory_card_drafts WHERE chat_id=? AND action='split' AND target_card_id=?",
                (chat_id, item_id),
            )
        inserted = 0
        for proposal in proposals[:8]:
            content = str(proposal.get("content") or "").strip()[:2400]
            if not content:
                continue
            rowids_json, source_start, source_end = _source_fields(
                proposal.get("source_rowids"), start, end
            )
            _insert_draft(cx, {
                "id": new_id(), "chat_id": chat_id, "action": action, "target_card_id": target,
                "content": content, "memory_type": str(proposal.get("memory_type") or item["memory_type"])[:40],
                "topics_json": json.dumps(proposal.get("topics") or [], ensure_ascii=False),
                "importance": str(proposal.get("importance") or item["importance"])[:20],
                "retention": str(proposal.get("retention") or item["retention"])[:20],
                "valid_until": proposal.get("valid_until") or None, "surface_scope": "chat_only",
                "source_segment_id": item["source_segment_id"],
                "source_start_rowid": source_start, "source_end_rowid": source_end,
                "source_rowids_json": rowids_json, "made": now,
                "thread": str(proposal.get("thread") or item.get("thread") or "")[:40],
                # 拆出来的几条都算副卡：主卡只有一张，拆了就让她自己再挑。
                "thread_role": "detail" if (proposal.get("thread") or item.get("thread")) else "",
            })
            inserted += 1
    return inserted


def memory_card_draft_set_content(chat_id: str, draft_id: str, content: str) -> dict:
    """改一条待确认的正文，不采用它。"""
    content = str(content or "").strip()[:1200]
    if not content:
        raise ValueError("记忆内容不能为空")
    with conn() as cx:
        cur = cx.execute(
            "UPDATE memory_card_drafts SET content=? WHERE id=? AND chat_id=?",
            (content, draft_id, chat_id),
        )
    if not cur.rowcount:
        raise ValueError("没有找到这条待确认记忆")
    return next(d for d in memory_card_draft_list(chat_id) if d["id"] == draft_id)


def memory_card_stage_retags(chat_id: str, proposals: list[dict]) -> int:
    """为已有卡片登记「只改主题」的待确认建议。

    proposals 里每项是 {card_id, topics}。同一张卡已经有待确认建议时跳过，
    免得同一张卡排出两条互相打架的建议。
    """
    now = int(time.time())
    inserted = 0
    with conn() as cx:
        pending = {
            str(row["target_card_id"] or "")
            for row in cx.execute(
                "SELECT target_card_id FROM memory_card_drafts WHERE chat_id=? AND action='update'",
                (chat_id,),
            ).fetchall()
        }
        for proposal in proposals:
            card_id = str(proposal.get("card_id") or "")
            if not card_id or card_id in pending:
                continue
            card = cx.execute(
                "SELECT * FROM memory_cards WHERE id=? AND chat_id=? AND status='active'",
                (card_id, chat_id),
            ).fetchone()
            if not card:
                continue
            topics = [str(t) for t in (proposal.get("topics") or []) if str(t).strip()]
            if not topics:
                continue
            cx.execute(
                """INSERT INTO memory_card_drafts
                   (id,chat_id,action,target_card_id,content,memory_type,topics_json,importance,
                    retention,valid_until,surface_scope,source_segment_id,source_start_rowid,
                    source_end_rowid,source_rowids_json,made,thread,thread_role)
                   VALUES (?,?,'update',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    new_id(), chat_id, card_id, card["content"], card["memory_type"],
                    json.dumps(topics, ensure_ascii=False), card["importance"],
                    card["retention"], card["valid_until"], card["surface_scope"],
                    card["source_segment_id"], card["source_start_rowid"],
                    card["source_end_rowid"], card["source_rowids_json"], now, card["thread"],
                    card["thread_role"],
                ),
            )
            pending.add(card_id)
            inserted += 1
    return inserted


def memory_card_stage_revise(chat_id: str, card_id: str, content: str, thread: str) -> dict:
    """「补全这张」：模型补好称呼和事件，作为一条待确认放着；采用了才改原卡。

    同一张卡上一次的补全建议还没处理，就换成这次的。
    """
    card = memory_card_get(chat_id, card_id)
    if not card or card.get("status") == "archived":
        raise ValueError("没有找到这张记忆卡片")
    content = str(content or "").strip()[:2400]
    if not content:
        raise ValueError("补全结果是空的")
    thread = str(thread or "")[:40]
    # 补全不改身份：主卡还是主卡；原来没有事件、这次补上了的，算副卡。
    role = card.get("thread_role") or ("detail" if thread else "")
    if not thread:
        role = ""
    with conn() as cx:
        cx.execute(
            "DELETE FROM memory_card_drafts WHERE chat_id=? AND action='revise' AND target_card_id=?",
            (chat_id, card_id),
        )
        row = {
            "id": new_id(), "chat_id": chat_id, "action": "revise", "target_card_id": card_id,
            "content": content, "memory_type": card["memory_type"],
            "topics_json": json.dumps(card.get("topics") or [], ensure_ascii=False),
            "importance": card["importance"], "retention": card["retention"],
            "valid_until": card.get("valid_until"), "surface_scope": card.get("surface_scope") or "chat_only",
            "source_segment_id": card.get("source_segment_id"),
            "source_start_rowid": int(card.get("source_start_rowid") or 0),
            "source_end_rowid": int(card.get("source_end_rowid") or 0),
            "source_rowids_json": json.dumps(card.get("source_rowids") or []),
            "made": int(time.time()), "thread": thread, "thread_role": role,
        }
        _insert_draft(cx, row)
    return next(d for d in memory_card_draft_list(chat_id) if d["id"] == row["id"])


def memory_card_draft_accept(chat_id: str, draft_id: str, chosen: dict) -> dict:
    """采用一条经过用户确认或编辑的建议。create 新建一张卡，update 改写已有的那张。"""
    now = int(time.time())
    with conn() as cx:
        draft = cx.execute(
            "SELECT * FROM memory_card_drafts WHERE id=? AND chat_id=?", (draft_id, chat_id)
        ).fetchone()
        if not draft:
            raise ValueError("没有找到这条待确认记忆")
        if draft["action"] not in ("create", "update", "split", "replace", "revise", "append"):
            raise ValueError("暂不支持这种记忆变更")
        if draft["action"] == "append":
            # 给主卡的时间线加一个节点：主卡还在原处，正文跟着时间线重拼。
            pool = _memory_card_pool(chat_id)
            target = cx.execute(
                f"SELECT c.*, (SELECT m.made FROM messages m WHERE m.rowid=c.source_start_rowid) AS source_made "
                f"FROM memory_cards c WHERE c.id=? AND c.chat_id IN ({','.join('?' for _ in pool)})",
                [draft["target_card_id"], *pool],
            ).fetchone()
            if not target or target["status"] == "archived":
                raise ValueError("这件事的主卡已经不在了")
            nodes = card_timeline(dict(target))
            nodes = _clean_nodes([*nodes, {"date": draft["node_date"] or _day(now),
                                           "text": str(chosen["content"]).strip()}])
            content = render_timeline(nodes)[:12000]
            _remember_main_content(cx, target, content, "整理时加了一步")
            cx.execute(
                "UPDATE memory_cards SET content=?,timeline_json=?,updated=? WHERE id=?",
                (content, json.dumps(nodes, ensure_ascii=False), now, target["id"]),
            )
            cx.execute("DELETE FROM memory_card_drafts WHERE id=?", (draft_id,))
            cx.commit()
            return memory_card_get(target["chat_id"], target["id"])
        if draft["action"] in ("update", "revise"):
            # target_card_id 上挂着 ON DELETE CASCADE：卡片没了，这条建议也早没了，
            # 所以走到这里 target 必然还在。status 不碰——重新分类不该顺手取消归档。
            target_id = str(draft["target_card_id"] or "")
            # revise：同一张卡原地改写（补全称呼，或在主卡上接着写事件走向），id 不变。
            # 主卡可能是互通卡池里别的窗口记下的，所以按卡池找，不只看这个窗口。
            pool = _memory_card_pool(chat_id)
            target = cx.execute(
                f"SELECT * FROM memory_cards WHERE id=? AND chat_id IN ({','.join('?' for _ in pool)})",
                [target_id, *pool],
            ).fetchone()
            if not target:
                raise ValueError("要改的那张卡已经不在了")
            content = str(chosen["content"]).strip()[:2400]
            thread = str(chosen.get("thread") or "")[:40]
            role = str(chosen.get("thread_role") or "")[:10] if thread else ""
            _settle_main(cx, pool, target_id, thread, role, bool(chosen.get("demote_other")))
            _remember_main_content(cx, target, content, "整理时更新" if draft["action"] == "revise" else "")
            cx.execute(
                """UPDATE memory_cards SET content=?,memory_type=?,topics_json=?,importance=?,
                   retention=?,valid_until=?,thread=?,thread_role=?,updated=? WHERE id=?""",
                (
                    content, str(chosen["memory_type"])[:40],
                    json.dumps(chosen.get("topics") or [], ensure_ascii=False),
                    str(chosen["importance"])[:20], str(chosen["retention"])[:20],
                    chosen.get("valid_until") or None, thread, role, now, target_id,
                ),
            )
            cx.execute("DELETE FROM memory_card_drafts WHERE id=?", (draft_id,))
            # 先提交再读回：不然另开的连接读到的还是改之前的那张，界面上看着像没改成。
            cx.commit()
            return memory_card_get(target["chat_id"], target_id)
        row = {
            "id": new_id(), "chat_id": chat_id,
            "content": str(chosen["content"]).strip()[:2400],
            "memory_type": str(chosen["memory_type"])[:40],
            "topics_json": json.dumps(chosen.get("topics") or [], ensure_ascii=False),
            "importance": str(chosen["importance"])[:20],
            "retention": str(chosen["retention"])[:20],
            "valid_until": chosen.get("valid_until") or None,
            "surface_scope": "chat_only", "status": "active",
            "source_segment_id": draft["source_segment_id"],
            "source_start_rowid": int(draft["source_start_rowid"]),
            "source_end_rowid": int(draft["source_end_rowid"]),
            "source_rowids_json": draft["source_rowids_json"] or "[]",
            "made": now, "updated": now, "thread": str(chosen.get("thread") or "")[:40],
            "thread_role": str(chosen.get("thread_role") or "")[:10] if chosen.get("thread") else "",
        }
        # 采用的时候这件事已经有主卡了（同一趟出了两张、或者她刚手动设了一张），这张就当副卡。
        if row["thread_role"] == "main" and _thread_main(cx, _memory_card_pool(chat_id), row["thread"]):
            row["thread_role"] = "detail"
        # 新事件的主卡：时间线从这一步开始。
        row["timeline_json"] = ""
        if row["thread_role"] == "main":
            first = [{"date": draft["node_date"] or "", "text": row["content"]}]
            row["timeline_json"] = json.dumps(_clean_nodes(first), ensure_ascii=False)
            row["content"] = render_timeline(_clean_nodes(first)) or row["content"]
        cx.execute(
            """INSERT INTO memory_cards
               (id,chat_id,content,memory_type,topics_json,importance,retention,valid_until,
                surface_scope,status,source_segment_id,source_start_rowid,source_end_rowid,
                source_rowids_json,made,updated,thread,thread_role,timeline_json)
               VALUES (:id,:chat_id,:content,:memory_type,:topics_json,:importance,:retention,
                       :valid_until,:surface_scope,:status,:source_segment_id,:source_start_rowid,
                       :source_end_rowid,:source_rowids_json,:made,:updated,:thread,:thread_role,
                       :timeline_json)""",
            row,
        )
        cx.execute("DELETE FROM memory_card_drafts WHERE id=?", (draft_id,))
        if draft["action"] in ("split", "replace"):
            # 拆出来的第一条一采用，原卡就退场——不然新旧两份同时被挑中带入。
            # 替换也一样：新的情况生效，过时的那张不再被取回。
            # 归档而不是删除：拆错了、换错了还能从归档里恢复。
            cx.execute(
                "UPDATE memory_cards SET status='archived',updated=? "
                "WHERE id=? AND chat_id=? AND status<>'archived'",
                (now, draft["target_card_id"], chat_id),
            )
    memory_pool_touch()
    return memory_card_get(chat_id, row["id"])


def memory_card_drafts_discard_all(chat_id: str) -> int:
    """一次清空待确认。分段已经记为整理过，清掉之后不会再长回来。"""
    with conn() as cx:
        cur = cx.execute("DELETE FROM memory_card_drafts WHERE chat_id=?", (chat_id,))
    return cur.rowcount


def memory_card_draft_discard(chat_id: str, draft_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute(
            "DELETE FROM memory_card_drafts WHERE id=? AND chat_id=?", (draft_id, chat_id)
        )
    return cur.rowcount > 0


def memory_card_update(chat_id: str, card_id: str, chosen: dict) -> dict:
    now = int(time.time())
    thread = str(chosen.get("thread") or "")[:40]
    role = str(chosen.get("thread_role") or "")[:10] if thread else ""
    content = str(chosen["content"]).strip()[:2400]
    timeline_json = None
    with conn() as cx:
        current = cx.execute(
            "SELECT c.*, (SELECT m.made FROM messages m WHERE m.rowid=c.source_start_rowid) AS source_made "
            "FROM memory_cards c WHERE c.id=? AND c.chat_id=?", (card_id, chat_id)).fetchone()
        if current:
            _settle_main(cx, _memory_card_pool(chat_id), card_id, thread, role, bool(chosen.get("demote_other")))
            if role == "main":
                # 主卡的正文由时间线拼出来：她改了节点就按节点拼；只改了别的（类型、主题），时间线不动。
                if isinstance(chosen.get("timeline"), list):
                    nodes = _clean_nodes(chosen["timeline"])
                else:
                    nodes = card_timeline({**dict(current), "thread_role": "main"})
                if nodes:
                    timeline_json = json.dumps(nodes, ensure_ascii=False)
                    content = render_timeline(nodes)[:12000]
            _remember_main_content(cx, current, content, "手动编辑")
        cur = cx.execute(
            """UPDATE memory_cards SET content=?,memory_type=?,topics_json=?,importance=?,
               retention=?,valid_until=?,status=?,thread=?,thread_role=?,
               timeline_json=COALESCE(?,timeline_json),updated=? WHERE id=? AND chat_id=?""",
            (
                content, str(chosen["memory_type"])[:40],
                json.dumps(chosen.get("topics") or [], ensure_ascii=False),
                str(chosen["importance"])[:20], str(chosen["retention"])[:20],
                chosen.get("valid_until") or None, str(chosen.get("status") or "active")[:20],
                thread, role, timeline_json, now, card_id, chat_id,
            ),
        )
    if not cur.rowcount:
        raise ValueError("没有找到这张记忆卡片")
    memory_pool_touch()
    return memory_card_get(chat_id, card_id)


def memory_card_set_embedding(card_id: str, embedding: list[float]) -> None:
    raw = json.dumps(embedding, separators=(",", ":"))
    with conn() as cx:
        cx.execute("UPDATE memory_cards SET embedding_json=? WHERE id=?", (raw, card_id))


# ---------------------------------------------------------------- 书签

# 一个书签最多收多少句。他的一轮回复常常拆成十几条，30 太少；超了就说出来，不悄悄截掉。
BOOKMARK_LINES_MAX = 120
BOOKMARK_WHY_MAX = 600
BOOKMARK_LABEL_MAX = 80


def _bookmark_lines(row) -> list[dict]:
    try:
        lines = json.loads(row["lines_json"] or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    return [line for line in lines if isinstance(line, dict)]


def bookmark_text(label: str, why: str, lines: list[dict], assistant: str = "Cloudy") -> str:
    """书签拿去找、拿去递的那段文字：在讲什么、为什么记、原话（每句带日期和是谁说的）。"""
    parts = []
    if label:
        parts.append(label)
    if why:
        parts.append("Morry 为什么记：" + why)
    for line in lines:
        who = "Morry" if line.get("role") == "user" else assistant
        when = ""
        if line.get("made"):
            when = datetime.fromtimestamp(int(line["made"]), CN_TZ).strftime("%Y-%m-%d %H:%M") + " "
        parts.append(f"{when}{who}：{line.get('content') or ''}")
    return "\n".join(parts)


def _bookmark_dict(row, assistant: str = "Cloudy") -> dict:
    d = dict(row)
    lines = _bookmark_lines(row)
    d.pop("lines_json", None)
    raw = d.pop("embedding_json", "") or ""
    try:
        embedding = json.loads(raw) if raw else None
    except (TypeError, json.JSONDecodeError):
        embedding = None
    first = min((int(line.get("made") or 0) for line in lines if line.get("made")), default=0)
    return {
        **d, "kind": "bookmark", "lines": lines, "embedding": embedding,
        # 召回、注入那一套按卡片的样子认：没有类别、事件，日期是第一句原话的日子。
        "content": bookmark_text(d.get("label") or "", d.get("why") or "", lines, assistant),
        "memory_type": "bookmark", "topics": [], "importance": "normal", "retention": "long_term",
        "valid_until": None, "status": "active", "undated": 0, "thread": "", "thread_role": "",
        "happened": first,
    }


def bookmark_create(chat_id: str, message_ids: list[str], why: str = "", label: str = "") -> dict:
    """把这间聊天里的几条消息圈成一个书签。消息按说的先后排，空的、不是对话的跳过。"""
    ids = list(dict.fromkeys(str(i) for i in message_ids if i))
    if len(ids) > BOOKMARK_LINES_MAX:
        raise ValueError(f"一个书签最多 {BOOKMARK_LINES_MAX} 句，这次选了 {len(ids)} 句；分成两个书签收吧")
    if not ids:
        raise ValueError("至少要选一句")
    with conn() as cx:
        rows = cx.execute(
            f"SELECT rowid,id,role,content,made FROM messages WHERE chat_id=? AND id IN ({','.join('?' for _ in ids)}) "
            "ORDER BY rowid ASC",
            [chat_id, *ids],
        ).fetchall()
    lines = [{"message_id": r["id"], "rowid": int(r["rowid"]), "role": r["role"],
              "content": str(r["content"]), "made": int(r["made"] or 0)}
             for r in rows if r["role"] in {"user", "assistant"} and str(r["content"] or "").strip()]
    if not lines:
        raise ValueError("选的消息里没有能收的原话")
    now = int(time.time())
    label = str(label or "").strip()[:BOOKMARK_LABEL_MAX]
    row = {"id": new_id(), "chat_id": chat_id, "lines_json": json.dumps(lines, ensure_ascii=False),
           "label": label, "label_state": "ready" if label else "pending",
           "why": str(why or "").strip()[:BOOKMARK_WHY_MAX],
           "made": now, "updated": now}
    with conn() as cx:
        cx.execute(
            """INSERT INTO memory_bookmarks (id,chat_id,lines_json,label,label_state,why,made,updated)
               VALUES (:id,:chat_id,:lines_json,:label,:label_state,:why,:made,:updated)""",
            row,
        )
    memory_pool_touch()
    return bookmark_get(chat_id, row["id"])


def bookmark_get(chat_id: str, bookmark_id: str) -> dict | None:
    ids = _memory_card_pool(chat_id)
    with conn() as cx:
        row = cx.execute(
            f"SELECT * FROM memory_bookmarks WHERE id=? AND chat_id IN ({','.join('?' for _ in ids)})",
            [bookmark_id, *ids],
        ).fetchone()
    return _bookmark_dict(row, assistant_name(chat_assistant(chat_id))) if row else None


def bookmark_list(chat_id: str, query: str = "") -> list[dict]:
    """卡池里的书签，最近动过的在前；query 在概括、为什么记、原话里找。"""
    ids = _memory_card_pool(chat_id)
    with conn() as cx:
        rows = cx.execute(
            f"SELECT * FROM memory_bookmarks WHERE chat_id IN ({','.join('?' for _ in ids)}) "
            "ORDER BY updated DESC, rowid DESC",
            ids,
        ).fetchall()
    name = assistant_name(chat_assistant(chat_id))
    items = [_bookmark_dict(row, name) for row in rows]
    needle = str(query or "").strip().casefold()
    if needle:
        items = [item for item in items if needle in item["content"].casefold()]
    return items


def bookmark_update(chat_id: str, bookmark_id: str, label: str | None = None, why: str | None = None,
                    remove_message_id: str = "") -> dict:
    """改概括（改了就算她写的，模型不再覆盖）、改为什么记、去掉其中一句。"""
    item = bookmark_get(chat_id, bookmark_id)
    if not item:
        raise LookupError("没有找到这个书签")
    lines = item["lines"]
    if remove_message_id:
        lines = [line for line in lines if line.get("message_id") != remove_message_id]
        if not lines:
            raise ValueError("最后一句不能去掉；不要这个书签就删掉它")
    fields = {"lines_json": json.dumps(lines, ensure_ascii=False), "updated": int(time.time()),
              "embedding_json": ""}
    if label is not None:
        fields["label"] = str(label).strip()[:BOOKMARK_LABEL_MAX]
        fields["label_state"] = "manual"
    if why is not None:
        fields["why"] = str(why).strip()[:BOOKMARK_WHY_MAX]
    with conn() as cx:
        cx.execute(
            f"UPDATE memory_bookmarks SET {', '.join(f'{key}=?' for key in fields)} WHERE id=?",
            [*fields.values(), bookmark_id],
        )
    memory_pool_touch()
    return bookmark_get(chat_id, bookmark_id)


def bookmark_set_label(bookmark_id: str, label: str, state: str = "ready") -> None:
    """模型写好的概括。她自己改过的（manual）不覆盖。"""
    with conn() as cx:
        cx.execute(
            "UPDATE memory_bookmarks SET label=?, label_state=?, embedding_json='' "
            "WHERE id=? AND label_state<>'manual'",
            (str(label or "").strip()[:BOOKMARK_LABEL_MAX], state, bookmark_id),
        )
    memory_pool_touch()


def bookmark_set_embedding(bookmark_id: str, embedding: list[float]) -> None:
    with conn() as cx:
        cx.execute("UPDATE memory_bookmarks SET embedding_json=? WHERE id=?",
                   (json.dumps(embedding, separators=(",", ":")), bookmark_id))


def bookmark_delete(chat_id: str, bookmark_id: str) -> bool:
    if not bookmark_get(chat_id, bookmark_id):
        return False
    with conn() as cx:
        cx.execute("DELETE FROM memory_bookmarks WHERE id=?", (bookmark_id,))
        cx.execute("DELETE FROM memory_card_uses WHERE card_id=?", (bookmark_id,))
    memory_pool_touch()
    return True


# ---------------------------------------------------------------- 推荐的书签
# 整理模型读原文，圈出值得记的几句，放进待确认（action='bookmark'）：content 是
# 「这段在讲什么」，source_rowids 是圈中的那几条。她收下了才变成真的书签。

BOOKMARK_DRAFT_PAD = 2
_CHAT_LINE_SQL = ("SELECT rowid,id,role,content,made FROM messages WHERE chat_id=? "
                  "AND role IN ('user','assistant') AND TRIM(content)<>'' ")


def bookmark_draft_lines(chat_id: str, rowids: list[int], pad: int = BOOKMARK_DRAFT_PAD) -> list[dict]:
    """圈中的那几句连同中间夹着的、前后各 pad 句，按说的先后排；picked 标出圈中的。"""
    picked = sorted({int(r) for r in rowids or []})
    if not picked:
        return []
    with conn() as cx:
        before = cx.execute(_CHAT_LINE_SQL + "AND rowid<? ORDER BY rowid DESC LIMIT ?",
                            (chat_id, picked[0], pad)).fetchall()
        middle = cx.execute(_CHAT_LINE_SQL + "AND rowid BETWEEN ? AND ? ORDER BY rowid ASC",
                            (chat_id, picked[0], picked[-1])).fetchall()
        after = cx.execute(_CHAT_LINE_SQL + "AND rowid>? ORDER BY rowid ASC LIMIT ?",
                           (chat_id, picked[-1], pad)).fetchall()
    chosen = set(picked)
    return [{"rowid": int(r["rowid"]), "message_id": r["id"], "role": r["role"],
             "content": str(r["content"]), "made": int(r["made"] or 0), "picked": int(r["rowid"]) in chosen}
            for r in [*reversed(before), *middle, *after]]


def _chat_rowids(chat_id: str, rowids) -> list[int]:
    """只留这间聊天里还在、能收进书签的那几条。"""
    wanted = sorted({int(r) for r in rowids or [] if str(r).strip().lstrip("-").isdigit()})
    if not wanted:
        return []
    with conn() as cx:
        rows = cx.execute(
            _CHAT_LINE_SQL + f"AND rowid IN ({','.join('?' for _ in wanted)})", [chat_id, *wanted]
        ).fetchall()
    return sorted(int(r["rowid"]) for r in rows)


def bookmarked_rowids(chat_id: str) -> set[int]:
    """已经收进书签、或者正推荐着的那些句子。"""
    out: set[int] = set()
    for item in bookmark_list(chat_id):
        out.update(int(line["rowid"]) for line in item["lines"] if line.get("rowid"))
    for draft in memory_card_draft_list(chat_id):
        if draft.get("action") == "bookmark":
            out.update(draft["source_rowids"])
    return out


def bookmark_stage(chat_id: str, segment_id: str | None, proposals: list[dict]) -> int:
    """存推荐的书签。圈的句子大半已经收过或推荐过了，就不再推荐。"""
    taken = bookmarked_rowids(chat_id)
    now = int(time.time())
    inserted = 0
    with conn() as cx:
        for proposal in proposals[:20]:
            rowids = _chat_rowids(chat_id, proposal.get("rowids"))[:BOOKMARK_LINES_MAX]
            label = str(proposal.get("label") or "").strip()[:BOOKMARK_LABEL_MAX]
            if not rowids or not label:
                continue
            fresh = [r for r in rowids if r not in taken]
            if len(fresh) * 2 < len(rowids):
                continue
            taken.update(rowids)
            _insert_draft(cx, {
                "id": new_id(), "chat_id": chat_id, "action": "bookmark", "target_card_id": None,
                "content": label, "memory_type": "bookmark", "topics_json": "[]",
                "importance": "normal", "retention": "long_term", "valid_until": None,
                "surface_scope": "chat_only", "source_segment_id": segment_id,
                "source_start_rowid": rowids[0], "source_end_rowid": rowids[-1],
                "source_rowids_json": json.dumps(rowids), "made": now,
                "origin": "model", "label_state": "ready",
            })
            inserted += 1
    return inserted


def bookmark_draft_create(chat_id: str, message_ids: list[str], why: str = "") -> dict:
    """她在聊天里自己圈的几句：先放进待确认，概括在后台写好，她看过再收下。"""
    ids = list(dict.fromkeys(str(i) for i in message_ids if i))
    if len(ids) > BOOKMARK_LINES_MAX:
        raise ValueError(f"一个书签最多 {BOOKMARK_LINES_MAX} 句，这次选了 {len(ids)} 句；分成两个书签收吧")
    if not ids:
        raise ValueError("至少要选一句")
    with conn() as cx:
        found = [int(r["rowid"]) for r in cx.execute(
            f"SELECT rowid FROM messages WHERE chat_id=? AND id IN ({','.join('?' for _ in ids)})",
            [chat_id, *ids]).fetchall()]
    rowids = _chat_rowids(chat_id, found)
    if not rowids:
        raise ValueError("选的消息里没有能收的原话")
    draft_id = new_id()
    with conn() as cx:
        _insert_draft(cx, {
            "id": draft_id, "chat_id": chat_id, "action": "bookmark", "target_card_id": None,
            "content": "", "memory_type": "bookmark", "topics_json": "[]",
            "importance": "normal", "retention": "long_term", "valid_until": None,
            "surface_scope": "chat_only", "source_segment_id": None,
            "source_start_rowid": rowids[0], "source_end_rowid": rowids[-1],
            "source_rowids_json": json.dumps(rowids), "made": int(time.time()),
            "why": str(why or "").strip()[:BOOKMARK_WHY_MAX], "origin": "manual", "label_state": "pending",
        })
    return next(d for d in memory_card_draft_list(chat_id, with_lines=True) if d["id"] == draft_id)


def bookmark_draft_write_label(chat_id: str, draft_id: str, label: str) -> None:
    """后台写好的概括。她已经自己写了（manual）就不覆盖。"""
    label = str(label or "").strip()[:BOOKMARK_LABEL_MAX]
    with conn() as cx:
        cx.execute(
            "UPDATE memory_card_drafts SET content=?, label_state=? "
            "WHERE id=? AND chat_id=? AND action='bookmark' AND label_state<>'manual'",
            (label, "ready" if label else "error", draft_id, chat_id),
        )


def bookmark_draft_set(chat_id: str, draft_id: str, rowids=None, label: str | None = None) -> dict:
    """调整一条推荐：改圈中的句子、改概括。不收下。"""
    draft = next((d for d in memory_card_draft_list(chat_id)
                  if d["id"] == draft_id and d.get("action") == "bookmark"), None)
    if not draft:
        raise LookupError("没有找到这条推荐的书签")
    fields: dict = {}
    if rowids is not None:
        clean = _chat_rowids(chat_id, rowids)[:BOOKMARK_LINES_MAX]
        if not clean:
            raise ValueError("至少要圈一句")
        fields.update(source_rowids_json=json.dumps(clean), source_start_rowid=clean[0],
                      source_end_rowid=clean[-1])
    if label is not None:
        label = str(label).strip()[:BOOKMARK_LABEL_MAX]
        if not label:
            raise ValueError("概括不能为空")
        fields["content"] = label
        fields["label_state"] = "manual"
    if fields:
        with conn() as cx:
            cx.execute(
                f"UPDATE memory_card_drafts SET {', '.join(f'{key}=?' for key in fields)} WHERE id=? AND chat_id=?",
                [*fields.values(), draft_id, chat_id],
            )
    return next(d for d in memory_card_draft_list(chat_id) if d["id"] == draft_id)


def bookmark_draft_accept(chat_id: str, draft_id: str, rowids=None, label: str | None = None) -> dict:
    """收下一条推荐：照圈中的句子建一个书签，推荐从待确认里拿掉。"""
    draft = bookmark_draft_set(chat_id, draft_id, rowids, label)
    clean = _chat_rowids(chat_id, draft["source_rowids"])
    if not clean:
        raise ValueError("圈中的句子都不在了")
    with conn() as cx:
        ids = [r["id"] for r in cx.execute(
            f"SELECT id FROM messages WHERE chat_id=? AND rowid IN ({','.join('?' for _ in clean)})",
            [chat_id, *clean]).fetchall()]
    item = bookmark_create(chat_id, ids, why=draft.get("why") or "", label=draft["content"])
    with conn() as cx:
        cx.execute("DELETE FROM memory_card_drafts WHERE id=? AND chat_id=?", (draft_id, chat_id))
    return item


def memory_card_embeddings(chat_id: str) -> list[dict]:
    """给检索和注入用的卡片。

    happened = 这件事发生的时间，取自来源消息，而不是建卡时间：补建旧分段的卡
    made 是今天、事情却是几周前的，拿 made 当日期会把模型带偏。来源消息找不到
    时（手工加的卡）退回 made。
    """
    # 互通开着的聊天共用一个卡池；关掉的只看自己的，也不把自己的借出去。
    ids = memory_shared_chat_ids(chat_assistant(chat_id)) if memory_shared_enabled(chat_id) else [chat_id]
    if chat_id not in ids:
        ids = [*ids, chat_id]
    marks = ",".join("?" for _ in ids)
    with conn() as cx:
        rows = cx.execute(
            "SELECT c.id,c.chat_id,c.content,c.embedding_json,c.memory_type,c.topics_json,"
            "c.importance,c.retention,c.valid_until,c.status,c.made,c.updated,c.undated,c.thread,c.thread_role,"
            "(SELECT m.made FROM messages m WHERE m.rowid=c.source_start_rowid) AS source_made "
            f"FROM memory_cards c WHERE c.chat_id IN ({marks}) AND c.status<>'archived'",
            ids,
        ).fetchall()
    result = []
    for row in rows:
        d = dict(row)
        raw = d.pop("embedding_json", "") or ""
        try:
            d["embedding"] = json.loads(raw) if raw else None
        except (TypeError, json.JSONDecodeError):
            d["embedding"] = None
        try:
            topics = json.loads(d.pop("topics_json", "[]") or "[]")
        except (TypeError, json.JSONDecodeError):
            topics = []
        d["topics"] = [str(t) for t in topics if str(t).strip()]
        d["happened"] = 0 if d.get("undated") else int(d.pop("source_made", None) or d.get("made") or 0)
        d.pop("source_made", None)
        result.append(d)
    # 书签和卡片放在一起找：召回、演练、整理时看的「相关卡」都认得它。
    result.extend(bookmark_list(chat_id))
    return result


def memory_cards_without_embedding(chat_id: str) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,content FROM memory_cards WHERE chat_id=? "
            "AND status<>'archived' AND (embedding_json IS NULL OR embedding_json='')",
            (chat_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def memory_card_unprocessed_segments(chat_id: str) -> list[dict]:
    """每个原文范围只返回一次；同范围任一分段处理过就不再重复产卡。"""
    with conn() as cx:
        rows = cx.execute(
            """SELECT segment.* FROM chat_memory_segments AS segment
               WHERE segment.chat_id=?
               ORDER BY segment.start_rowid ASC,segment.end_rowid ASC,segment.rowid ASC""",
            (chat_id,),
        ).fetchall()
        processed_rows = cx.execute(
            """SELECT source.start_rowid,source.end_rowid
               FROM memory_card_segment_runs AS run
               JOIN chat_memory_segments AS source ON source.id=run.segment_id
               WHERE source.chat_id=?""",
            (chat_id,),
        ).fetchall()
    processed_ranges = {
        (int(row["start_rowid"]), int(row["end_rowid"])) for row in processed_rows
    }
    seen_ranges: set[tuple[int, int]] = set()
    pending = []
    for row in rows:
        key = (int(row["start_rowid"]), int(row["end_rowid"]))
        if key in processed_ranges or key in seen_ranges:
            continue
        seen_ranges.add(key)
        pending.append(dict(row))
    return pending


def memory_card_segment_mark(
    chat_id: str, segment_id: str, candidate_count: int = 0
) -> None:
    with conn() as cx:
        segment = cx.execute(
            "SELECT 1 FROM chat_memory_segments WHERE id=? AND chat_id=?",
            (segment_id, chat_id),
        ).fetchone()
        if not segment:
            raise ValueError("没有找到这段长期上下文")
        cx.execute(
            """INSERT INTO memory_card_segment_runs
               (segment_id,chat_id,candidate_count,processed_at) VALUES (?,?,?,?)
               ON CONFLICT(segment_id) DO UPDATE SET
               candidate_count=excluded.candidate_count,
               processed_at=excluded.processed_at""",
            (segment_id, chat_id, max(0, int(candidate_count)), int(time.time())),
        )


def memory_card_archive(chat_id: str, card_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute(
            "UPDATE memory_cards SET status='archived',updated=? WHERE id=? AND chat_id=?",
            (int(time.time()), card_id, chat_id),
        )
    if cur.rowcount:
        memory_pool_touch()
    return cur.rowcount > 0


def memory_card_delete_permanently(chat_id: str, card_id: str) -> bool:
    """Permanently delete an already archived card and its usage audit snapshots."""
    with conn() as cx:
        cur = cx.execute(
            "DELETE FROM memory_cards WHERE id=? AND chat_id=? AND status='archived'",
            (card_id, chat_id),
        )
        if cur.rowcount:
            cx.execute("DELETE FROM memory_card_uses WHERE card_id=?", (card_id,))
    if cur.rowcount:
        memory_pool_touch()
    return cur.rowcount > 0


def sigillo_enabled(chat_id: str) -> bool:
    """sigillo 回执单默认关着——只有明确打开的聊天才有这三把工具。"""
    return setting_get(f"sigillo_enabled:{chat_id}", "0") == "1"


def sigillo_set(chat_id: str, enabled: bool) -> None:
    setting_set(f"sigillo_enabled:{chat_id}", "1" if enabled else "0")


def shop_enabled(chat_id: str) -> bool:
    """小荷包默认关着——只有明确打开的聊天才有购物工具。"""
    return setting_get(f"shop_enabled:{chat_id}", "0") == "1"


def shop_set(chat_id: str, enabled: bool) -> None:
    setting_set(f"shop_enabled:{chat_id}", "1" if enabled else "0")


REWRITE_RULE_MAX = 20
REWRITE_PHRASE_MAX = 40


def _rewrite_rule_dict(row) -> dict:
    item = dict(row)
    try:
        phrases = json.loads(item.pop("phrases_json", "[]") or "[]")
    except (TypeError, json.JSONDecodeError):
        phrases = []
    item["phrases"] = [str(p) for p in phrases if str(p).strip()]
    item["enabled"] = bool(item["enabled"])
    return item


def rewrite_rule_list(enabled_only: bool = False) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM rewrite_rules "
            + ("WHERE enabled=1 " if enabled_only else "")
            + "ORDER BY made ASC, rowid ASC"
        ).fetchall()
    return [_rewrite_rule_dict(row) for row in rows]


def rewrite_rule_upsert(rule_id: str, phrases: list[str], reason: str,
                        enabled: bool = True) -> dict:
    """存一条规则。空短语的规则留不住——它会拦下每一句话。"""
    cleaned = []
    for phrase in phrases or []:
        text = str(phrase).strip()[:120]
        if text and text not in cleaned:
            cleaned.append(text)
    cleaned = cleaned[:REWRITE_PHRASE_MAX]
    if not cleaned:
        raise ValueError("至少要有一个触发词")
    if not str(reason or "").strip():
        raise ValueError("要写清楚为什么打回，模型才知道往哪儿改")
    now = int(time.time())
    rule_id = rule_id or new_id()
    with conn() as cx:
        if not cx.execute("SELECT 1 FROM rewrite_rules WHERE id=?", (rule_id,)).fetchone():
            if cx.execute("SELECT COUNT(*) AS n FROM rewrite_rules").fetchone()["n"] >= REWRITE_RULE_MAX:
                raise ValueError(f"最多 {REWRITE_RULE_MAX} 条规则")
        cx.execute(
            "INSERT INTO rewrite_rules (id,phrases_json,reason,enabled,made,updated) "
            "VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "phrases_json=excluded.phrases_json,reason=excluded.reason,"
            "enabled=excluded.enabled,updated=excluded.updated",
            (rule_id, json.dumps(cleaned, ensure_ascii=False),
             str(reason).strip()[:600], 1 if enabled else 0, now, now),
        )
        row = cx.execute("SELECT * FROM rewrite_rules WHERE id=?", (rule_id,)).fetchone()
    return _rewrite_rule_dict(row)


def rewrite_rule_delete(rule_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM rewrite_rules WHERE id=?", (rule_id,))
    return cur.rowcount > 0


def memory_shared_enabled(chat_id: str) -> bool:
    """这个聊天跟同一个助手的别的聊天共不共享记忆。默认共享——每个助手只有一个。"""
    return setting_get(f"memory_shared:{chat_id}", "1") != "0"


def memory_shared_set(chat_id: str, enabled: bool) -> None:
    setting_set(f"memory_shared:{chat_id}", "1" if enabled else "0")
    # 互通决定池子里有谁。关掉之后别人的卡不再进来，但已经递出去的还在。
    memory_pool_touch()


def memory_shared_chat_ids(assistant: str) -> list[str]:
    """这个助手名下所有开着互通的聊天。没设过的算开着。

    互通只在同一个助手的窗口之间：两个助手的卡池、摘要互相看不到。
    """
    with conn() as cx:
        rows = cx.execute(
            "SELECT c.id FROM chats c "
            "LEFT JOIN settings s ON s.key = 'memory_shared:' || c.id "
            "WHERE COALESCE(s.value, '1') <> '0' AND c.assistant=?",
            (clean_assistant(assistant),),
        ).fetchall()
    return [row["id"] for row in rows]


def shared_memory_overview(assistant: str) -> dict:
    """互通的聊天共用的摘要：取这些聊天里最新的那一份。

    每个互通聊天都从同一个公共卡池长出自己那版摘要，内容大同小异。取最新的，
    新窗口一开就有，不用等它自己攒够消息再生成一遍。
    """
    ids = memory_shared_chat_ids(assistant)
    if not ids:
        return {}
    marks = ",".join("?" for _ in ids)
    with conn() as cx:
        row = cx.execute(
            f"SELECT chat_id,overview,generated_at FROM chat_memory_state "
            f"WHERE chat_id IN ({marks}) AND enabled=1 AND overview<>'' "
            f"ORDER BY generated_at DESC, rowid DESC LIMIT 1",
            ids,
        ).fetchone()
    return dict(row) if row else {}


def memory_card_injection_enabled(chat_id: str) -> bool:
    return setting_get(f"memory_cards_enabled:{chat_id}", "1") != "0"


def memory_card_injection_set(chat_id: str, enabled: bool) -> None:
    # 关掉只是从这轮起不再递卡；已经递过的还留在会话里，不为它从头重读一遍（缓存也保住）。
    setting_set(f"memory_cards_enabled:{chat_id}", "1" if enabled else "0")


def memory_card_usage_record(
    chat_id: str, response_message_id: str, query: str, cards: list[dict]
) -> None:
    """Replace the usage audit for one response with the exact selected snapshots."""
    now = int(time.time())
    with conn() as cx:
        cx.execute(
            "DELETE FROM memory_card_uses WHERE response_message_id=? AND chat_id=?",
            (response_message_id, chat_id),
        )
        for card in cards[:5]:
            metadata = {
                "memory_type": card.get("memory_type"),
                "topics": card.get("topics") or [],
                "importance": card.get("importance"),
                "retention": card.get("retention"),
                "valid_until": card.get("valid_until"),
                "source_start_rowid": card.get("source_start_rowid") or 0,
                "source_end_rowid": card.get("source_end_rowid") or 0,
            }
            cx.execute(
                """INSERT INTO memory_card_uses
                   (id,chat_id,card_id,response_message_id,content_snapshot,metadata_json,
                    query_excerpt,score,used_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    new_id(), chat_id, card["id"], response_message_id,
                    str(card.get("content") or "")[:1200],
                    json.dumps(metadata, ensure_ascii=False), str(query or "")[-500:],
                    float(card.get("selection_score") or 0), now,
                ),
            )


def memory_card_usage_add(
    chat_id: str, response_message_id: str, query: str, cards: list[dict]
) -> None:
    """往这条回复的带入记录里再添几张（他自己搜出来的），已经记过的不重复。"""
    if not response_message_id or not cards:
        return
    now = int(time.time())
    with conn() as cx:
        have = {r["card_id"] for r in cx.execute(
            "SELECT card_id FROM memory_card_uses WHERE response_message_id=? AND chat_id=?",
            (response_message_id, chat_id)).fetchall()}
        for card in cards:
            if card["id"] in have:
                continue
            have.add(card["id"])
            metadata = {
                "memory_type": card.get("memory_type"), "topics": card.get("topics") or [],
                "importance": card.get("importance"), "retention": card.get("retention"),
                "valid_until": card.get("valid_until"),
                "source_start_rowid": card.get("source_start_rowid") or 0,
                "source_end_rowid": card.get("source_end_rowid") or 0, "searched": True,
            }
            cx.execute(
                """INSERT INTO memory_card_uses
                   (id,chat_id,card_id,response_message_id,content_snapshot,metadata_json,
                    query_excerpt,score,used_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (new_id(), chat_id, card["id"], response_message_id,
                 str(card.get("content") or "")[:1200], json.dumps(metadata, ensure_ascii=False),
                 str(query or "")[-500:], float(card.get("selection_score") or 0), now),
            )


def memory_card_last_injection(chat_id: str, response_message_id: str = "") -> dict | None:
    """最近一次带了哪些卡；给了 response_message_id 就是那一条回复带的。"""
    with conn() as cx:
        if response_message_id:
            latest = cx.execute(
                """SELECT response_message_id,MAX(used_at) AS used_at
                   FROM memory_card_uses WHERE chat_id=? AND response_message_id=?
                   GROUP BY response_message_id""",
                (chat_id, response_message_id),
            ).fetchone()
        else:
            latest = cx.execute(
                """SELECT response_message_id,MAX(used_at) AS used_at
                   FROM memory_card_uses WHERE chat_id=? GROUP BY response_message_id
                   ORDER BY used_at DESC LIMIT 1""",
                (chat_id,),
            ).fetchone()
        if not latest:
            return None
        rows = cx.execute(
            """SELECT card_id,content_snapshot,metadata_json,score,used_at
               FROM memory_card_uses WHERE chat_id=? AND response_message_id=?
               ORDER BY score DESC,rowid ASC""",
            (chat_id, latest["response_message_id"]),
        ).fetchall()
    items = []
    for row in rows:
        try:
            metadata = json.loads(row["metadata_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            metadata = {}
        items.append({
            "id": row["card_id"], "content": row["content_snapshot"],
            **metadata, "selection_score": float(row["score"]),
        })
    return {
        "response_message_id": latest["response_message_id"],
        "used_at": int(latest["used_at"]), "items": items,
    }


SYSTEM_LOG_RETENTION_SECONDS = 7 * 24 * 60 * 60
SYSTEM_LOG_MAX_ITEMS = 1000


def _system_log_prune(cx: sqlite3.Connection) -> None:
    cutoff = int(time.time()) - SYSTEM_LOG_RETENTION_SECONDS
    cx.execute("DELETE FROM system_logs WHERE made<?", (cutoff,))
    cx.execute(
        """DELETE FROM system_logs WHERE id IN (
               SELECT id FROM system_logs
               ORDER BY made DESC,rowid DESC LIMIT -1 OFFSET ?
           )""",
        (SYSTEM_LOG_MAX_ITEMS,),
    )


def system_log_start(
    category: str,
    action: str,
    *,
    chat_id: str = "",
    message_id: str = "",
    provider: str = "",
    model_id: str = "",
) -> str:
    """开始一条诊断记录；正文、图片和认证信息不得传入。"""
    log_id = new_id()
    now = int(time.time())
    with conn() as cx:
        cx.execute(
            """INSERT INTO system_logs
               (id,category,action,status,chat_id,message_id,provider,model_id,made)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                log_id, str(category)[:40], str(action)[:120], "running",
                str(chat_id)[:80], str(message_id)[:80], str(provider)[:120],
                str(model_id)[:200], now,
            ),
        )
        _system_log_prune(cx)
    return log_id


def system_log_finish(
    log_id: str,
    status: str,
    duration_ms: int,
    *,
    status_code: int | None = None,
    detail: str = "",
) -> None:
    with conn() as cx:
        cx.execute(
            """UPDATE system_logs SET status=?,duration_ms=?,status_code=?,detail=?,
               finished_at=? WHERE id=?""",
            (
                str(status)[:30], max(0, int(duration_ms)),
                int(status_code) if status_code is not None else None,
                str(detail).replace("\r", " ").replace("\n", " ")[:500],
                int(time.time()), log_id,
            ),
        )


FAILURE_REPORT_KEEP = 30
FAILURE_REPORT_DAYS = 14


def failure_report_add(report: dict) -> str:
    report_id = new_id()
    now = int(time.time())
    with conn() as cx:
        cx.execute("INSERT INTO failure_reports (id,made,report_json) VALUES (?,?,?)",
                   (report_id, now, json.dumps(report, ensure_ascii=False)))
        cx.execute("DELETE FROM failure_reports WHERE made<?", (now - FAILURE_REPORT_DAYS * 86400,))
        cx.execute(
            "DELETE FROM failure_reports WHERE id IN (SELECT id FROM failure_reports "
            "ORDER BY made DESC, rowid DESC LIMIT -1 OFFSET ?)", (FAILURE_REPORT_KEEP,))
    return report_id


def failure_report_get(report_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute("SELECT * FROM failure_reports WHERE id=?", (report_id,)).fetchone()
    if not row:
        return None
    try:
        report = json.loads(row["report_json"])
    except (TypeError, json.JSONDecodeError):
        report = {}
    return {"id": row["id"], "made": row["made"], **(report if isinstance(report, dict) else {})}


def system_log_attach_report(log_id: str, report_id: str) -> None:
    with conn() as cx:
        cx.execute("UPDATE system_logs SET report_id=? WHERE id=?", (report_id, log_id))


def system_log_record(category: str, action: str, status: str, *, chat_id: str = "",
                      provider: str = "", model_id: str = "", detail: str = "",
                      report_id: str = "", duration_ms: int | None = None) -> str:
    """一条已经结束的记录（任务里面某一步失败了，外层任务照样算成功的那种）。"""
    log_id = new_id()
    now = int(time.time())
    with conn() as cx:
        _system_log_prune(cx)
        cx.execute(
            """INSERT INTO system_logs (id,category,action,status,chat_id,provider,model_id,
               duration_ms,detail,made,finished_at,report_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (log_id, str(category)[:40], str(action)[:120], str(status)[:30], str(chat_id)[:80],
             str(provider)[:120], str(model_id)[:200], duration_ms,
             str(detail).replace("\r", " ").replace("\n", " ")[:500], now, now, report_id),
        )
    return log_id


def system_log_list(
    *, category: str = "", status: str = "", limit: int = 300
) -> list[dict]:
    clauses = []
    values: list[object] = []
    if category:
        clauses.append("category=?")
        values.append(str(category))
    if status:
        clauses.append("status=?")
        values.append(str(status))
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    values.append(max(1, min(int(limit), 500)))
    with conn() as cx:
        _system_log_prune(cx)
        rows = cx.execute(
            """SELECT id,category,action,status,chat_id,message_id,provider,model_id,
                      duration_ms,status_code,detail,made,finished_at,report_id
               FROM system_logs"""
            + where + " ORDER BY made DESC,rowid DESC LIMIT ?",
            values,
        ).fetchall()
    return [dict(row) for row in rows]


def system_log_clear() -> int:
    with conn() as cx:
        cur = cx.execute("DELETE FROM system_logs")
    return cur.rowcount


def message_list_after(chat_id: str, after: int, limit: int) -> list:
    """after 之后的 limit 条，按先后排（从一段旧消息往下接）。"""
    with conn() as cx:
        rows = cx.execute(
            "SELECT rowid, * FROM messages WHERE chat_id=? AND rowid>? ORDER BY rowid ASC LIMIT ?",
            (chat_id, int(after), int(limit)),
        ).fetchall()
    return [dict(r) for r in rows]


def message_ui_list(chat_id: str, limit: int = 400, before: int | None = None,
                    after: int | None = None, around: int | None = None, pad: int = 30) -> dict:
    """before：这一条之前的最近 limit 条；after：这一条之后的 limit 条；
    around：这一条连同前后各 pad 条（搜索里点开很早的一句，只拿它附近）。"""
    if around:
        rows = message_list(chat_id, pad, around) + message_list_after(chat_id, around - 1, pad + 1)
    elif after is not None:
        rows = message_list_after(chat_id, after, limit)
    else:
        rows = message_list(chat_id, limit, before)
    # The toggle controls future generation only. Persisted thinking remains part of history.
    assistant_ids = [row["id"] for row in rows if row["role"] == "assistant"]
    images_by_message = message_attachments([row["id"] for row in rows])
    files_by_message = message_attachments([row["id"] for row in rows], kind="file")
    tools_by_message: dict[str, list[dict]] = {}
    if assistant_ids:
        placeholders = ",".join("?" for _ in assistant_ids)
        with conn() as cx:
            tool_rows = cx.execute(
                f"SELECT * FROM tool_calls WHERE assistant_message_id IN ({placeholders}) ORDER BY made ASC, rowid ASC",
                assistant_ids,
            ).fetchall()
        for tool in tool_rows:
            item = dict(tool)
            tools_by_message.setdefault(item["assistant_message_id"], []).append(item)
    picks_by_message = memory_picks_brief(chat_id, rows)
    msgs = []
    for r in rows:
        role = r["role"]
        usage = {}
        if role == "assistant":
            try:
                parsed_usage = json.loads(r["usage_json"] or "{}")
                if isinstance(parsed_usage, dict):
                    usage = parsed_usage
            except (TypeError, json.JSONDecodeError):
                usage = {}
        msgs.append({
            "seq": r["rowid"],
            "id": r["id"],
            "kind": "me" if role == "user" else ("gu" if role == "assistant" else "system"),
            "role": role,
            "text": r["content"],
            "content": r["content"],
            "thinking": r["thinking"] if role == "assistant" else "",
            "at": r["made"],
            "origin": r["origin"],
            "display_split": bool(r["display_split"]),
            "voice": bool(r.get("voice")) if role == "assistant" else False,
            "reaction": r.get("reaction") or "",
            "pinned": bool(r.get("pinned")),
            "memory_picks": picks_by_message.get(r["id"], []) if role == "user" else [],
            "quote": message_quote_view(r),
            "usage": usage,
            "tools": tools_by_message.get(r["id"], []) if role == "assistant" else [],
            "images": images_by_message.get(r["id"], []),
            "files": files_by_message.get(r["id"], []),
        })
    more = False
    if msgs:
        with conn() as cx:
            r = cx.execute(
                "SELECT 1 FROM messages WHERE chat_id=? AND rowid<? LIMIT 1",
                (chat_id, msgs[0]["seq"]),
            ).fetchone()
        more = bool(r)
    out = {"msgs": msgs, "more": more, "upto": msgs[-1]["seq"] if msgs else message_max_id(chat_id)}
    if around or after is not None:
        # 这一段后面还有没有（还没接到最新）。
        last = msgs[-1]["seq"] if msgs else (after or around or 0)
        with conn() as cx:
            out["newer"] = bool(cx.execute(
                "SELECT 1 FROM messages WHERE chat_id=? AND rowid>? LIMIT 1", (chat_id, last)).fetchone())
    return out


# ---------------------------------------------------------------- 设置

def setting_get(key: str, default: str = "") -> str:
    with conn() as cx:
        r = cx.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def setting_set(key: str, value: str) -> None:
    with conn() as cx:
        cx.execute(
            "INSERT INTO settings (key,value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )


# ---------------------------------------------------------------- 模型供应商

def provider_list() -> list:
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,name,base_url,provider_type,prompt_cache_ttl,"
            "enabled,made,updated,api_key_box FROM provider_profiles ORDER BY made ASC"
        ).fetchall()
    public_keys = (
        "id", "name", "base_url", "provider_type", "prompt_cache_ttl",
        "enabled", "made", "updated",
    )
    return [
        {**{key: row[key] for key in public_keys}, "has_key": bool(row["api_key_box"])}
        for row in rows
    ]


def provider_get(provider_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute("SELECT * FROM provider_profiles WHERE id=?", (provider_id,)).fetchone()
    return dict(row) if row else None


def provider_upsert(provider_id: str, name: str, base_url: str, api_key_box: str | None,
                    enabled: bool = True, provider_type: str = "generic",
                    prompt_cache_ttl: str = "off") -> dict:
    now = int(time.time())
    row = provider_get(provider_id) if provider_id else None
    provider_id = provider_id or new_id()
    box = row["api_key_box"] if row and api_key_box is None else (api_key_box or "")
    provider_type = (
        provider_type
        if provider_type in {"generic", "openrouter", "claude_compatible",
                             "claude_agent_sdk"}
        else "generic"
    )
    # Kept in the row for backwards compatibility; cache duration is chat-scoped.
    prompt_cache_ttl = "off"
    with conn() as cx:
        cx.execute(
            "INSERT INTO provider_profiles "
            "(id,name,base_url,api_key_box,provider_type,prompt_cache_ttl,enabled,made,updated) "
            "VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "name=excluded.name,base_url=excluded.base_url,api_key_box=excluded.api_key_box,"
            "provider_type=excluded.provider_type,prompt_cache_ttl=excluded.prompt_cache_ttl,"
            "enabled=excluded.enabled,updated=excluded.updated",
            (
                provider_id, name, base_url, box, provider_type, prompt_cache_ttl,
                1 if enabled else 0, now, now,
            ),
        )
    return provider_get(provider_id) or {}


def provider_delete(provider_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM provider_profiles WHERE id=?", (provider_id,))
    return cur.rowcount > 0


def provider_in_use(provider_id: str) -> bool:
    with conn() as cx:
        row = cx.execute(
            "SELECT 1 FROM chats WHERE provider_id=? LIMIT 1", (provider_id,)
        ).fetchone()
    return bool(row)


def provider_model_list(provider_id: str = "") -> list[dict]:
    with conn() as cx:
        if provider_id:
            rows = cx.execute(
                "SELECT * FROM provider_models WHERE provider_id=? ORDER BY favorite DESC, model_id COLLATE NOCASE",
                (provider_id,),
            ).fetchall()
        else:
            rows = cx.execute(
                "SELECT * FROM provider_models ORDER BY favorite DESC, updated DESC, model_id COLLATE NOCASE"
            ).fetchall()
    return [{**dict(row), "favorite": bool(row["favorite"]), "manual": bool(row["manual"])} for row in rows]


def provider_model_upsert(provider_id: str, model_id: str, favorite: bool | None = None,
                          manual: bool | None = None) -> dict:
    now = int(time.time())
    old = next((item for item in provider_model_list(provider_id) if item["model_id"] == model_id), None)
    fav = int(favorite if favorite is not None else (old or {}).get("favorite", False))
    is_manual = int(manual if manual is not None else (old or {}).get("manual", False))
    with conn() as cx:
        cx.execute(
            "INSERT INTO provider_models (provider_id,model_id,favorite,manual,made,updated) VALUES (?,?,?,?,?,?) "
            "ON CONFLICT(provider_id,model_id) DO UPDATE SET favorite=excluded.favorite,manual=excluded.manual,updated=excluded.updated",
            (provider_id, model_id, fav, is_manual, now, now),
        )
        row = cx.execute("SELECT * FROM provider_models WHERE provider_id=? AND model_id=?", (provider_id, model_id)).fetchone()
    return {**dict(row), "favorite": bool(row["favorite"]), "manual": bool(row["manual"])}


def provider_model_delete(provider_id: str, model_id: str) -> bool:
    """把一个模型从目录里拿掉。

    取消常用只是清掉标记，行还留着；手动加错的名字不在供应商的抓取结果里，
    不删就永远清不掉。抓来的删掉后，下次「获取 / 刷新」会自己回来。
    """
    with conn() as cx:
        cur = cx.execute(
            "DELETE FROM provider_models WHERE provider_id=? AND model_id=?",
            (provider_id, model_id),
        )
    return cur.rowcount > 0


def provider_models_refresh(provider_id: str, model_ids: list[str]) -> int:
    for model_id in dict.fromkeys(model_ids):
        provider_model_upsert(provider_id, model_id, manual=False)
    return len(list(dict.fromkeys(model_ids)))


# ---------------------------------------------------------------- MCP 工具服务器

def mcp_server_list() -> list:
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,name,url,transport,enabled,made,updated,headers_box FROM mcp_servers "
            "ORDER BY made ASC"
        ).fetchall()
    return [{**{k: row[k] for k in ("id", "name", "url", "transport", "enabled", "made", "updated")},
             "has_credentials": bool(row["headers_box"])} for row in rows]


def mcp_server_get(server_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute("SELECT * FROM mcp_servers WHERE id=?", (server_id,)).fetchone()
    return dict(row) if row else None


def mcp_server_upsert(server_id: str, name: str, url: str, transport: str,
                      headers_box: str | None, enabled: bool = True) -> dict:
    now = int(time.time())
    old = mcp_server_get(server_id) if server_id else None
    server_id = server_id or new_id()
    box = old["headers_box"] if old and headers_box is None else (headers_box or "")
    with conn() as cx:
        cx.execute(
            "INSERT INTO mcp_servers (id,name,url,transport,headers_box,enabled,made,updated) "
            "VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "name=excluded.name,url=excluded.url,transport=excluded.transport,"
            "headers_box=excluded.headers_box,enabled=excluded.enabled,updated=excluded.updated",
            (server_id, name, url, transport, box, 1 if enabled else 0, now, now),
        )
    return mcp_server_get(server_id) or {}


def mcp_server_delete(server_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM mcp_servers WHERE id=?", (server_id,))
    return cur.rowcount > 0


def chat_mcp_server_ids(chat_id: str) -> list[str]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT server_id FROM chat_mcp_servers WHERE chat_id=? ORDER BY server_id", (chat_id,)
        ).fetchall()
    return [row["server_id"] for row in rows]


def chat_mcp_servers(chat_id: str) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT s.* FROM mcp_servers s JOIN chat_mcp_servers c ON c.server_id=s.id "
            "WHERE c.chat_id=? AND s.enabled=1 ORDER BY s.made ASC", (chat_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def chat_mcp_servers_set(chat_id: str, server_ids: list[str]) -> bool:
    if not chat_get(chat_id):
        return False
    clean = list(dict.fromkeys(server_id for server_id in server_ids if mcp_server_get(server_id)))
    with conn() as cx:
        cx.execute("DELETE FROM chat_mcp_servers WHERE chat_id=?", (chat_id,))
        cx.executemany(
            "INSERT INTO chat_mcp_servers (chat_id,server_id) VALUES (?,?)",
            [(chat_id, server_id) for server_id in clean],
        )
    return True


def chat_home_todos_enabled(chat_id: str) -> bool:
    with conn() as cx:
        row = cx.execute(
            "SELECT todos_enabled FROM chat_home_tools WHERE chat_id=?", (chat_id,)
        ).fetchone()
    return bool(row and row["todos_enabled"])


def chat_home_todos_set(chat_id: str, enabled: bool) -> bool:
    if not chat_get(chat_id):
        return False
    with conn() as cx:
        cx.execute(
            "INSERT INTO chat_home_tools (chat_id,todos_enabled) VALUES (?,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET todos_enabled=excluded.todos_enabled",
            (chat_id, 1 if enabled else 0),
        )
    return True


# ---------------------------------------------------------------- 聊天指令

def instruction_list() -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,name,content,made,updated FROM instruction_presets ORDER BY made ASC"
        ).fetchall()
    return [dict(row) for row in rows]


def instruction_get(instruction_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute("SELECT * FROM instruction_presets WHERE id=?", (instruction_id,)).fetchone()
    return dict(row) if row else None


def instruction_upsert(instruction_id: str, name: str, content: str) -> dict:
    now = int(time.time())
    instruction_id = instruction_id or new_id()
    with conn() as cx:
        cx.execute(
            "INSERT INTO instruction_presets (id,name,content,made,updated) VALUES (?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET name=excluded.name,content=excluded.content,updated=excluded.updated",
            (instruction_id, name, content, now, now),
        )
    return instruction_get(instruction_id) or {}


def instruction_delete(instruction_id: str) -> bool:
    with conn() as cx:
        cur = cx.execute("DELETE FROM instruction_presets WHERE id=?", (instruction_id,))
    return cur.rowcount > 0


def chat_instruction_ids(chat_id: str) -> list[str]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT instruction_id FROM chat_instruction_presets WHERE chat_id=? ORDER BY instruction_id",
            (chat_id,),
        ).fetchall()
    return [row["instruction_id"] for row in rows]


def chat_instructions(chat_id: str) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT i.* FROM instruction_presets i JOIN chat_instruction_presets c "
            "ON c.instruction_id=i.id WHERE c.chat_id=? ORDER BY i.made ASC", (chat_id,)
        ).fetchall()
    return [dict(row) for row in rows]


def chat_instructions_set(chat_id: str, instruction_ids: list[str]) -> bool:
    if not chat_get(chat_id):
        return False
    clean = list(dict.fromkeys(item_id for item_id in instruction_ids if instruction_get(item_id)))
    with conn() as cx:
        cx.execute("DELETE FROM chat_instruction_presets WHERE chat_id=?", (chat_id,))
        cx.executemany(
            "INSERT INTO chat_instruction_presets (chat_id,instruction_id) VALUES (?,?)",
            [(chat_id, item_id) for item_id in clean],
        )
    return True
# ---------------------------------------------------------------- 消息 seq

def message_max_id(chat_id: str) -> int:
    """按 rowid 拿最大值，当增量游标用。"""
    with conn() as cx:
        r = cx.execute(
            "SELECT COALESCE(MAX(rowid),0) FROM messages WHERE chat_id=?",
            (chat_id,),
        ).fetchone()
    return int(r[0])


def message_since(chat_id: str, since: int, limit: int = 200) -> list:
    with conn() as cx:
        rows = cx.execute(
            "SELECT rowid, id, chat_id, role, content, made "
            "FROM messages WHERE chat_id=? AND rowid>? "
            "ORDER BY rowid ASC LIMIT ?",
            (chat_id, since, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def message_update(msg_id: str, content: str) -> bool:
    with conn() as cx:
        cur = cx.execute("UPDATE messages SET content=? WHERE id=?", (content, msg_id))
    return cur.rowcount > 0


def message_usage_update(msg_id: str, usage: dict) -> bool:
    """Save provider-reported usage only; callers must not synthesize estimates."""
    allowed = (
        "input_tokens", "output_tokens", "total_tokens", "cached_tokens",
        "cache_write_tokens", "cache_write_5m_tokens", "cache_write_1h_tokens",
        "reasoning_tokens", "cost", "upstream_cost", "duration_ms",
        "model_duration_ms", "tokens_per_second",
    )
    clean = {}
    for key in allowed:
        value = usage.get(key) if isinstance(usage, dict) else None
        if isinstance(value, (int, float)) and value >= 0:
            if isinstance(value, float):
                clean[key] = round(value, 8 if key in {"cost", "upstream_cost"} else 2)
            else:
                clean[key] = value
    if isinstance(usage, dict):
        if usage.get("cache_checkpoint") is True:
            clean["cache_checkpoint"] = True
        tts_turn_id = usage.get("tts_turn_id")
        if isinstance(tts_turn_id, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,120}", tts_turn_id):
            clean["tts_turn_id"] = tts_turn_id
    with conn() as cx:
        cur = cx.execute(
            "UPDATE messages SET usage_json=? WHERE id=?",
            (json.dumps(clean, ensure_ascii=False, separators=(",", ":")), msg_id),
        )
    return cur.rowcount > 0


def message_thinking_update(msg_id: str, thinking: str) -> bool:
    with conn() as cx:
        cur = cx.execute(
            "UPDATE messages SET thinking=? WHERE id=?",
            (thinking[:200_000], msg_id),
        )
    return cur.rowcount > 0


def message_display_split_set(msg_id: str, enabled: bool) -> bool:
    with conn() as cx:
        cur = cx.execute(
            "UPDATE messages SET display_split=? WHERE id=?",
            (1 if enabled else 0, msg_id),
        )
    return cur.rowcount > 0


def message_version_add(message_id: str, content: str, reason: str = "") -> dict:
    row = {"id": new_id(), "message_id": message_id, "content": content,
           "reason": reason, "made": int(time.time())}
    with conn() as cx:
        cx.execute(
            "INSERT INTO message_versions (id,message_id,content,reason,made) "
            "VALUES (:id,:message_id,:content,:reason,:made)", row,
        )
    return row


def message_version_get(version_id: str) -> dict | None:
    with conn() as cx:
        row = cx.execute("SELECT * FROM message_versions WHERE id=?", (version_id,)).fetchone()
    return dict(row) if row else None


def message_version_delete(version_id: str) -> None:
    with conn() as cx:
        cx.execute("DELETE FROM message_versions WHERE id=?", (version_id,))


def message_versions(message_id: str) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT * FROM message_versions WHERE message_id=? ORDER BY made DESC, rowid DESC",
            (message_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def tool_call_add(chat_id: str, assistant_message_id: str, name: str, arguments: str) -> dict:
    row = {"id": new_id(), "chat_id": chat_id, "assistant_message_id": assistant_message_id,
           "name": name, "arguments": arguments, "result": "", "is_error": 0,
           "made": int(time.time())}
    with conn() as cx:
        cx.execute(
            "INSERT INTO tool_calls (id,chat_id,assistant_message_id,name,arguments,result,is_error,made) "
            "VALUES (:id,:chat_id,:assistant_message_id,:name,:arguments,:result,:is_error,:made)", row,
        )
    return row


def tool_call_finish(tool_call_id: str, result: str, is_error: bool) -> bool:
    with conn() as cx:
        cur = cx.execute("UPDATE tool_calls SET result=?, is_error=? WHERE id=?", (result, int(is_error), tool_call_id))
    return cur.rowcount > 0


# ---------------------------------------------------------------- 引用

def message_quote(row: dict) -> dict | None:
    try:
        quote = json.loads(row.get("quote_json") or "null")
    except (TypeError, json.JSONDecodeError):
        return None
    return quote if isinstance(quote, dict) and quote.get("message_id") else None


def message_quote_set(msg_id: str, quoted: dict | None) -> dict | None:
    """把被引用的那条存成副本挂到这条上；quoted 是 None 就摘掉。"""
    quote = None
    if quoted:
        quote = {"message_id": quoted["id"], "role": quoted["role"], "content": str(quoted.get("content") or ""),
                 "made": int(quoted.get("made") or 0)}
    with conn() as cx:
        cx.execute("UPDATE messages SET quote_json=? WHERE id=?",
                   (json.dumps(quote, ensure_ascii=False) if quote else "", msg_id))
    return quote


def message_quote_view(row: dict) -> dict | None:
    """给界面的引用：副本加上被引用那条的第一张图（还在的话）。"""
    quote = message_quote(row)
    if not quote:
        return None
    images = message_attachments([quote["message_id"]]).get(quote["message_id"], [])
    return {**quote, "image": images[0] if images else ""}


def _squeeze(text: str) -> str:
    return re.sub(r"\s+", "", str(text or "")).casefold()


def message_find_by_words(chat_id: str, words: str, before: int | None = None, limit: int = 200) -> dict | None:
    """Cloudy 写的 [[quote:那几个字]]：在他看得到的最近几百条里找含这几个字的那条，越近越先。"""
    needle = _squeeze(words)
    if len(needle) < 2:
        return None
    for row in reversed(message_list(chat_id, limit=limit, before=before)):
        if row["role"] in {"user", "assistant"} and needle in _squeeze(row.get("content")):
            return row
    return None


MEMORY_PICKS_MAX = 12


def message_memory_picks(row: dict) -> list[str]:
    try:
        picks = json.loads(row.get("memory_picks") or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    return [str(p) for p in picks if p] if isinstance(picks, list) else []


def message_memory_picks_set(msg_id: str, card_ids: list[str]) -> None:
    with conn() as cx:
        cx.execute("UPDATE messages SET memory_picks=? WHERE id=?",
                   (json.dumps(card_ids[:MEMORY_PICKS_MAX]), msg_id))


def memory_picks_brief(chat_id: str, rows: list[dict]) -> dict[str, list[dict]]:
    """消息下面那行「带了几张记忆」要的：每张的 id、正文、事件。卡后来删了就标出来。"""
    wanted = {r["id"]: message_memory_picks(r) for r in rows if r.get("role") == "user"}
    all_ids = [i for ids in wanted.values() for i in ids]
    if not all_ids:
        return {}
    found = {card["id"]: card for card in memory_cards_by_id(chat_id, list(dict.fromkeys(all_ids)))}
    for i in dict.fromkeys(all_ids):
        if i not in found:
            bookmark = bookmark_get(chat_id, i)
            if bookmark:
                # 书签在这一行里给概括，没概括就给第一句原话。
                first = bookmark["lines"][0]["content"] if bookmark["lines"] else ""
                found[i] = {**bookmark, "content": bookmark.get("label") or first}
    brief = {}
    for msg_id, ids in wanted.items():
        if not ids:
            continue
        brief[msg_id] = [
            {"id": i, "content": found[i]["content"], "thread": found[i].get("thread") or "",
             "thread_role": found[i].get("thread_role") or "", "memory_type": found[i].get("memory_type") or "",
             "kind": found[i].get("kind") or "card", "missing": False} if i in found else
            {"id": i, "content": "", "thread": "", "thread_role": "", "memory_type": "", "kind": "card",
             "missing": True}
            for i in ids
        ]
    return brief


REACTION_MAX = 16


def clean_reaction(raw: object) -> str:
    """一个表情，空串表示撤掉。带字母、数字、汉字或空白的都不算表情。"""
    text = str(raw or "").strip()
    if len(text) > REACTION_MAX or any(ch.isalnum() or ch.isspace() for ch in text):
        raise ValueError("只能是一个表情")
    return text


def message_pinned_list(chat_id: str) -> list[dict]:
    """这间聊天里钉住的消息，按说的先后。"""
    with conn() as cx:
        rows = cx.execute(
            "SELECT rowid, * FROM messages WHERE chat_id=? AND pinned>0 ORDER BY rowid",
            (chat_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def message_pin_targets(chat_id: str, ids: list[str]) -> list[str]:
    """要钉（或取消）的消息 id。一条回复拆成的几个气泡算一条：钉一个，整条回复一起钉。
    她自己连着发的几条不连带，她勾哪条就是哪条。不在这间聊天里的 id 不算。"""
    wanted = [str(i) for i in ids if str(i or "").strip()]
    if not wanted:
        return []
    out: list[str] = []
    with conn() as cx:
        marks = ",".join("?" * len(wanted))
        rows = cx.execute(
            f"SELECT rowid, id, role FROM messages WHERE chat_id=? AND id IN ({marks})",
            (chat_id, *wanted),
        ).fetchall()
        for row in rows:
            if row["role"] != "assistant":
                out.append(row["id"])
                continue
            rowid = int(row["rowid"])
            before = cx.execute(
                "SELECT COALESCE(MAX(rowid),0) AS r FROM messages WHERE chat_id=? AND rowid<? AND role!='assistant'",
                (chat_id, rowid),
            ).fetchone()["r"]
            after = cx.execute(
                "SELECT MIN(rowid) AS r FROM messages WHERE chat_id=? AND rowid>? AND role!='assistant'",
                (chat_id, rowid),
            ).fetchone()["r"]
            run = cx.execute(
                "SELECT id FROM messages WHERE chat_id=? AND role='assistant' AND rowid>? AND rowid<?",
                (chat_id, before, after if after is not None else 2**62),
            ).fetchall()
            out.extend(r["id"] for r in run)
    seen: set[str] = set()
    return [i for i in out if not (i in seen or seen.add(i))]


def message_pins_set(chat_id: str, ids: list[str], pinned: bool) -> int:
    """钉住或取消这些消息；返回改了几条。"""
    if not ids:
        return 0
    marks = ",".join("?" * len(ids))
    with conn() as cx:
        if pinned:
            cur = cx.execute(
                f"UPDATE messages SET pinned=? WHERE chat_id=? AND pinned=0 AND id IN ({marks})",
                (int(time.time()), chat_id, *ids),
            )
        else:
            cur = cx.execute(
                f"UPDATE messages SET pinned=0 WHERE chat_id=? AND pinned>0 AND id IN ({marks})",
                (chat_id, *ids),
            )
    return cur.rowcount


def message_pins_clear(chat_id: str) -> list[str]:
    """全部取消；返回取消了哪些。"""
    with conn() as cx:
        ids = [r["id"] for r in cx.execute(
            "SELECT id FROM messages WHERE chat_id=? AND pinned>0", (chat_id,)).fetchall()]
        cx.execute("UPDATE messages SET pinned=0 WHERE chat_id=? AND pinned>0", (chat_id,))
    return ids


def message_reaction_set(msg_id: str, emoji: str) -> dict | None:
    """换掉这条消息上的表情（一条只留一个）；返回改后的消息，找不到是 None。"""
    with conn() as cx:
        cur = cx.execute("UPDATE messages SET reaction=? WHERE id=?", (emoji, msg_id))
    return message_get(msg_id) if cur.rowcount else None


def message_user_run(chat_id: str, before: int | None = None) -> list[dict]:
    """她最近连着发的那几条，最新的在前。

    往回走，跳过助手还在写的、或者空着的那几条；碰到助手真说过话的一条就停。
    before 给了就只看那一行之前的（重新生成时用来找那一轮回的是哪几条）。
    """
    run: list[dict] = []
    for row in reversed(message_list(chat_id, limit=40, before=before)):
        if row["role"] == "user":
            run.append(row)
            if len(run) >= 8:
                break
        elif run and row["role"] == "assistant" and str(row.get("content") or "").strip():
            break
    return run


def message_reacted_only(msg_id: str) -> bool:
    """这条回复里成功贴过表情。正文空着时，这一轮就只是一个表情。"""
    with conn() as cx:
        row = cx.execute(
            "SELECT 1 FROM tool_calls WHERE assistant_message_id=? AND name='React' AND is_error=0 LIMIT 1",
            (msg_id,),
        ).fetchone()
    return bool(row)


def message_delete(msg_id: str) -> bool:
    with conn() as cx:
        cx.execute("DELETE FROM message_versions WHERE message_id=?", (msg_id,))
        cx.execute("DELETE FROM tool_calls WHERE assistant_message_id=?", (msg_id,))
        cur = cx.execute("DELETE FROM messages WHERE id=?", (msg_id,))
    return cur.rowcount > 0


def message_delete_many(msg_ids: list[str]) -> int:
    """一次删多条消息，也一起清掉各自的版本和工具记录。"""
    ids = list(dict.fromkeys(msg_ids))
    if not ids:
        return 0
    marks = ",".join("?" for _ in ids)
    with conn() as cx:
        cx.execute(f"DELETE FROM message_versions WHERE message_id IN ({marks})", ids)
        cx.execute(f"DELETE FROM tool_calls WHERE assistant_message_id IN ({marks})", ids)
        cur = cx.execute(f"DELETE FROM messages WHERE id IN ({marks})", ids)
    return cur.rowcount



# ---------------------------------------------------------------- 供应商用量流水

def provider_usage_event_add(provider_id: str, key_hash: str, message_id: str,
                             request_kind: str, cost: float, made: int | None = None,
                             *, input_tokens: int = 0, cached_tokens: int = 0,
                             cache_observed: bool = False) -> dict | None:
    try:
        clean_cost = float(cost)
        clean_input_tokens = max(0, int(input_tokens or 0))
        clean_cached_tokens = max(0, int(cached_tokens or 0))
    except (TypeError, ValueError):
        return None
    if clean_cost < 0 or not provider_id or not key_hash:
        return None
    row = {
        "id": new_id(),
        "provider_id": provider_id,
        "key_hash": key_hash,
        "message_id": message_id or "",
        "request_kind": (request_kind or "chat_reply")[:80],
        "cost": round(clean_cost, 8),
        "input_tokens": clean_input_tokens,
        "cached_tokens": clean_cached_tokens,
        "cache_observed": int(bool(cache_observed)),
        "made": int(made or time.time()),
        "source": "request",
    }
    with conn() as cx:
        cx.execute(
            "INSERT INTO provider_usage_events "
            "(id,provider_id,key_hash,message_id,request_kind,cost,input_tokens,"
            "cached_tokens,cache_observed,made,source) "
            "VALUES (:id,:provider_id,:key_hash,:message_id,:request_kind,:cost,"
            ":input_tokens,:cached_tokens,:cache_observed,:made,:source)",
            row,
        )
    return row


def provider_usage_backfill_legacy(provider_id: str, key_hash: str) -> int:
    """Import old provider-reported message costs once for the unchanged OpenRouter key."""
    if not provider_id or not key_hash:
        return 0
    inserted = 0
    with conn() as cx:
        rows = cx.execute(
            "SELECT id,made,usage_json FROM messages "
            "WHERE role='assistant' AND usage_json NOT IN ('', '{}')"
        ).fetchall()
        for row in rows:
            try:
                usage = json.loads(row["usage_json"] or "{}")
                cost = float(usage.get("cost"))
            except (TypeError, ValueError, json.JSONDecodeError):
                continue
            if cost < 0:
                continue
            event_id = "legacy:" + row["id"]
            cur = cx.execute(
                "INSERT OR IGNORE INTO provider_usage_events "
                "(id,provider_id,key_hash,message_id,request_kind,cost,made,source) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (event_id, provider_id, key_hash, row["id"], "legacy_message",
                 round(cost, 8), int(row["made"]), "legacy_message"),
            )
            inserted += max(0, cur.rowcount)
    return inserted


def provider_usage_events(provider_id: str, key_hash: str) -> list[dict]:
    with conn() as cx:
        rows = cx.execute(
            "SELECT cost,made,input_tokens,cached_tokens,cache_observed "
            "FROM provider_usage_events "
            "WHERE provider_id=? AND key_hash=? ORDER BY made ASC",
            (provider_id, key_hash),
        ).fetchall()
    return [dict(row) for row in rows]
