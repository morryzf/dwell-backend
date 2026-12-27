"""版头画室：他写的画画程序在这里跑。

程序是模型写的，所以关在 bubblewrap 的沙盒里：
- 断网（--unshare-all 连网络一起拆开，里面只有一个连不出去的回环）；
- 只看得见系统的 /usr、画画的那套引擎（只读，挂在 /studio）、Python 和 Node，
  和它自己那一个临时文件夹（/job）。Dwell 的数据库、密钥、仓库别的地方都不在里面；
- 限时（到点整组进程杀掉）、限 CPU 秒数、限内存、限写出的文件大小，降低优先级，
  画画的时候聊天照样快。
画出来的图也在沙盒里拆（studio/finish.py），主程序只收三个检查过开头的文件。

画室装没装好由 check() 自己跑一遍沙盒看，缺什么写进 missing，设置页上显示。
装法见 docs/studio.md。
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import resource
import shutil
import signal
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get("DWELL_STUDIO_DIR") or ROOT / "studio" / "impasto").resolve()
FINISH = ROOT / "studio" / "finish.py"
# 小物件：specimen 刻线淡彩（只读挂在 /specimen），出图程序 studio/spot.mjs（挂在 /tools/spot.mjs）。
SPECIMEN = Path(os.environ.get("DWELL_SPECIMEN_DIR") or ROOT / "studio" / "specimen").resolve()
SPOT_RUNNER = ROOT / "studio" / "spot.mjs"
PYTHON = Path(os.environ.get("DWELL_STUDIO_PYTHON") or ROOT / "studio" / ".venv" / "bin" / "python")
WORK = Path(os.environ.get("DWELL_STUDIO_WORK", "./data/studio-work"))
ART_DIR = Path(os.environ.get("DWELL_STORY_ART_DIR", "./data/story-art"))
MEMORY_MB = int(os.environ.get("DWELL_STUDIO_MEMORY_MB", "2560") or 0)
FILE_LIMIT = 256 * 1024 * 1024

# 三稿：外形（K=0 只出轮廓，几秒）、试看（K=1）、成稿（K=1.3：页面上显示用不着 1.6 那么大，
# 1.6 要多八百兆内存）。timeout 是墙上的秒数。
STAGES = {
    "shape": {"K": "0", "timeout": 120, "label": "外形"},
    "proof": {"K": "1", "timeout": 300, "label": "试看稿"},
    "final": {"K": "1.3", "timeout": 420, "label": "成稿"},
}
STAGE_ORDER = ("shape", "proof", "final")
FINISH_TIMEOUT = 90
MAX_SCRIPT_CHARS = 120_000
SCRIPT_HEADER = 'import os, sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, "/studio/oleum")\n'
LOG_TAIL = 3500

# 收回来的三样，大小上限和文件头。
OUTPUTS = {
    "look": ("look.jpg", 4 * 1024 * 1024, (b"\xff\xd8\xff",)),
    "draft": ("draft.jpg", 4 * 1024 * 1024, (b"\xff\xd8\xff",)),
    "art": ("art.webp", 16 * 1024 * 1024, (b"RIFF",)),
}

READ_LINES = 300
READ_LINE_CHARS = 1500
READ_CHARS = 40_000
READ_SUFFIXES = {".py", ".mjs", ".js", ".md", ".c", ".txt", ".json"}
READ_SKIP = {"node_modules", "__pycache__"}

CHECK_TTL = 600
_check_cache: dict = {}


class StudioError(RuntimeError):
    pass


# ---------------------------------------------------------------- 沙盒

def bwrap_path() -> str:
    return os.environ.get("DWELL_STUDIO_BWRAP") or shutil.which("bwrap") or ""


def node_path() -> str:
    return os.environ.get("DWELL_STUDIO_NODE") or shutil.which("node") or ""


CHROME_NAMES = ("chrome-headless-shell", "headless_shell", "chrome")
CHROME_ARGS = "--no-sandbox --disable-dev-shm-usage --no-zygote"


def chrome_path() -> str:
    """无头 Chrome：DWELL_STUDIO_CHROME 指定的，或 studio/chrome 里装的，或系统里的 chromium / google-chrome。"""
    named = os.environ.get("DWELL_STUDIO_CHROME")
    if named:
        return named if os.path.exists(named) else ""
    local = ROOT / "studio" / "chrome"
    if local.is_dir():
        for name in CHROME_NAMES:
            for found in sorted(local.rglob(name)):
                if found.is_file() and os.access(found, os.X_OK):
                    return str(found)
    for name in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable"):
        found = shutil.which(name)
        if found and "/snap/" not in os.path.realpath(found):
            return found
    return ""


def _chrome_binds(chrome: str) -> list[str]:
    """把 Chrome 挂进沙盒。它常是一段 shell 包装（google-chrome 就是），里面写着的那些路径也挂上。"""
    args: list[str] = []
    paths = [Path(chrome)]
    try:
        with open(chrome, "rb") as handle:
            head = handle.read(4096)
        if head.startswith(b"#!"):
            for token in re.findall(r"/[\w.+-]+(?:/[\w.+-]+)+", head.decode("utf-8", "replace")):
                if os.path.isfile(token) and os.access(token, os.X_OK):
                    paths.append(Path(token))
    except OSError:
        pass
    for path in paths:
        real = path.resolve()
        if not _outside_usr(real) or str(path).startswith(("/bin/", "/sbin/", "/lib", "/etc/")):
            continue
        if _outside_usr(real.parent):
            args += ["--ro-bind", str(real.parent), str(real.parent)]
        if path.is_symlink() and _outside_usr(path):
            args += ["--symlink", str(real), str(path)]
    return args


def _outside_usr(path: Path) -> bool:
    try:
        path.relative_to("/usr")
        return False
    except ValueError:
        return True


def sandbox_command(job: Path, argv: list[str]) -> list[str]:
    """一条 bwrap 命令：只读挂系统和引擎，读写只有 job 这一个文件夹，断网，清空环境变量。"""
    bwrap = bwrap_path()
    if not bwrap:
        raise StudioError("没装 bubblewrap")
    args = [bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--cap-drop", "ALL",
            "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for top in ("/bin", "/sbin", "/lib", "/lib32", "/lib64", "/libx32"):
        if os.path.islink(top):
            args += ["--symlink", os.readlink(top), top]
        elif os.path.isdir(top):
            args += ["--ro-bind", top, top]
    for item in ("/etc/ld.so.cache", "/etc/ld.so.conf", "/etc/ld.so.conf.d", "/etc/alternatives",
                 "/etc/fonts", "/etc/localtime"):
        args += ["--ro-bind-try", item, item]
    extra: list[Path] = []
    venv = PYTHON.parent.parent
    if (venv / "pyvenv.cfg").exists():
        extra.append(venv.resolve())
    real_python = PYTHON.resolve()
    extra.append(real_python.parent.parent)
    path_dirs = [str(PYTHON.parent)]
    node = node_path()
    if node:
        real_node = Path(node).resolve()
        extra.append(real_node.parent.parent)
        path_dirs += [str(Path(node).parent), str(real_node.parent)]
    seen: set[str] = set()
    for folder in extra:
        if not _outside_usr(folder) or str(folder) in seen or str(folder) == "/":
            continue
        seen.add(str(folder))
        args += ["--ro-bind", str(folder), str(folder)]
    if (venv / "pyvenv.cfg").exists() and str(venv) != str(venv.resolve()):
        args += ["--symlink", str(venv.resolve()), str(venv)]
    path_dirs += ["/usr/local/bin", "/usr/bin", "/bin"]
    chrome = chrome_path()
    if chrome:
        args += _chrome_binds(chrome)
    args += ["--ro-bind", str(ENGINE), "/studio", "--ro-bind", str(FINISH), "/tools/finish.py",
             "--ro-bind-try", str(SPECIMEN), "/specimen", "--ro-bind-try", str(SPOT_RUNNER), "/tools/spot.mjs",
             "--bind", str(job), "/job", "--chdir", "/job", "--clearenv",
             "--setenv", "HOME", "/job", "--setenv", "PATH", ":".join(dict.fromkeys(path_dirs)),
             "--setenv", "LANG", "C.UTF-8", "--setenv", "MPLCONFIGDIR", "/tmp",
             "--setenv", "PYTHONDONTWRITEBYTECODE", "1", "--setenv", "OMP_NUM_THREADS", "2"]
    if chrome:     # --clearenv 之后才设，不然会被清掉
        args += ["--setenv", "CHROME_BIN", chrome, "--setenv", "IMPASTO_CHROME_ARGS", CHROME_ARGS]
    args.append("--")
    return args + argv


def _limits(cpu_seconds: int):
    def apply() -> None:
        os.nice(10)
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        if MEMORY_MB > 0:
            limit = MEMORY_MB * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_DATA, (limit, limit))
    return apply


def _tail(path: Path, size: int = LOG_TAIL) -> str:
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            end = handle.tell()
            handle.seek(max(0, end - size))
            return handle.read().decode("utf-8", "replace").strip()
    except OSError:
        return ""


async def _sandboxed(job: Path, argv: list[str], timeout: int, log_name: str) -> dict:
    """在沙盒里跑一条命令。返回 {code, timed_out, seconds, log}。"""
    command = sandbox_command(job, argv)
    log_path = job.parent / f"{job.name}-{log_name}.log"
    started = time.monotonic()
    with open(log_path, "wb") as log:
        process = await asyncio.create_subprocess_exec(
            *command, stdin=asyncio.subprocess.DEVNULL, stdout=log, stderr=asyncio.subprocess.STDOUT,
            preexec_fn=_limits(timeout * 2 + 30), start_new_session=True)
        timed_out = False
        try:
            await asyncio.wait_for(process.wait(), timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            timed_out = isinstance(exc, asyncio.TimeoutError)
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()
            if not timed_out:
                raise
    result = {"code": process.returncode, "timed_out": timed_out,
              "seconds": round(time.monotonic() - started, 1), "log": _tail(log_path)}
    log_path.unlink(missing_ok=True)
    return result


# ---------------------------------------------------------------- 装没装好

async def check(force: bool = False) -> dict:
    """画室能不能用。缺的东西用中文写进 missing；fast 是有没有编好的 C 滤镜（没有也能画，慢些）。"""
    now = time.monotonic()
    if not force and _check_cache and _check_cache["until"] > now:
        return _check_cache["result"]
    missing: list[str] = []
    fast = False
    if not bwrap_path():
        missing.append("没装 bubblewrap（隔离用的沙盒）")
    if not (ENGINE / "oleum" / "minutiae.py").exists():
        missing.append("仓库里没有 studio/impasto 画画引擎")
    if not PYTHON.exists():
        missing.append("没有画室的 Python（studio/.venv）")
    if not node_path():
        missing.append("没装 Node")
    if not chrome_path():
        missing.append("没有无头 Chrome")
    if not (ENGINE / "pen" / "node_modules" / "sharp").exists():
        missing.append("studio/impasto/pen 里还没装 sharp（npm install）")
    if not missing:
        WORK.mkdir(parents=True, exist_ok=True)
        job = Path(tempfile.mkdtemp(prefix="check-", dir=WORK))
        try:
            run = await _sandboxed(job, [str(PYTHON), "-I", "/tools/finish.py", "--check"], 90, "check")
            report = None
            for line in reversed(run["log"].splitlines()):
                try:
                    report = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue
            if run["code"] != 0 or not isinstance(report, dict):
                missing.append("沙盒起不来：" + (run["log"][-300:] or f"退出码 {run['code']}"))
            else:
                missing += [f"沙盒里缺 {item}" for item in report.get("missing") or []]
                if report.get("network"):
                    missing.append("沙盒里还连得上网，不能用")
                fast = bool(report.get("fast"))
        except (OSError, StudioError) as exc:
            missing.append(f"沙盒起不来：{exc}")
        finally:
            shutil.rmtree(job, ignore_errors=True)
    spots = not missing and (SPECIMEN / "lib" / "index.mjs").exists() and SPOT_RUNNER.exists()
    result = {"ready": not missing, "missing": missing, "fast": fast, "spots": bool(spots)}
    _check_cache.update(result=result, until=now + (CHECK_TTL if not missing else 30))
    return result


# ---------------------------------------------------------------- 画

def new_job(story_id: str) -> Path:
    WORK.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=f"{re.sub(r'[^0-9a-zA-Z]', '', story_id)[:24]}-", dir=WORK))


def drop_job(job: Path) -> None:
    shutil.rmtree(job, ignore_errors=True)


def _collect(out: Path, names: tuple[str, ...]) -> dict:
    found = {}
    for key in names:
        filename, limit, heads = OUTPUTS[key]
        path = out / filename
        if path.is_symlink() or not path.is_file():
            continue
        if path.stat().st_size > limit:
            raise StudioError(f"{filename} 太大了")
        data = path.read_bytes()
        if not data.startswith(heads):
            raise StudioError(f"{filename} 不是图")
        if key == "art" and data[8:12] != b"WEBP":
            raise StudioError(f"{filename} 不是 webp")
        found[key] = data
    return found


async def paint(job: Path, script: str, stage: str) -> dict:
    """跑一稿。返回 {ok, seconds, log, look, draft, art}；ok 为 False 时 log 是给他看的出错信息。"""
    spec = STAGES[stage]
    if len(script) > MAX_SCRIPT_CHARS:
        return {"ok": False, "seconds": 0, "log": f"程序太长了（{len(script)} 字符，上限 {MAX_SCRIPT_CHARS}）"}
    out = job / "out"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    (job / "scene.py").write_text(SCRIPT_HEADER + script, encoding="utf-8")
    run = await _sandboxed(job, [str(PYTHON), "-I", "/job/scene.py", "/job/out/p", spec["K"]],
                           spec["timeout"], stage)
    if run["timed_out"]:
        return {"ok": False, "seconds": run["seconds"],
                "log": f"{spec['label']}超过 {spec['timeout']} 秒还没画完，被停下了。笔数少一些。\n" + run["log"][-1500:]}
    if run["code"] != 0:
        return {"ok": False, "seconds": run["seconds"], "log": run["log"] or f"退出码 {run['code']}"}
    done = await _sandboxed(job, [str(PYTHON), "-I", "/tools/finish.py", stage], FINISH_TIMEOUT, "finish")
    if done["code"] != 0:
        return {"ok": False, "seconds": run["seconds"], "log": done["log"] or "收尾没跑完"}
    try:
        files = _collect(out, ("look", "draft", "art"))
    except StudioError as exc:
        return {"ok": False, "seconds": run["seconds"], "log": str(exc)}
    if "look" not in files or "draft" not in files or (stage != "shape" and "art" not in files):
        return {"ok": False, "seconds": run["seconds"], "log": "收尾没出图"}
    return {"ok": True, "seconds": run["seconds"], "log": run["log"][-600:], **files}


# ---------------------------------------------------------------- 存图

def art_path(story_id: str, draft: bool = False) -> Path:
    safe = re.sub(r"[^0-9a-zA-Z]", "", story_id)[:32]
    return ART_DIR / (f"{safe}-draft.jpg" if draft else f"{safe}.webp")


def save_art(story_id: str, data: bytes, draft: bool = False) -> None:
    ART_DIR.mkdir(parents=True, exist_ok=True)
    path = art_path(story_id, draft)
    temp = path.with_suffix(path.suffix + ".part")
    temp.write_bytes(data)
    os.replace(temp, path)


def look_path(story_id: str) -> Path:
    """成稿缩小在纸色上的那张（沙盒里拆出来的 JPEG）：继续修改时给他看现在这张。"""
    return art_path(story_id).with_name(art_path(story_id).stem + "-look.jpg")


def save_look(story_id: str, data: bytes) -> None:
    ART_DIR.mkdir(parents=True, exist_ok=True)
    temp = look_path(story_id).with_suffix(".part")
    temp.write_bytes(data)
    os.replace(temp, look_path(story_id))


def load_look(story_id: str) -> bytes:
    try:
        return look_path(story_id).read_bytes()
    except OSError:
        return b""


def save_script(story_id: str, script: str) -> None:
    """留着画这张的程序：以后想「一笔一笔画出来」回放，或者看看哪里画坏了。"""
    ART_DIR.mkdir(parents=True, exist_ok=True)
    art_path(story_id).with_suffix(".py").write_text(SCRIPT_HEADER + script, encoding="utf-8")


def load_script(story_id: str) -> str:
    """成稿（或最后一张试看稿）的程序，去掉开头那几行；没有就是空的。"""
    try:
        text = art_path(story_id).with_suffix(".py").read_text(encoding="utf-8")
    except OSError:
        return ""
    return text[len(SCRIPT_HEADER):] if text.startswith(SCRIPT_HEADER) else text


def drop_art(story_id: str) -> None:
    for draft in (False, True):
        art_path(story_id, draft).unlink(missing_ok=True)
    art_path(story_id).with_suffix(".py").unlink(missing_ok=True)
    look_path(story_id).unlink(missing_ok=True)


# ---------------------------------------------------------------- 小物件

SPOT_TIMEOUT = 60
MAX_PIECE_CHARS = 60_000
SPOT_OUTPUTS = {
    "day": ("day.png", 3 * 1024 * 1024, b"\x89PNG\r\n\x1a\n"),
    "night": ("night.png", 3 * 1024 * 1024, b"\x89PNG\r\n\x1a\n"),
    "look": ("look.jpg", 3 * 1024 * 1024, b"\xff\xd8\xff"),
}
SPOT_ROWS = 48


def _spot_meta(out: Path) -> dict:
    """沙盒写的 meta.json：宽高和每行的左右边。不信它，一项项查过再收。"""
    path = out / "meta.json"
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 * 1024:
        raise StudioError("没有 meta.json")
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise StudioError("meta.json 读不出来") from None
    width, height, rows = meta.get("width"), meta.get("height"), meta.get("rows")
    if not all(isinstance(v, int) and 24 <= v <= 2000 for v in (width, height)):
        raise StudioError("meta.json 的宽高不对")
    if not isinstance(rows, list) or len(rows) != SPOT_ROWS:
        raise StudioError("meta.json 的外形不对")
    clean: list = []
    for row in rows:
        if row is None:
            clean.append(None)
            continue
        if (not isinstance(row, list) or len(row) != 2
                or not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in row) or row[0] > row[1]):
            raise StudioError("meta.json 的外形不对")
        clean.append([round(float(row[0]), 3), round(float(row[1]), 3)])
    return {"width": width, "height": height, "rows": clean}


async def draw_spot(job: Path, piece: str) -> dict:
    """跑一件小物件的画稿。返回 {ok, seconds, log, day, night, look, meta}；ok 为 False 时 log 是给他看的出错信息。"""
    if len(piece) > MAX_PIECE_CHARS:
        return {"ok": False, "seconds": 0, "log": f"画稿太长了（{len(piece)} 字符，上限 {MAX_PIECE_CHARS}）"}
    out = job / "out"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    (job / "piece.mjs").write_text(piece, encoding="utf-8")
    node = node_path()
    if not node:
        return {"ok": False, "seconds": 0, "log": "没装 Node"}
    run = await _sandboxed(job, [node, "/tools/spot.mjs", "/job/piece.mjs", "/job/out"], SPOT_TIMEOUT, "spot")
    if run["timed_out"]:
        return {"ok": False, "seconds": run["seconds"],
                "log": f"超过 {SPOT_TIMEOUT} 秒还没画完，被停下了。线和点少一些。\n" + run["log"][-1500:]}
    if run["code"] != 0:
        return {"ok": False, "seconds": run["seconds"], "log": run["log"] or f"退出码 {run['code']}"}
    found: dict = {}
    try:
        for key, (filename, limit, head) in SPOT_OUTPUTS.items():
            path = out / filename
            if path.is_symlink() or not path.is_file():
                raise StudioError(f"没出 {filename}")
            if path.stat().st_size > limit:
                raise StudioError(f"{filename} 太大了")
            data = path.read_bytes()
            if not data.startswith(head):
                raise StudioError(f"{filename} 不是图")
            found[key] = data
        found["meta"] = _spot_meta(out)
    except StudioError as exc:
        return {"ok": False, "seconds": run["seconds"], "log": str(exc)}
    return {"ok": True, "seconds": run["seconds"], "log": run["log"][-600:], **found}


def spot_path(story_id: str, index: int, kind: str) -> Path:
    """kind：day / night（透明 PNG）、look（给他看的 JPEG）、piece（画稿）。"""
    safe = re.sub(r"[^0-9a-zA-Z]", "", story_id)[:32]
    suffix = {"day": "-day.png", "night": "-night.png", "look": "-look.jpg", "piece": ".mjs"}[kind]
    return ART_DIR / f"{safe}-spot{int(index)}{suffix}"


def save_spot(story_id: str, index: int, result: dict, piece: str) -> None:
    ART_DIR.mkdir(parents=True, exist_ok=True)
    for kind in ("day", "night", "look"):
        path = spot_path(story_id, index, kind)
        temp = path.with_name(path.name + ".part")
        temp.write_bytes(result[kind])
        os.replace(temp, path)
    spot_path(story_id, index, "piece").write_text(piece, encoding="utf-8")


def load_spot(story_id: str, index: int, kind: str) -> bytes:
    try:
        return spot_path(story_id, index, kind).read_bytes()
    except OSError:
        return b""


def drop_spots(story_id: str) -> None:
    safe = re.sub(r"[^0-9a-zA-Z]", "", story_id)[:32]
    if not safe or not ART_DIR.is_dir():
        return
    for path in ART_DIR.glob(f"{safe}-spot*"):
        if re.fullmatch(rf"{safe}-spot\d+(-day\.png|-night\.png|-look\.jpg|\.mjs)(\.part)?", path.name):
            path.unlink(missing_ok=True)


_PIECE_FENCE = re.compile(r"```[ \t]*(?:javascript|js|mjs|jsx)?[ \t]*\n(.*?)```", re.S)


def parse_piece(text: str) -> tuple[str, str]:
    """从他的回复里拿出画稿（最后一个 js 代码块）和代码块后面的话。"""
    text = str(text or "")
    matches = list(_PIECE_FENCE.finditer(text))
    if not matches:
        return "", ""
    last = matches[-1]
    return last.group(1).strip("\n"), text[last.end():].strip()[:600]


# ---------------------------------------------------------------- 他看引擎

def read_engine(path: str = "", offset: int = 1, limit: int = READ_LINES, specimen: bool = False) -> str:
    """读引擎里的文件，或列一个文件夹。只在 studio/impasto（specimen：studio/specimen）里面，只读文字。"""
    rel = str(path or "").strip().replace("\\", "/")
    prefixes = ("/specimen/", "studio/specimen/", "specimen/") if specimen else ("/studio/", "studio/impasto/", "impasto/")
    for prefix in prefixes:
        if rel.startswith(prefix):
            rel = rel[len(prefix):]
    rel = rel.lstrip("/")
    root = SPECIMEN if specimen else ENGINE
    target = (root / rel).resolve() if rel else root
    try:
        parts = target.relative_to(root).parts
    except ValueError:
        raise ValueError("只能读画画引擎里的文件") from None
    if any(part in READ_SKIP or part.startswith(".") for part in parts):
        raise ValueError("这个不能读")
    if target.is_dir():
        lines = []
        for item in sorted(target.iterdir()):
            if item.name in READ_SKIP or item.name.startswith(".") or item.suffix == ".so":
                continue
            if item.is_dir():
                lines.append(f"{item.name}/")
            else:
                lines.append(f"{item.name}  ({item.stat().st_size} bytes)")
        return f"{'/'.join(parts) or '.'}:\n" + "\n".join(lines)
    if not target.is_file():
        raise ValueError(f"没有 {rel}")
    if target.suffix not in READ_SUFFIXES:
        raise ValueError("只能读文字文件")
    if target.name == "claves.json":
        return "claves.json is data (key outlines used by res.py's key shapes), not worth reading; use res.py's functions."
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    try:
        start = max(1, int(offset or 1))
        count = max(1, min(READ_LINES, int(limit or READ_LINES)))
    except (TypeError, ValueError):
        raise ValueError("offset 和 limit 要是整数") from None
    out: list[str] = []
    used = 0
    last = start - 1
    for number in range(start, min(len(lines), start - 1 + count) + 1):
        text = lines[number - 1]
        if len(text) > READ_LINE_CHARS:
            text = text[:READ_LINE_CHARS] + f" …[line cut, {len(lines[number - 1])} chars]"
        if used + len(text) > READ_CHARS and out:
            break
        out.append(f"{number:>5}  {text}")
        used += len(text) + 8
        last = number
    footer = f"\n({'/'.join(parts)}: lines {start}–{last} of {len(lines)}"
    footer += f"; pass offset={last + 1} for more)" if last < len(lines) else ")"
    return "\n".join(out) + footer


# ---------------------------------------------------------------- 他的回信

_FENCE = re.compile(r"```[ \t]*(?:python|py|python3)?[ \t]*\n(.*?)```", re.S)


def parse_reply(text: str) -> tuple[str, str]:
    """从他的回复里拿出程序（最后一个 python 代码块）和代码块后面写给她的话。"""
    text = str(text or "")
    matches = list(_FENCE.finditer(text))
    if not matches:
        stripped = text.strip()
        if "def build" in stripped and "```" not in stripped:
            return stripped, ""
        return "", ""
    last = matches[-1]
    script = last.group(1).strip("\n")
    note = text[last.end():].strip()
    return script, note[:600]
