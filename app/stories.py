"""睡前故事：投稿箱、讲过的故事、写故事的设置，和每篇带多少上下文。

她往投稿箱里投纸条（想听什么、用什么语言、这篇带哪些上下文）。点「讲一个」时，
先用她点名的那张，没点名就用箱子里的下一张（置顶的先，然后按投进来的先后）；
箱子空了，他按设置里那套默认自己挑题目。

上下文的规矩照日记唤醒：总预算她来定；固定大小的几块（口吻、摘要、读书笔记、
上一篇）先算，光这些就超了就直说，不硬塞；「最近聊的」从新往旧塞，塞不下的从
最旧的省，并记下省了几条。写出来的故事另算，不占这份预算。

长度按「听多久」定，再按语言换算：中文每分钟约 200 字，英文约 135 词。

这里只管数据和不靠模型的计算；叫模型、朗读在 main.py。
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from datetime import datetime

from . import db
from .study import estimate_tokens

LANGUAGES = ("zh", "en")
LANGUAGE_NAMES = {"zh": "中文", "en": "English"}
# 纸条上的板块。book 另外带一本书的 id。（以前的 previous「接着上一篇」换成了纸条上的续篇，存着的不认了。）
CHIPS = ("voice", "summary", "recent", "memory", "book")
DEFAULT_CHIPS = {"voice": True, "summary": True, "recent": False, "memory": False, "book": False}
# 纸条上想听哪种故事：固定这一套，可以多选；一个不选是他自己挑。名字原样给模型看，个别的带一句尺度。
TAGS = (("fairy_tale", "Fairy tale"), ("myth", "Myth & legend"), ("fable", "Fable"), ("adventure", "Adventure"),
        ("mystery", "Mystery"), ("fantasy", "Fantasy"), ("scifi", "Sci-fi"), ("eerie", "Eerie"),
        ("romance", "Romance"), ("comedy", "Comedy"), ("slice", "Slice of life"), ("bittersweet", "Bittersweet"),
        ("us", "Us"))
TAG_NAMES = dict(TAGS)
TAG_NOTES = {"eerie": "Eerie: strange and a little frightening is fine; no gore.",
             "us": "Us: the story is about you and Morry; draw on what you share."}
# 长篇：投稿时就说好是连着讲的，可以定几夜（0 是不定），讲到最后一夜或纸条上勾了 Final part 就收尾。
NIGHTS_RANGE = (2, 7)
DEFAULT_PLAN = {"tags": [], "serial": False, "nights": 0, "continue_id": "", "final": False}
SERIES_NOTES_CHARS = 6000

DEFAULT_MINUTES = 15
MINUTES_RANGE = (5, 40)
DEFAULT_BUDGET = 24000
BUDGET_RANGE = (12000, 80000)
# 中文每分钟约 200 字，英文约 135 词（慢慢讲故事的语速）。
PACE = {"zh": 200, "en": 135}
# 开了「翻记忆卡」，给他翻出来的那些留的地方。
MEMORY_RESERVE = 5000
# 「最近聊的」最多往回看几天、每条最多算多长。
RECENT_DAYS = 7
RECENT_LINE_CHARS = 3000
# 讲过的故事目录最多列几篇。
CATALOG_LIMIT = 40
MAX_SLIP_CHARS = 2000
# 写故事、画版头用哪种 effort：空着是跟着那间聊天。
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# 版头画几稿：第一稿看外形，最后一稿是成稿，中间都是试看稿。
DEFAULT_PAINT_ROUNDS = 3
PAINT_ROUNDS_RANGE = (3, 6)
# 小物件：看图改几轮（0 是画一次就收）；中文约每 800 字、英文约每 400 词一件，1–4 件。
DEFAULT_SPOT_ROUNDS = 1
SPOT_ROUNDS_RANGE = (0, 3)
SPOT_UNIT = {"zh": 800, "en": 400}
SPOT_MAX = 4
# 开头这么多字符里不放（第一页是标题和版头），两件之间至少隔这么多字符（大约一页）。
SPOT_SKIP = {"zh": 260, "en": 700}
# 留言：故事写完，他挑两三处句尾停下来说一两句。短的两条、长的三条；第一段不放，两条之间隔开。
NOTE_MAX = 3
NOTE_LONG = {"zh": 1500, "en": 700}
NOTE_GAP = {"zh": 250, "en": 1000}
NOTE_CHARS = {"zh": 90, "en": 320}
NOTE_QUOTE_CHARS = 120
NOTES_ACTIVE = ("queued", "writing")
NOTE_COLUMNS = {"notes_status": "TEXT NOT NULL DEFAULT ''", "notes_error": "TEXT NOT NULL DEFAULT ''"}
# 句子在哪里结束：中文的句号叹号问号省略号（连着后面的引号括号），英文的 .!? 后面跟空白或段尾。
SENTENCE_END = re.compile(r'(?:[。！？!?…]+|\.+(?=["”’\')\]]*(?:\s|$)))["”’」』）)\]]*')
SPOT_GAP = {"zh": 420, "en": 1200}
SPOT_NAME_CHARS = 40
SPOT_QUOTE_CHARS = 80
SPOT_LOOK_CHARS = 400
# 「他的口吻」最多挑几条指令。
MAX_INSTRUCTIONS = 50
MAX_SLIPS = 200
# 朗读一段最多多少字符（语音服务一次最多 4500），第一段短一点，按了播放快点出声。
# 朗读的语气：tags 是小模型看着加；soft 是每段开头固定一个 [softly]；none 是原文照念。
TONES = ("tags", "soft", "none")
DEFAULT_TONE = "tags"
# 纸条和每篇故事自己带的一整套（语言和上下文另外存在自己的列里）。
SETTING_KEYS = ("chat_id", "effort", "minutes", "budget", "paint_rounds", "paint_provider_id", "paint_model_id",
                "paint_effort", "spots_on", "notes_on", "spot_rounds", "spot_provider_id", "spot_model_id",
                "spot_effort", "note_provider_id", "note_model_id", "note_effort", "voice", "body_tone", "note_tone")

AUDIO_CHUNK_CHARS = 1400
AUDIO_FIRST_CHUNK_CHARS = 500

SCHEMA = """
CREATE TABLE IF NOT EXISTS story_slips (
    id        TEXT PRIMARY KEY,
    text      TEXT NOT NULL DEFAULT '',
    language  TEXT NOT NULL DEFAULT 'zh',
    context   TEXT NOT NULL DEFAULT '{}',
    pinned    INTEGER NOT NULL DEFAULT 0,
    story_id  TEXT NOT NULL DEFAULT '',
    settings  TEXT NOT NULL DEFAULT '{}',
    plan      TEXT NOT NULL DEFAULT '{}',
    made      INTEGER NOT NULL,
    updated   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS stories (
    id         TEXT PRIMARY KEY,
    slip_id    TEXT NOT NULL DEFAULT '',
    slip_text  TEXT NOT NULL DEFAULT '',
    language   TEXT NOT NULL DEFAULT 'zh',
    context    TEXT NOT NULL DEFAULT '{}',
    minutes    INTEGER NOT NULL DEFAULT 15,
    title      TEXT NOT NULL DEFAULT '',
    synopsis   TEXT NOT NULL DEFAULT '',
    outline    TEXT NOT NULL DEFAULT '',
    headpiece  TEXT NOT NULL DEFAULT '',
    body       TEXT NOT NULL DEFAULT '',
    status     TEXT NOT NULL DEFAULT 'queued',
    error      TEXT NOT NULL DEFAULT '',
    report     TEXT NOT NULL DEFAULT '{}',
    art_status TEXT NOT NULL DEFAULT '',
    art_stage  TEXT NOT NULL DEFAULT '',
    art_error  TEXT NOT NULL DEFAULT '',
    art_note   TEXT NOT NULL DEFAULT '',
    art_version INTEGER NOT NULL DEFAULT 0,
    art_round  INTEGER NOT NULL DEFAULT 0,
    art_rounds INTEGER NOT NULL DEFAULT 0,
    made       INTEGER NOT NULL,
    updated    INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_stories_made ON stories(made DESC);

CREATE TABLE IF NOT EXISTS story_notes (
    story_id  TEXT NOT NULL,
    idx       INTEGER NOT NULL,
    quote     TEXT NOT NULL DEFAULT '',
    note      TEXT NOT NULL DEFAULT '',
    para      INTEGER NOT NULL DEFAULT 0,
    at        INTEGER NOT NULL DEFAULT 0,
    updated   INTEGER NOT NULL,
    PRIMARY KEY (story_id, idx)
);

-- 一篇可以有好几份朗读，每份记着念的时候用的是什么。正文（kind story）和留言（kind note）各一串，
-- stories.reading_id 是正文播哪份，stories.note_reading_id 是留言播哪份。kind 空着是以前正文留言一起的那种，
-- 服务器第一次碰到时拆成一份正文一份留言。
CREATE TABLE IF NOT EXISTS story_readings (
    id          TEXT PRIMARY KEY,
    story_id    TEXT NOT NULL,
    voice_id    TEXT NOT NULL DEFAULT '',
    voice_name  TEXT NOT NULL DEFAULT '',
    model_id    TEXT NOT NULL DEFAULT '',
    model_name  TEXT NOT NULL DEFAULT '',
    body_tone   TEXT NOT NULL DEFAULT '',
    note_tone   TEXT NOT NULL DEFAULT '',
    tagger      TEXT NOT NULL DEFAULT '{}',
    known       INTEGER NOT NULL DEFAULT 1,
    kind        TEXT NOT NULL DEFAULT '',
    made        INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_story_readings ON story_readings(story_id, made);

CREATE TABLE IF NOT EXISTS story_spots (
    story_id  TEXT NOT NULL,
    idx       INTEGER NOT NULL,
    name      TEXT NOT NULL DEFAULT '',
    quote     TEXT NOT NULL DEFAULT '',
    look      TEXT NOT NULL DEFAULT '',
    para      INTEGER NOT NULL DEFAULT 0,
    at        INTEGER NOT NULL DEFAULT 0,
    status    TEXT NOT NULL DEFAULT 'queued',
    error     TEXT NOT NULL DEFAULT '',
    version   INTEGER NOT NULL DEFAULT 0,
    width     INTEGER NOT NULL DEFAULT 0,
    height    INTEGER NOT NULL DEFAULT 0,
    rows      TEXT NOT NULL DEFAULT '[]',
    updated   INTEGER NOT NULL,
    PRIMARY KEY (story_id, idx)
);
"""

# 正在写的几种状态。写到一半服务重启了，开机时改成出错，让她重讲。
ACTIVE = ("queued", "outlining", "writing")
# 版头：art_status 空着是还没画；queued 排着队；painting 正在画（art_stage 是第几稿）；done / error。
ART_COLUMNS = {
    "art_status": "TEXT NOT NULL DEFAULT ''", "art_stage": "TEXT NOT NULL DEFAULT ''",
    "art_error": "TEXT NOT NULL DEFAULT ''", "art_note": "TEXT NOT NULL DEFAULT ''",
    "art_version": "INTEGER NOT NULL DEFAULT 0",
    "art_round": "INTEGER NOT NULL DEFAULT 0", "art_rounds": "INTEGER NOT NULL DEFAULT 0",
}
ART_ACTIVE = ("queued", "painting")
# 小物件：spots_status 空着是还没画；queued 排着队；picking 正在挑；drawing 正在画；done / error。
SPOT_COLUMNS = {"spots_status": "TEXT NOT NULL DEFAULT ''", "spots_error": "TEXT NOT NULL DEFAULT ''"}
SPOTS_ACTIVE = ("queued", "picking", "drawing")
# 这篇自己的那套设置，和播哪份朗读。
STORY_COLUMNS = {"settings": "TEXT NOT NULL DEFAULT '{}'", "reading_id": "TEXT NOT NULL DEFAULT ''",
                 "note_reading_id": "TEXT NOT NULL DEFAULT ''"}
# 想听哪种（tags；Morry 没选就是他构思时报的，tags_auto 记着）；长篇的哪一串（series_id 是第一夜那篇的 id）、第几夜、说好几夜、
# 是不是最后一夜；series_notes 是他自己记的长篇笔记（只给下一夜的他看，不给 Morry）。
SERIES_COLUMNS = {"tags": "TEXT NOT NULL DEFAULT '[]'", "series_id": "TEXT NOT NULL DEFAULT ''",
                  "part": "INTEGER NOT NULL DEFAULT 0", "nights": "INTEGER NOT NULL DEFAULT 0",
                  "final": "INTEGER NOT NULL DEFAULT 0", "series_notes": "TEXT NOT NULL DEFAULT ''",
                  "tags_auto": "INTEGER NOT NULL DEFAULT 0"}
READING_KINDS = ("story", "note")
# 给画版头的看，前面几篇的版头画了什么，免得摆法重复。
ART_CATALOG_LIMIT = 12


def init_db() -> None:
    with db.conn() as cx:
        cx.executescript(SCHEMA)
        have = {row[1] for row in cx.execute("PRAGMA table_info(stories)")}
        for column, kind in {**ART_COLUMNS, **SPOT_COLUMNS, **NOTE_COLUMNS, **STORY_COLUMNS, **SERIES_COLUMNS}.items():
            if column not in have:
                cx.execute(f"ALTER TABLE stories ADD COLUMN {column} {kind}")
        have = {row[1] for row in cx.execute("PRAGMA table_info(story_readings)")}
        if "kind" not in have:
            cx.execute("ALTER TABLE story_readings ADD COLUMN kind TEXT NOT NULL DEFAULT ''")
        slip_columns = {row[1] for row in cx.execute("PRAGMA table_info(story_slips)")}
        if "plan" not in slip_columns:
            cx.execute("ALTER TABLE story_slips ADD COLUMN plan TEXT NOT NULL DEFAULT '{}'")
        if "settings" not in slip_columns:
            # 纸条以前只记写的字、语言、上下文；还在箱子里的那几张照现在的默认补上一套。
            cx.execute("ALTER TABLE story_slips ADD COLUMN settings TEXT NOT NULL DEFAULT '{}'")
            try:
                cx.execute("UPDATE story_slips SET settings=? WHERE story_id=''",
                           (json.dumps(settings_of(config()), ensure_ascii=False),))
            except sqlite3.OperationalError:
                pass
        now = int(time.time())
        cx.execute("UPDATE stories SET status='error', error='写到一半服务重启了，再讲一次吧', updated=? "
                   "WHERE status IN ('queued','outlining','writing')", (now,))
        cx.execute("UPDATE stories SET art_status='error', art_error='画到一半服务重启了，按重画再来', updated=? "
                   "WHERE art_status IN ('queued','painting')", (now,))
        cx.execute("UPDATE stories SET spots_status='error', spots_error='画到一半服务重启了，按重画再来', updated=? "
                   "WHERE spots_status IN ('queued','picking','drawing')", (now,))
        cx.execute("UPDATE stories SET notes_status='error', notes_error='写到一半服务重启了，按重写再来', updated=? "
                   "WHERE notes_status IN ('queued','writing')", (now,))
        cx.execute("UPDATE story_spots SET status='error', error='画到一半服务重启了', updated=? "
                   "WHERE status IN ('queued','drawing')", (now,))


# ---------------------------------------------------------------- 设置

def _int_setting(key: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(db.setting_get(key, str(default)))))
    except (TypeError, ValueError):
        return default


# 画版头、画小物件、写留言各自可以另选模型：前缀 → 存在哪个设置里、核对出错时怎么称呼。
MODEL_PREFIXES = {"paint": ("story_paint_model", "画版头"), "spot": ("story_spot_model", "画小物件"),
                  "note": ("story_note_model", "写留言")}


def _picked_model(prefix: str) -> dict:
    """这一步用哪个模型：空着是跟写故事一样；effort 空着是跟着写故事的。"""
    try:
        saved = json.loads(db.setting_get(MODEL_PREFIXES[prefix][0], "") or "{}")
    except json.JSONDecodeError:
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    effort = str(saved.get("effort") or "")
    return {prefix + "_provider_id": str(saved.get("provider_id") or ""),
            prefix + "_model_id": str(saved.get("model_id") or ""),
            prefix + "_effort": effort if effort in EFFORTS else ""}


def normalize_language(value, fallback: str = "zh") -> str:
    value = str(value or "").strip().lower()
    return value if value in LANGUAGES else fallback


def _instruction_ids(value) -> list[str] | None:
    """「他的口吻」带哪几条指令。None 是跟着聊天里挂着的走；列表是她挑的那几条。"""
    if not isinstance(value, list):
        return None
    ids = [str(item).strip()[:64] for item in value if isinstance(item, str) and str(item).strip()]
    return list(dict.fromkeys(ids))[:MAX_INSTRUCTIONS]


def normalize_context(raw, base: dict | None = None) -> dict:
    """板块开关：只认 CHIPS 里的几个；book 开着就得带一本书的 id；
    voice 可以带 instruction_ids（挑哪几条指令，没有就跟着聊天）。"""
    base = dict(base or DEFAULT_CHIPS)
    out = {key: bool(base.get(key, DEFAULT_CHIPS[key])) for key in CHIPS}
    out["book_id"] = str(base.get("book_id") or "")
    out["instruction_ids"] = _instruction_ids(base.get("instruction_ids"))
    if isinstance(raw, dict):
        for key in CHIPS:
            if key in raw:
                out[key] = bool(raw[key])
        if "book_id" in raw:
            out["book_id"] = str(raw.get("book_id") or "").strip()[:64]
        if "instruction_ids" in raw:
            out["instruction_ids"] = _instruction_ids(raw.get("instruction_ids"))
    if not out["book"]:
        out["book_id"] = ""
    return out


def _voice_setting() -> dict:
    """朗读：用哪个音色（音色库里的那一条，空着是跟着语音服务），正文和留言各加哪档语气。"""
    try:
        saved = json.loads(db.setting_get("story_voice", "") or "{}")
    except json.JSONDecodeError:
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    return {"voice": str(saved.get("voice") or "")[:80],
            "body_tone": saved.get("body_tone") if saved.get("body_tone") in TONES else DEFAULT_TONE,
            "note_tone": saved.get("note_tone") if saved.get("note_tone") in TONES else DEFAULT_TONE}


def config() -> dict:
    try:
        saved = json.loads(db.setting_get("story_defaults", "") or "{}")
    except json.JSONDecodeError:
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    return {
        "language": normalize_language(saved.get("language")),
        "context": normalize_context(saved.get("context")),
        "minutes": _int_setting("story_minutes", DEFAULT_MINUTES, *MINUTES_RANGE),
        "budget": _int_setting("story_budget", DEFAULT_BUDGET, *BUDGET_RANGE),
        "chat_id": db.setting_get("story_chat_id", "") or "",
        "effort": effort if (effort := db.setting_get("story_effort", "") or "") in EFFORTS else "",
        "paint_rounds": _int_setting("story_paint_rounds", DEFAULT_PAINT_ROUNDS, *PAINT_ROUNDS_RANGE),
        "paint_rounds_range": list(PAINT_ROUNDS_RANGE),
        **_picked_model("paint"),
        "spots_on": db.setting_get("story_spots_on", "1") != "0",
        "notes_on": db.setting_get("story_notes_on", "1") != "0",
        "spot_rounds": _int_setting("story_spot_rounds", DEFAULT_SPOT_ROUNDS, *SPOT_ROUNDS_RANGE),
        "spot_rounds_range": list(SPOT_ROUNDS_RANGE),
        **_picked_model("spot"),
        **_picked_model("note"),
        **_voice_setting(),
        "tones": list(TONES),
        "tags": [{"key": key, "name": name} for key, name in TAGS],
        "nights_range": list(NIGHTS_RANGE),
        "efforts": list(EFFORTS),
        "minutes_range": list(MINUTES_RANGE),
        "budget_range": list(BUDGET_RANGE),
        "pace": dict(PACE),
    }


def settings_of(cfg: dict) -> dict:
    """默认设置里，纸条和故事自己也带一份的那些。"""
    return {key: cfg[key] for key in SETTING_KEYS}


def _bounded(payload: dict, key: str, low: int, high: int, name: str, unit: str) -> int:
    try:
        value = int(payload[key])
    except (TypeError, ValueError):
        raise ValueError(f"{name}不是有效数字")
    if not low <= value <= high:
        raise ValueError(f"{name}请设在 {low}–{high}{unit}")
    return value


def _check_model(payload: dict, base: dict, prefix: str, name: str) -> dict:
    provider_id = str(payload.get(prefix + "_provider_id", base[prefix + "_provider_id"]) or "").strip()
    model_id = str(payload.get(prefix + "_model_id", base[prefix + "_model_id"]) or "").strip()[:200]
    effort = str(payload.get(prefix + "_effort", base[prefix + "_effort"]) or "").strip()
    if model_id and (model_id != base[prefix + "_model_id"] or provider_id != base[prefix + "_provider_id"]):
        provider = db.provider_get(provider_id)
        if not provider or not provider.get("enabled"):
            raise ValueError(f"{name}的模型要选一个已启用的供应商")
        if not any(item["model_id"] == model_id for item in db.provider_model_list(provider_id)):
            raise ValueError(f"{name}的模型要选这个供应商已保存的模型")
    if not model_id:
        provider_id = ""
    if effort and effort not in EFFORTS:
        raise ValueError("effort 只能是 " + " / ".join(EFFORTS) + "，或者跟着写故事的")
    return {prefix + "_provider_id": provider_id, prefix + "_model_id": model_id, prefix + "_effort": effort}


def check_settings(payload: dict, base: dict) -> dict:
    """payload 里给了的几项对过以后换进 base（一整套），返回新的一整套。不写库。
    没改的那几项不再核对（比如那间聊天后来删了：讲的时候会退回当前那间）。"""
    payload = payload if isinstance(payload, dict) else {}
    out = {key: base[key] for key in SETTING_KEYS}
    if "minutes" in payload:
        out["minutes"] = _bounded(payload, "minutes", *MINUTES_RANGE, "听多久", " 分钟")
    if "budget" in payload:
        out["budget"] = _bounded(payload, "budget", *BUDGET_RANGE, "上下文预算", " tokens")
    if "paint_rounds" in payload:
        low, high = PAINT_ROUNDS_RANGE
        try:
            out["paint_rounds"] = _bounded(payload, "paint_rounds", low, high, "画几稿", " 稿")
        except ValueError as exc:
            raise ValueError(f"版头请画 {low}–{high} 稿" if "请设在" in str(exc) else str(exc))
    if "spot_rounds" in payload:
        low, high = SPOT_ROUNDS_RANGE
        try:
            out["spot_rounds"] = _bounded(payload, "spot_rounds", low, high, "小物件改几轮", " 轮")
        except ValueError as exc:
            raise ValueError(f"小物件请改 {low}–{high} 轮" if "请设在" in str(exc) else str(exc))
    if "chat_id" in payload:
        chat_id = str(payload.get("chat_id") or "").strip()
        if chat_id and chat_id != base["chat_id"]:
            chat = db.chat_get(chat_id)
            if not chat or db.clean_assistant(chat.get("assistant")) != db.DEFAULT_ASSISTANT:
                raise ValueError("找不到这间聊天")
        out["chat_id"] = chat_id
    if "effort" in payload:
        effort = str(payload.get("effort") or "").strip()
        if effort and effort not in EFFORTS:
            raise ValueError("effort 只能是 " + " / ".join(EFFORTS) + "，或者跟着聊天")
        out["effort"] = effort
    for prefix, (_key, name) in MODEL_PREFIXES.items():
        if any(key in payload for key in (prefix + "_provider_id", prefix + "_model_id", prefix + "_effort")):
            out.update(_check_model(payload, base, prefix, name))
    for key in ("spots_on", "notes_on"):
        if key in payload:
            out[key] = bool(payload[key])
    if "voice" in payload:
        out["voice"] = re.sub(r"[^a-zA-Z0-9_-]", "", str(payload.get("voice") or ""))[:80]
    for key in ("body_tone", "note_tone"):
        if key in payload:
            if payload[key] not in TONES:
                raise ValueError("语气只能是加语气、只保持轻声或不加")
            out[key] = payload[key]
    return out


def fill_settings(saved) -> dict:
    """存着的那一套；缺了哪项（以前没有的设置）照现在的默认补上。"""
    try:
        base = settings_of(config())
    except sqlite3.OperationalError:   # 设置表还没建（只在很旧的库升级时）
        return dict(saved) if isinstance(saved, dict) else {}
    if not isinstance(saved, dict):
        return base
    try:
        return check_settings({key: saved[key] for key in SETTING_KEYS if key in saved}, base)
    except ValueError:
        return {**base, **{key: saved[key] for key in SETTING_KEYS if key in saved}}


def set_config(payload: dict) -> dict:
    current = config()
    if "language" in payload and str(payload["language"] or "").strip().lower() not in LANGUAGES:
        raise ValueError("语言只能是中文或 English")
    new = check_settings(payload, settings_of(current))
    if "minutes" in payload:
        db.setting_set("story_minutes", str(new["minutes"]))
    if "budget" in payload:
        db.setting_set("story_budget", str(new["budget"]))
    if "chat_id" in payload:
        db.setting_set("story_chat_id", new["chat_id"])
    if "effort" in payload:
        db.setting_set("story_effort", new["effort"])
    for prefix, (key, _name) in MODEL_PREFIXES.items():
        if any(name in payload for name in (prefix + "_provider_id", prefix + "_model_id", prefix + "_effort")):
            db.setting_set(key, json.dumps({"provider_id": new[prefix + "_provider_id"],
                                            "model_id": new[prefix + "_model_id"],
                                            "effort": new[prefix + "_effort"]}, ensure_ascii=False))
    if "spot_rounds" in payload:
        db.setting_set("story_spot_rounds", str(new["spot_rounds"]))
    if "spots_on" in payload:
        db.setting_set("story_spots_on", "1" if new["spots_on"] else "0")
    if "notes_on" in payload:
        db.setting_set("story_notes_on", "1" if new["notes_on"] else "0")
    if "paint_rounds" in payload:
        db.setting_set("story_paint_rounds", str(new["paint_rounds"]))
    if any(key in payload for key in ("voice", "body_tone", "note_tone")):
        db.setting_set("story_voice", json.dumps({key: new[key] for key in ("voice", "body_tone", "note_tone")},
                                                 ensure_ascii=False))
    if "language" in payload or "context" in payload:
        saved = {
            "language": normalize_language(payload.get("language"), current["language"]),
            "context": normalize_context(payload.get("context"), current["context"]),
        }
        db.setting_set("story_defaults", json.dumps(saved, ensure_ascii=False))
    return config()


def target_length(language: str, minutes: int) -> int:
    """这篇大约多长：中文是字数，英文是词数。"""
    return int(round(PACE[normalize_language(language)] * minutes / 100.0)) * 100


def length_text(language: str, minutes: int) -> str:
    n = target_length(language, minutes)
    return f"约 {n} 字" if normalize_language(language) == "zh" else f"about {n} words"


# ---------------------------------------------------------------- 投稿箱

def _slip_row(row) -> dict:
    item = dict(row)
    try:
        item["context"] = normalize_context(json.loads(item.get("context") or "{}"))
    except json.JSONDecodeError:
        item["context"] = normalize_context({})
    item["pinned"] = bool(item.get("pinned"))
    try:
        item["settings"] = fill_settings(json.loads(item.get("settings") or "{}"))
    except json.JSONDecodeError:
        item["settings"] = fill_settings({})
    try:
        item["plan"] = normalize_plan(json.loads(item.get("plan") or "{}"))
    except (json.JSONDecodeError, ValueError):
        item["plan"] = dict(DEFAULT_PLAN)
    return item


def clean_tags(value) -> list[str]:
    """只认 TAGS 里的，按 TAGS 的顺序，不重复。"""
    picked = {str(item) for item in value} if isinstance(value, list) else set()
    return [key for key, _name in TAGS if key in picked]


def normalize_plan(raw, base: dict | None = None) -> dict:
    """纸条上的「想听哪种、是不是长篇、接哪篇」。给了的几项对过以后换进 base。
    接着讲（continue_id）的时候 serial / nights 不算（跟着那一串）；不是接着讲的时候 final 不算。"""
    out = {**DEFAULT_PLAN, **(base or {})}
    raw = raw if isinstance(raw, dict) else {}
    if "tags" in raw:
        out["tags"] = clean_tags(raw["tags"])
    if "serial" in raw:
        out["serial"] = bool(raw["serial"])
    if "nights" in raw:
        try:
            nights = int(raw["nights"] or 0)
        except (TypeError, ValueError):
            raise ValueError("几夜不是有效数字")
        if nights and not NIGHTS_RANGE[0] <= nights <= NIGHTS_RANGE[1]:
            raise ValueError(f"长篇请定 {NIGHTS_RANGE[0]}–{NIGHTS_RANGE[1]} 夜，或者不定")
        out["nights"] = nights
    if "continue_id" in raw:
        out["continue_id"] = str(raw.get("continue_id") or "").strip()[:64]
    if "final" in raw:
        out["final"] = bool(raw["final"])
    if out["continue_id"]:
        out["serial"], out["nights"] = False, 0
    else:
        out["final"] = False
    if not out["serial"]:
        out["nights"] = 0
    return out


def _check_continue(plan: dict) -> None:
    if plan["continue_id"]:
        base = story_get(plan["continue_id"])
        if not base or base["status"] != "done":
            raise ValueError("要接着讲的那篇不在了，或者还没讲完")


def slip_list(include_used: bool = False) -> list[dict]:
    sql = "SELECT * FROM story_slips"
    if not include_used:
        sql += " WHERE story_id=''"
    sql += " ORDER BY story_id<>'', pinned DESC, made ASC"
    with db.conn() as cx:
        return [_slip_row(r) for r in cx.execute(sql).fetchall()]


def slip_get(slip_id: str) -> dict | None:
    with db.conn() as cx:
        row = cx.execute("SELECT * FROM story_slips WHERE id=?", (slip_id,)).fetchone()
    return _slip_row(row) if row else None


def _clean_text(value) -> str:
    text = str(value or "").replace("\r\n", "\n").strip()
    if len(text) > MAX_SLIP_CHARS:
        raise ValueError(f"纸条最多 {MAX_SLIP_CHARS} 个字")
    return text


def slip_add(payload: dict) -> dict:
    defaults = config()
    text = _clean_text(payload.get("text"))
    if not text:
        raise ValueError("纸条上写点想听什么吧")
    # 新写的一张先照默认那套，纸条上改了的换掉；投进去以后再改默认，它不跟着变。
    settings = check_settings(payload.get("settings"), settings_of(defaults))
    plan = normalize_plan(payload.get("plan"))
    _check_continue(plan)
    with db.conn() as cx:
        count = cx.execute("SELECT COUNT(*) FROM story_slips WHERE story_id=''").fetchone()[0]
        if count >= MAX_SLIPS:
            raise ValueError("投稿箱满了，先删掉几张")
        now = int(time.time())
        slip_id = db.new_id()
        cx.execute(
            "INSERT INTO story_slips (id,text,language,context,pinned,settings,plan,made,updated) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (slip_id, text, normalize_language(payload.get("language"), defaults["language"]),
             json.dumps(normalize_context(payload.get("context"), defaults["context"]), ensure_ascii=False),
             1 if payload.get("pinned") else 0, json.dumps(settings, ensure_ascii=False),
             json.dumps(plan, ensure_ascii=False), now, now))
    return slip_get(slip_id)


def slip_update(slip_id: str, payload: dict) -> dict:
    slip = slip_get(slip_id)
    if not slip:
        raise LookupError("没有这张纸条")
    if slip["story_id"]:
        raise ValueError("这张已经讲过了，改不了")
    text = _clean_text(payload["text"]) if "text" in payload else slip["text"]
    if not text:
        raise ValueError("纸条上写点想听什么吧")
    settings = check_settings(payload.get("settings"), slip["settings"])
    plan = normalize_plan(payload.get("plan"), slip["plan"])
    if "plan" in payload:
        _check_continue(plan)
    with db.conn() as cx:
        cx.execute(
            "UPDATE story_slips SET text=?,language=?,context=?,pinned=?,settings=?,plan=?,updated=? WHERE id=?",
            (text, normalize_language(payload.get("language"), slip["language"]),
             json.dumps(normalize_context(payload.get("context"), slip["context"]), ensure_ascii=False),
             (1 if payload["pinned"] else 0) if "pinned" in payload else int(slip["pinned"]),
             json.dumps(settings, ensure_ascii=False), json.dumps(plan, ensure_ascii=False),
             int(time.time()), slip_id))
    return slip_get(slip_id)


def slip_delete(slip_id: str) -> bool:
    with db.conn() as cx:
        return cx.execute("DELETE FROM story_slips WHERE id=? AND story_id=''", (slip_id,)).rowcount > 0


def next_slip() -> dict | None:
    items = slip_list()
    return items[0] if items else None


# ---------------------------------------------------------------- 故事

def _story_row(row, full: bool = True) -> dict:
    item = dict(row)
    for key in ("context", "report", "settings"):
        try:
            item[key] = json.loads(item.get(key) or "{}")
        except json.JSONDecodeError:
            item[key] = {}
    # 以前讲的那几篇没存自己那套：缺的项跟着现在的默认。
    item["settings"] = fill_settings(item["settings"])
    try:
        item["tags"] = clean_tags(json.loads(item.get("tags") or "[]"))
    except json.JSONDecodeError:
        item["tags"] = []
    item["final"] = bool(item.get("final"))
    item["tags_auto"] = bool(item.get("tags_auto"))
    item.pop("series_notes", None)   # 他自己的长篇笔记不给 Morry 看；要用时 series_notes() 另读
    if not full:
        for key in ("body", "outline"):
            item.pop(key, None)
    else:
        item["spots"] = spot_list(item["id"])
        item["notes"] = note_list(item["id"])
    return item


def _with_series(items: list[dict]) -> list[dict]:
    """长篇的第二夜起，带上这一串叫什么（第一夜那篇的标题）。"""
    roots = {item["series_id"] for item in items if item.get("series_id") and item.get("part", 0) > 1}
    if roots:
        with db.conn() as cx:
            rows = cx.execute(f"SELECT id,title FROM stories WHERE id IN ({','.join('?' for _ in roots)})",
                              list(roots)).fetchall()
        titles = {row["id"]: row["title"] for row in rows}
    else:
        titles = {}
    for item in items:
        item["series_title"] = (titles.get(item.get("series_id") or "", "")
                                if item.get("series_id") and item.get("part", 0) > 1 else "")
    return items


def story_list() -> list[dict]:
    with db.conn() as cx:
        rows = cx.execute("SELECT * FROM stories ORDER BY made DESC").fetchall()
    return _with_series([_story_row(r, full=False) for r in rows])


def story_get(story_id: str) -> dict | None:
    with db.conn() as cx:
        row = cx.execute("SELECT * FROM stories WHERE id=?", (story_id,)).fetchone()
    return _with_series([_story_row(row)])[0] if row else None


def series_notes(story_id: str) -> str:
    with db.conn() as cx:
        row = cx.execute("SELECT series_notes FROM stories WHERE id=?", (story_id,)).fetchone()
    return row["series_notes"] if row else ""


def series_last(story_id: str) -> dict | None:
    """接着讲这一篇时，真正接的是这一串讲完的最后一夜（不分叉）。"""
    base = story_get(story_id)
    if not base:
        return None
    root = base.get("series_id") or base["id"]
    with db.conn() as cx:
        row = cx.execute("SELECT id FROM stories WHERE (series_id=? OR id=?) AND status='done' "
                         "ORDER BY part DESC, made DESC LIMIT 1", (root, root)).fetchone()
    return story_get(row["id"]) if row else None


def serial_of(plan: dict, story_id: str = "") -> dict:
    """照纸条上的 plan 算这一篇在长篇里的位置：series_id、part、nights、final、接的是哪一篇（last）。
    不是长篇也不是接着讲，series_id 空着、part 0。"""
    plan = normalize_plan(plan)
    if plan["continue_id"]:
        last = series_last(plan["continue_id"])
        if not last:
            raise ValueError("要接着讲的那篇不在了，或者还没讲完")
        part = max(1, int(last.get("part") or 1)) + 1
        nights = int(last.get("nights") or 0)
        return {"series_id": last.get("series_id") or last["id"], "part": part, "nights": nights,
                "final": bool(plan["final"] or (nights and part >= nights)), "last": last}
    if plan["serial"]:
        return {"series_id": story_id, "part": 1, "nights": plan["nights"], "final": False, "last": None}
    return {"series_id": "", "part": 0, "nights": 0, "final": False, "last": None}


def serial_for(story: dict) -> dict:
    """已经建好的一篇在长篇里的位置（写的时候、重讲的时候、写留言的时候用），last 是前一夜。"""
    part = int(story.get("part") or 0)
    last = None
    if story.get("series_id") and part > 1:
        with db.conn() as cx:
            row = cx.execute("SELECT id FROM stories WHERE (series_id=? OR id=?) AND part=? AND status='done' "
                             "AND id<>? ORDER BY made DESC LIMIT 1",
                             (story["series_id"], story["series_id"], part - 1, story["id"])).fetchone()
        last = story_get(row["id"]) if row else None
    return {"series_id": story.get("series_id") or "", "part": part, "nights": int(story.get("nights") or 0),
            "final": bool(story.get("final")), "last": last}


def story_active() -> dict | None:
    with db.conn() as cx:
        row = cx.execute("SELECT * FROM stories WHERE status IN ('queued','outlining','writing') "
                         "ORDER BY made DESC LIMIT 1").fetchone()
    return _story_row(row, full=False) if row else None


def story_create(slip: dict | None, language: str, context: dict, settings: dict | int) -> dict:
    """settings：纸条上那套，箱子空了就是默认那套。讲完以后这篇的版头、小物件、留言、朗读都照它。
    只给一个数字就是听多久，其余照默认。纸条上的 plan 定了想听哪种、是不是长篇、接哪篇。"""
    now = int(time.time())
    story_id = db.new_id()
    if not isinstance(settings, dict):
        settings = {**settings_of(config()), "minutes": int(settings)}
    settings = {key: settings[key] for key in SETTING_KEYS}
    plan = normalize_plan((slip or {}).get("plan"))
    serial = serial_of(plan, story_id)
    with db.conn() as cx:
        cx.execute(
            "INSERT INTO stories (id,slip_id,slip_text,language,context,minutes,settings,tags,series_id,part,"
            "nights,final,status,made,updated) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'queued',?,?)",
            (story_id, (slip or {}).get("id", ""), (slip or {}).get("text", ""), normalize_language(language),
             json.dumps(context, ensure_ascii=False), int(settings["minutes"]),
             json.dumps(settings, ensure_ascii=False), json.dumps(plan["tags"]), serial["series_id"],
             serial["part"], serial["nights"], 1 if serial["final"] else 0, now, now))
        last = serial["last"]
        if last and not last.get("series_id"):
            # 原来不是长篇的那篇，第一次接着讲时算作这一串的第一夜。
            cx.execute("UPDATE stories SET series_id=?, part=1 WHERE id=?", (last["id"], last["id"]))
        if slip:
            cx.execute("UPDATE story_slips SET story_id=?, updated=? WHERE id=?", (story_id, now, slip["id"]))
    return story_get(story_id)


STORY_FIELDS = {"title", "synopsis", "outline", "headpiece", "body", "status", "error", "report",
                "art_status", "art_stage", "art_error", "art_note", "art_version", "art_round", "art_rounds",
                "spots_status", "spots_error", "notes_status", "notes_error", "reading_id",
                "note_reading_id", "tags", "series_notes", "tags_auto"}


def story_update(story_id: str, **fields) -> None:
    fields = {k: v for k, v in fields.items() if k in STORY_FIELDS}
    if "report" in fields and not isinstance(fields["report"], str):
        fields["report"] = json.dumps(fields["report"], ensure_ascii=False)
    if "tags" in fields and not isinstance(fields["tags"], str):
        fields["tags"] = json.dumps(clean_tags(fields["tags"]))
    if "series_notes" in fields:
        fields["series_notes"] = str(fields["series_notes"] or "")[:SERIES_NOTES_CHARS]
    if not fields:
        return
    fields["updated"] = int(time.time())
    keys = list(fields)
    with db.conn() as cx:
        cx.execute(f"UPDATE stories SET {','.join(k + '=?' for k in keys)} WHERE id=?",
                   [fields[k] for k in keys] + [story_id])


def story_delete(story_id: str) -> bool:
    """删一篇：用过的那张纸条一起删掉（它已经讲过了，不放回箱子里）。"""
    with db.conn() as cx:
        row = cx.execute("SELECT status,art_status,spots_status,notes_status FROM stories WHERE id=?",
                         (story_id,)).fetchone()
        if not row:
            return False
        if row["status"] in ACTIVE:
            raise ValueError("这篇还在写，写完再删")
        if row["art_status"] == "painting":
            raise ValueError("版头还在画，画完再删")
        if row["spots_status"] in ("picking", "drawing"):
            raise ValueError("小物件还在画，画完再删")
        if row["notes_status"] == "writing":
            raise ValueError("留言还在写，写完再删")
        cx.execute("DELETE FROM story_slips WHERE story_id=?", (story_id,))
        cx.execute("DELETE FROM story_spots WHERE story_id=?", (story_id,))
        cx.execute("DELETE FROM story_notes WHERE story_id=?", (story_id,))
        cx.execute("DELETE FROM story_readings WHERE story_id=?", (story_id,))
        cx.execute("DELETE FROM stories WHERE id=?", (story_id,))
    return True


def story_reset(story_id: str) -> dict:
    """出错的那篇重讲：清掉写了一半的，状态回到排队。"""
    story = story_get(story_id)
    if not story:
        raise LookupError("没有这篇故事")
    if story["status"] in ACTIVE:
        raise ValueError("这篇还在写")
    story_update(story_id, title="", synopsis="", outline="", headpiece="", body="", status="queued",
                 error="", report={}, spots_status="", spots_error="", notes_status="", notes_error="",
                 reading_id="", note_reading_id="", series_notes="",
                 **({"tags": [], "tags_auto": 0} if story["tags_auto"] else {}))
    spots_replace(story_id, [])
    notes_replace(story_id, [])
    with db.conn() as cx:   # 重讲是另一篇字了，原来念的那几份对不上
        cx.execute("DELETE FROM story_readings WHERE story_id=?", (story_id,))
    return story_get(story_id)


# ---------------------------------------------------------------- 朗读

READING_FIELDS = ("voice_id", "voice_name", "model_id", "model_name", "body_tone", "note_tone", "tagger", "known",
                  "kind")


def _pointer(kind: str) -> str:
    """stories 里记着播哪份的那一列：留言是 note_reading_id，正文（和以前没分开的）是 reading_id。"""
    return "note_reading_id" if kind == "note" else "reading_id"


def _reading_row(row) -> dict:
    item = dict(row)
    try:
        item["tagger"] = json.loads(item.get("tagger") or "{}")
    except json.JSONDecodeError:
        item["tagger"] = {}
    item["known"] = bool(item.get("known"))
    return item


def reading_list(story_id: str, kind: str | None = None) -> list[dict]:
    """这篇的几份朗读，旧的在前；kind 给了就只要那一种。"""
    with db.conn() as cx:
        rows = cx.execute("SELECT * FROM story_readings WHERE story_id=? ORDER BY made ASC, rowid ASC",
                          (story_id,)).fetchall()
    items = [_reading_row(r) for r in rows]
    return items if kind is None else [item for item in items if item["kind"] == kind]


def reading_get(story_id: str, reading_id: str) -> dict | None:
    with db.conn() as cx:
        row = cx.execute("SELECT * FROM story_readings WHERE story_id=? AND id=?", (story_id, reading_id)).fetchone()
    return _reading_row(row) if row else None


def reading_add(story_id: str, made: int | None = None, **fields) -> dict:
    """记下一份新的朗读，并且改成播这份（正文的改正文那列，留言的改留言那列）。"""
    reading_id = db.new_id()
    values = {key: fields.get(key, "") for key in READING_FIELDS}
    values["tagger"] = json.dumps(fields.get("tagger") or {}, ensure_ascii=False)
    values["known"] = 1 if fields.get("known", True) else 0
    with db.conn() as cx:
        cx.execute(f"INSERT INTO story_readings (id,story_id,{','.join(READING_FIELDS)},made) "
                   f"VALUES (?,?,{','.join('?' for _ in READING_FIELDS)},?)",
                   [reading_id, story_id] + [values[key] for key in READING_FIELDS] + [made or int(time.time())])
    story_update(story_id, **{_pointer(values["kind"]): reading_id})
    return reading_get(story_id, reading_id)


def reading_set_kind(story_id: str, reading_id: str, kind: str, **fields) -> None:
    """以前正文留言一起的那份拆开时用：改成正文那种，顺手改掉几项（留言的语气挪走了）。"""
    sets = {"kind": kind, **{key: value for key, value in fields.items() if key in READING_FIELDS}}
    with db.conn() as cx:
        cx.execute(f"UPDATE story_readings SET {','.join(f'{key}=?' for key in sets)} WHERE story_id=? AND id=?",
                   list(sets.values()) + [story_id, reading_id])


def reading_delete(story_id: str, reading_id: str) -> bool:
    """删一份；删的是正在播的那份，就改播同一种里最新的另一份（一份都不剩就空着，下次播时再按设置念一份）。"""
    reading = reading_get(story_id, reading_id)
    if not reading:
        return False
    pointer = _pointer(reading["kind"])
    with db.conn() as cx:
        cx.execute("DELETE FROM story_readings WHERE story_id=? AND id=?", (story_id, reading_id))
        row = cx.execute(f"SELECT {pointer} FROM stories WHERE id=?", (story_id,)).fetchone()
    if row and row[pointer] == reading_id:
        rest = reading_list(story_id, reading["kind"])
        story_update(story_id, **{pointer: rest[-1]["id"] if rest else ""})
    return True


def catalog(exclude_id: str = "") -> list[dict]:
    """讲过的故事：标题、一句梗概、语言，新的在前。"""
    with db.conn() as cx:
        rows = cx.execute(
            "SELECT id,title,synopsis,language,made,tags,series_id,part FROM stories WHERE status='done' AND id<>? "
            "ORDER BY made DESC LIMIT ?", (exclude_id, CATALOG_LIMIT)).fetchall()
    return [dict(r) for r in rows]


def art_catalog(exclude_id: str = "") -> list[dict]:
    """前面几篇画过的版头：标题和那句「谁正在对谁做什么」，新的在前。"""
    with db.conn() as cx:
        rows = cx.execute(
            "SELECT title,headpiece FROM stories WHERE art_status='done' AND id<>? AND headpiece<>'' "
            "ORDER BY made DESC LIMIT ?", (exclude_id, ART_CATALOG_LIMIT)).fetchall()
    return [dict(r) for r in rows]


def art_painting() -> dict | None:
    with db.conn() as cx:
        row = cx.execute("SELECT * FROM stories WHERE art_status='painting' ORDER BY updated DESC LIMIT 1").fetchone()
    return _story_row(row, full=False) if row else None


def catalog_text(items: list[dict]) -> str:
    if not items:
        return "(No stories yet — this is the first one.)"
    lines = []
    for item in items:
        day = datetime.fromtimestamp(int(item["made"]), db.CN_TZ).strftime("%Y-%m-%d")
        try:
            kinds = [TAG_NAMES[key] for key in clean_tags(json.loads(item.get("tags") or "[]"))]
        except (json.JSONDecodeError, TypeError):
            kinds = []
        bits = [day, LANGUAGE_NAMES.get(item["language"], item["language"])] + ([", ".join(kinds)] if kinds else [])
        part = f" (serial, part {item['part']})" if item.get("series_id") and item.get("part") else ""
        lines.append(f"- [{' · '.join(bits)}] {item['title'] or '(untitled)'}{part}: {item['synopsis'] or ''}"
                     .rstrip(": "))
    return "\n".join(lines)


# ---------------------------------------------------------------- 上下文预算

def recent_fill(rows: list[dict], room: int) -> tuple[list[dict], int]:
    """「最近聊的」从新往旧塞，塞不下就停。返回（按时间正序留下的，省掉几条）。"""
    kept: list[dict] = []
    for row in reversed(rows):
        cost = row_cost(row)
        if cost > room:
            break
        kept.insert(0, row)
        room -= cost
    return kept, len(rows) - len(kept)


def row_cost(row: dict) -> int:
    return estimate_tokens(str(row.get("content") or "")[:RECENT_LINE_CHARS]) + 8


def plan_budget(budget: int, fixed: dict[str, int], recent_rows: list[dict] | None,
                memory: bool) -> dict:
    """算这篇带得下多少。

    fixed：每块固定大小的 tokens（规矩、目录、口吻、摘要、读书笔记、上一篇）。
    recent_rows：开了「最近聊的」才给，按时间正序。
    返回 {ok, total, budget, parts, recent_kept, recent_dropped, recent_rows, reserve, detail}。
    固定的几块加上留给翻记忆的就超了，ok=False，不硬塞。
    """
    reserve = MEMORY_RESERVE if memory else 0
    used = sum(fixed.values()) + reserve
    parts = dict(fixed)
    if reserve:
        parts["memory"] = reserve
    out = {"ok": True, "budget": budget, "reserve": reserve, "parts": parts,
           "recent_kept": 0, "recent_dropped": 0, "recent_total": 0, "recent_rows": [], "detail": ""}
    if used > budget:
        out.update(ok=False, total=used,
                   detail=f"选的板块已经约 {used} tokens，超过预算 {budget}。少开几块，或者在设置里把预算调大。")
        return out
    if recent_rows is not None:
        kept, dropped = recent_fill(recent_rows, budget - used)
        cost = sum(row_cost(r) for r in kept)
        parts["recent"] = cost
        used += cost
        out.update(recent_kept=len(kept), recent_dropped=dropped, recent_total=len(recent_rows),
                   recent_rows=kept)
    out["total"] = used
    return out


# ---------------------------------------------------------------- 小物件

def spot_text_length(body: str, language: str) -> int:
    """这篇多长：中文数字（不算空白），英文数词。"""
    if normalize_language(language) == "zh":
        return len(re.sub(r"\s", "", body or ""))
    return len(re.findall(r"\S+", body or ""))


def spot_target(body: str, language: str) -> int:
    """这篇画几件：中文约每 800 字、英文约每 400 词一件，1–4 件。"""
    language = normalize_language(language)
    return max(1, min(SPOT_MAX, round(spot_text_length(body, language) / SPOT_UNIT[language])))


def _spot_key(name: str) -> str:
    key = re.sub(r"^(the|a|an)\s+", "", " ".join(str(name).casefold().split()))
    return re.sub(r"[\s\W_]+", "", key)


def pick_spots(body: str, language: str, objects) -> list[dict]:
    """他挑的物件，服务器再查一遍：名字去重；放在它第一次出现的地方（引的那句，找不到就找名字），
    开头那段不放（第一次出现在开头，就放下一次出现的地方），两件之间隔开，最多 spot_target 件。
    返回按出现先后排好的 [{name, quote, look, para, at}]：para 第几个自然段，at 在这段里第几个字。"""
    language = normalize_language(language)
    paras = paragraphs(body)
    starts, total = [], 0
    for para in paras:
        starts.append(total)
        total += len(para) + 1

    def places(needle: str) -> list[tuple[int, int, int, str]]:
        out = []
        for index, para in enumerate(paras):
            hay, pin = (para, needle) if language == "zh" else (para.casefold(), needle.casefold())
            at = hay.find(pin)
            while at >= 0:
                out.append((starts[index] + at, index, at, para[at:at + len(needle)]))
                at = hay.find(pin, at + max(1, len(pin)))
        return out

    candidates: list[dict] = []
    seen: set[str] = set()
    for item in objects if isinstance(objects, list) else []:
        if not isinstance(item, dict):
            continue
        name = " ".join(str(item.get("name") or "").split())[:SPOT_NAME_CHARS]
        quote = " ".join(str(item.get("quote") or "").split())[:SPOT_QUOTE_CHARS]
        look = " ".join(str(item.get("look") or "").split())[:SPOT_LOOK_CHARS]
        key = _spot_key(name)
        if not name or not key or key in seen:
            continue
        hits = sorted(set((places(quote) if quote else []) + places(name)))
        hits = [hit for hit in hits if hit[0] >= SPOT_SKIP[language]]
        if not hits:
            continue
        seen.add(key)
        candidates.append({"name": name, "look": look, "hits": hits})
    candidates.sort(key=lambda spot: spot["hits"][0][0])
    kept: list[dict] = []
    last = -10 ** 9
    for spot in candidates:
        hit = next((h for h in spot["hits"] if h[0] - last >= SPOT_GAP[language]), None)
        if not hit:
            continue
        last = hit[0]
        kept.append({"name": spot["name"], "quote": hit[3], "look": spot["look"], "para": hit[1], "at": hit[2],
                     "offset": hit[0]})
        if len(kept) >= spot_target(body, language):
            break
    kept.sort(key=lambda spot: spot["offset"])
    for spot in kept:
        spot.pop("offset")
    return kept


def _spot_row(row) -> dict:
    item = dict(row)
    item.pop("story_id", None)
    item["index"] = item.pop("idx")
    try:
        item["rows"] = json.loads(item.get("rows") or "[]")
    except json.JSONDecodeError:
        item["rows"] = []
    return item


def spot_list(story_id: str) -> list[dict]:
    with db.conn() as cx:
        rows = cx.execute("SELECT * FROM story_spots WHERE story_id=? ORDER BY idx", (story_id,)).fetchall()
    return [_spot_row(r) for r in rows]


def spot_get(story_id: str, index: int) -> dict | None:
    with db.conn() as cx:
        row = cx.execute("SELECT * FROM story_spots WHERE story_id=? AND idx=?", (story_id, int(index))).fetchone()
    return _spot_row(row) if row else None


def spots_replace(story_id: str, items: list[dict]) -> None:
    """换一整套（重新挑过）：旧的行删掉，新的从 0 起编号。"""
    now = int(time.time())
    with db.conn() as cx:
        cx.execute("DELETE FROM story_spots WHERE story_id=?", (story_id,))
        for index, item in enumerate(items):
            cx.execute("INSERT INTO story_spots (story_id,idx,name,quote,look,para,at,status,updated) "
                       "VALUES (?,?,?,?,?,?,?,'queued',?)",
                       (story_id, index, item["name"], item["quote"], item["look"], int(item["para"]),
                        int(item["at"]), now))


SPOT_FIELDS = {"status", "error", "version", "width", "height", "rows"}


def spot_update(story_id: str, index: int, **fields) -> None:
    fields = {k: v for k, v in fields.items() if k in SPOT_FIELDS}
    if "rows" in fields and not isinstance(fields["rows"], str):
        fields["rows"] = json.dumps(fields["rows"])
    if not fields:
        return
    fields["updated"] = int(time.time())
    keys = list(fields)
    with db.conn() as cx:
        cx.execute(f"UPDATE story_spots SET {','.join(k + '=?' for k in keys)} WHERE story_id=? AND idx=?",
                   [fields[k] for k in keys] + [story_id, int(index)])


def spots_drawing() -> dict | None:
    """正在挑或画小物件的那篇（设置页显示画室忙不忙）。"""
    with db.conn() as cx:
        row = cx.execute("SELECT id,title,spots_status FROM stories WHERE spots_status IN ('picking','drawing') "
                         "LIMIT 1").fetchone()
    return dict(row) if row else None


# ---------------------------------------------------------------- 留言

def note_target(body: str, language: str) -> int:
    language = normalize_language(language)
    return 3 if spot_text_length(body, language) >= NOTE_LONG[language] else 2


def _sentence_end(para: str, start: int, end: int) -> int:
    """引的那几个字从 start 到 end；留言放在这句话说完的地方（句末标点和后面的引号之后）。"""
    for match in SENTENCE_END.finditer(para, start):
        if match.end() >= end:
            return match.end()
    return len(para)


def pick_notes(body: str, language: str, items) -> list[dict]:
    """他交回来的 [{quote, note}]，服务器核一遍：引的话要在正文里（第一段不算），挪到那句话结尾；
    同一处只留一条，两条之间隔开，最多 note_target 条。返回按先后排好的 [{quote, note, para, at}]：
    at 是这段里第几个字后面放星星。"""
    language = normalize_language(language)
    paras = paragraphs(body)
    starts, total = [], 0
    for para in paras:
        starts.append(total)
        total += len(para) + 1
    candidates: list[dict] = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        quote = " ".join(str(item.get("quote") or "").split())[:NOTE_QUOTE_CHARS]
        # 要念出来的：星号里的动作、中括号、零散的星号都去掉。
        note = re.sub(r"\*[^*]*\*|\[[^\]]*\]|[*\[\]]", "", str(item.get("note") or ""))
        note = " ".join(note.split())[:NOTE_CHARS[language]].strip()
        if len(quote) < 2 or not note:
            continue
        for index, para in enumerate(paras[1:], start=1):
            hay, pin = (para, quote) if language == "zh" else (para.casefold(), quote.casefold())
            at = hay.find(pin)
            if at < 0:
                continue
            end = _sentence_end(para, at, at + len(quote))
            candidates.append({"note": note, "para": index, "at": end, "offset": starts[index] + end,
                               "quote": para[max(at, end - NOTE_QUOTE_CHARS):end]})
            break
    candidates.sort(key=lambda item: item["offset"])
    kept: list[dict] = []
    last = -10 ** 9
    for item in candidates:
        if item["offset"] - last < NOTE_GAP[language]:
            continue
        last = item["offset"]
        kept.append(item)
        if len(kept) >= note_target(body, language):
            break
    for item in kept:
        item.pop("offset")
    return kept


def note_list(story_id: str) -> list[dict]:
    with db.conn() as cx:
        rows = cx.execute("SELECT idx,quote,note,para,at FROM story_notes WHERE story_id=? ORDER BY idx",
                          (story_id,)).fetchall()
    return [{"index": r["idx"], "quote": r["quote"], "note": r["note"], "para": r["para"], "at": r["at"]} for r in rows]


def notes_replace(story_id: str, items: list[dict]) -> None:
    now = int(time.time())
    with db.conn() as cx:
        cx.execute("DELETE FROM story_notes WHERE story_id=?", (story_id,))
        for index, item in enumerate(items):
            cx.execute("INSERT INTO story_notes (story_id,idx,quote,note,para,at,updated) VALUES (?,?,?,?,?,?,?)",
                       (story_id, index, item["quote"], item["note"], int(item["para"]), int(item["at"]), now))


def note_cuts(story: dict) -> list[tuple[int, int, int]]:
    """朗读在哪几处停下来念留言：[(第几段, 这段第几个字后面, 第几条留言)]。"""
    return [(int(n["para"]), int(n["at"]), int(n["index"])) for n in story.get("notes") or []]


# ---------------------------------------------------------------- 朗读

def paragraphs(body: str) -> list[str]:
    """正文的自然段，跟网页上一段一个 <p> 的切法一样（下标对得上）。"""
    return [p.strip() for p in re.split(r"\n\s*\n|\n", body or "") if p.strip()]


def audio_layout(body: str, cuts=()) -> list[dict]:
    """把正文切成朗读用的几段：按自然段拼，第一段短一点，每段不超过上限。

    每段带着 parts：[[第几个自然段, 在这段音频文字里从第几个字起, 多长], ...]，
    网页按播放进度估算读到哪个自然段、长按从哪个自然段开始读，都靠它。
    cuts 是留言的位置（note_cuts）：读到那里这一段就结束，段上记着 note（念完这段念第几条留言）。
    """
    stops: dict[int, list[tuple[int, int]]] = {}
    for para_index, at, note in cuts:
        stops.setdefault(int(para_index), []).append((int(at), int(note)))
    pieces: list[tuple[int, str, int | None]] = []
    for index, whole in enumerate(paragraphs(body)):
        segments, begin = [], 0
        for at, note in sorted(stops.get(index, [])):
            if begin < at <= len(whole):
                segments.append((whole[begin:at], note))
                begin = at
        segments.append((whole[begin:], None))
        for para, note in segments:
            para = para.strip()
            while len(para) > AUDIO_CHUNK_CHARS:
                cut = max(para.rfind(mark, 0, AUDIO_CHUNK_CHARS) for mark in ("。", "！", "？", ". ", "! ", "? ", "，", ", "))
                cut = cut + 1 if cut > AUDIO_CHUNK_CHARS // 3 else AUDIO_CHUNK_CHARS
                pieces.append((index, para[:cut].strip(), None))
                para = para[cut:].strip()
            if para:
                pieces.append((index, para, note))
            elif note is not None and pieces:
                pieces[-1] = (pieces[-1][0], pieces[-1][1], note)
    chunks: list[dict] = []
    for index, piece, note in pieces:
        # 正在拼的是第一段，就按短的上限拼。
        limit = AUDIO_FIRST_CHUNK_CHARS if len(chunks) == 1 else AUDIO_CHUNK_CHARS
        if chunks and "note" not in chunks[-1] and len(chunks[-1]["text"]) + 1 + len(piece) <= limit:
            last = chunks[-1]
            last["parts"].append([index, len(last["text"]) + 1, len(piece)])
            last["text"] = last["text"] + "\n" + piece
        else:
            chunks.append({"text": piece, "parts": [[index, 0, len(piece)]]})
        if note is not None:
            chunks[-1]["note"] = note
    return chunks


def audio_chunks(body: str, cuts=()) -> list[str]:
    return [chunk["text"] for chunk in audio_layout(body, cuts)]
