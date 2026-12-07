# ledger.py — 批次台账（本地 SQLite 索引）
"""1.26.0 数据管理层（1.26.2 增加验收员列表与记录名查询支持）。

设计原则：
- 只读扫描共享盘，绝不创建/改名/移动/删除源数据；
- 本地 SQLite 只是索引/缓存，可随时重建；
- 验收事实仍以共享盘 `_质检记录/<验收员>/*_验收记录.csv` 为准；
- 批次 = 编号文件夹向上回溯、跳过「合格数据 / Evidence / 质检记录 / 不合格」
  后的那一层目录。因此 02 的批次是编号的父目录，03 的批次是
  `新标_..._合格数据_N组` 的父目录。
"""
import os
import re
import csv
import json
import time
import sqlite3
import datetime
import logging

from utils import BASE_DIR, IMAGE_EXTENSIONS
import identity

# === 📍 本地索引 ===
CONFIG_DIR = os.path.join(BASE_DIR, "config")
LEDGER_DB = os.path.join(CONFIG_DIR, "ledger.db")
PROJECTS_CONFIG = os.path.join(CONFIG_DIR, "projects.json")

# === ⚙️ 共享盘默认位置 ===
DEFAULT_SOURCE_ROOT = r"\\10.10.111.227\美学\lizhiru\库\卢岳-混编项目-11月\02-待验数据"
DEFAULT_DELIVERY_ROOT = r"\\10.10.111.227\美学\lizhiru\库\卢岳-混编项目-11月\03-申请终验"

# 记录解析逻辑版本：升级后强制重读一次 CSV，避免旧的验收员推断结果残留。
RECORDS_PARSER_VERSION = "3"

FINAL_RESULTS = {"合格", "修改后合格", "不合格"}
STATUS_PENDING = "未验收"
STATUS_DOING = "初验中"
STATUS_DONE = "已验收"

DEFAULT_PROJECTS = {
    "version": 1,
    "source_root": DEFAULT_SOURCE_ROOT,
    "delivery_root": DEFAULT_DELIVERY_ROOT,
    "projects": [
        {"name": "人物景", "enabled": True},
        {"name": "虚拟穿衣", "enabled": True},
        {"name": "产品背景替换", "enabled": False},
    ],
}

# === 🧩 目录识别 ===
_ID_RE = re.compile(r"^\d{6,}$")
_QUALIFIED_RE = re.compile(r"合格数据")
_EVIDENCE_RE = re.compile(r"^_00_Evidence", re.IGNORECASE)
_AUX_NAMES = {"_质检记录", "不合格", "待定", "未检", "_待终验", "待终验"}


def is_id_name(name):
    return bool(_ID_RE.fullmatch(name or ""))


def is_qualified_dir(name):
    """导出的合格数据文件夹，不能当批次。"""
    return bool(_QUALIFIED_RE.search(name or ""))


def is_aux_dir(name):
    name = name or ""
    return name in _AUX_NAMES or is_qualified_dir(name) or bool(_EVIDENCE_RE.match(name))


def _has_image(path):
    try:
        with os.scandir(path) as it:
            for entry in it:
                if entry.is_file() and entry.name.lower().endswith(IMAGE_EXTENSIONS):
                    return True
    except OSError:
        return False
    return False


# === 🗂️ 项目配置 ===
def load_projects_config():
    if os.path.exists(PROJECTS_CONFIG):
        try:
            with open(PROJECTS_CONFIG, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("projects"), list):
                return _normalize_projects(data)
        except Exception:
            logging.warning("项目配置读取失败，使用默认配置: %s", PROJECTS_CONFIG, exc_info=True)
    return _normalize_projects(dict(DEFAULT_PROJECTS))


def _normalize_projects(data):
    source_root = (data.get("source_root") or DEFAULT_SOURCE_ROOT).strip()
    delivery_root = (data.get("delivery_root") or DEFAULT_DELIVERY_ROOT).strip()
    projects = []
    for item in data.get("projects", []):
        if isinstance(item, str):
            item = {"name": item, "enabled": True}
        name = (item.get("name") or "").strip()
        if not name:
            continue
        projects.append({
            "name": name,
            "enabled": bool(item.get("enabled", True)),
            "source_dir": (item.get("source_dir") or name).strip(),
            "delivery_dir": (item.get("delivery_dir") or name).strip(),
        })
    return {
        "version": 1,
        "source_root": source_root,
        "delivery_root": delivery_root,
        "projects": projects,
    }


def save_projects_config(config):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(PROJECTS_CONFIG, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        logging.warning("项目配置保存失败: %s", PROJECTS_CONFIG, exc_info=True)
        return False


def enabled_projects(config=None):
    config = config or load_projects_config()
    return [p for p in config.get("projects", []) if p.get("enabled")]


def project_root(config, project_name, side):
    """返回某项目在 02/03 下的根目录。side: '02' / '03'。"""
    root = config.get("source_root") if side == "02" else config.get("delivery_root")
    for p in config.get("projects", []):
        if p.get("name") == project_name:
            sub = p.get("source_dir") if side == "02" else p.get("delivery_dir")
            return os.path.join(root or "", sub or project_name)
    return os.path.join(root or "", project_name)


# === 🗄️ SQLite ===
def _connect():
    os.makedirs(CONFIG_DIR, exist_ok=True)
    conn = sqlite3.connect(LEDGER_DB, timeout=20)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
    except Exception:
        pass
    _ensure_schema(conn)
    return conn


def _ensure_schema(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS meta (
        key TEXT PRIMARY KEY,
        value TEXT
    );
    CREATE TABLE IF NOT EXISTS batches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        project TEXT NOT NULL,
        side TEXT NOT NULL,
        path TEXT NOT NULL UNIQUE,
        rel_path TEXT,
        name TEXT,
        submitter TEXT,
        category TEXT,
        total INTEGER DEFAULT 0,
        done INTEGER DEFAULT 0,
        status TEXT DEFAULT '未验收',
        verifiers TEXT DEFAULT '',
        mtime REAL DEFAULT 0,
        records_sig TEXT DEFAULT '',
        scanned_at TEXT,
        missing INTEGER DEFAULT 0,
        linked_batch_id INTEGER,
        confirmed INTEGER NOT NULL DEFAULT 1,
        confirmed_at TEXT DEFAULT '',
        confirmed_by TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS items (
        batch_id INTEGER NOT NULL,
        image_id TEXT NOT NULL,
        folder TEXT,
        user_name TEXT,
        result TEXT,
        verifier TEXT,
        note TEXT,
        checked_at TEXT,
        record_path TEXT,
        PRIMARY KEY (batch_id, image_id)
    );
    CREATE TABLE IF NOT EXISTS excluded_items (
        batch_id INTEGER NOT NULL,
        image_id TEXT NOT NULL,
        PRIMARY KEY (batch_id, image_id)
    );
    CREATE TABLE IF NOT EXISTS records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        batch_id INTEGER NOT NULL,
        image_id TEXT NOT NULL,
        verifier TEXT,
        verifier_dir TEXT,
        result TEXT,
        l1 TEXT,
        l2 TEXT,
        l3 TEXT,
        l4 TEXT,
        category_path TEXT,
        note TEXT,
        tags TEXT,
        screenshots TEXT,
        checked_at TEXT,
        record_path TEXT,
        UNIQUE (batch_id, image_id, verifier_dir)
    );
    CREATE INDEX IF NOT EXISTS idx_batches_project ON batches(project, side, status);
    CREATE INDEX IF NOT EXISTS idx_items_image ON items(image_id);
    CREATE INDEX IF NOT EXISTS idx_records_image ON records(image_id);
    CREATE INDEX IF NOT EXISTS idx_records_batch ON records(batch_id);
    """)
    # 1.27.0 待确认收件箱：老库补列，已有批次默认视为已确认。
    cols = {row[1] for row in conn.execute("PRAGMA table_info(batches)")}
    for col, ddl in (
        ("confirmed", "INTEGER NOT NULL DEFAULT 1"),
        ("confirmed_at", "TEXT DEFAULT ''"),
        ("confirmed_by", "TEXT DEFAULT ''"),
    ):
        if col not in cols:
            conn.execute(f"ALTER TABLE batches ADD COLUMN {col} {ddl}")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_batches_confirmed ON batches(confirmed, missing)")
    conn.commit()


# === 🔎 批次发现 ===
def discover_batch_dirs(root, side, max_depth=None):
    """遍历项目根目录，返回批次目录列表。

    批次判定：目录的直接子目录里存在编号文件夹；
    或（03）存在「合格数据」文件夹。找到后不再向下遍历。
    """
    found = []
    if not root or not os.path.isdir(root):
        return found
    stack = [(root, 0)]
    while stack:
        cur, depth = stack.pop()
        try:
            with os.scandir(cur) as it:
                subdirs = [e for e in it if e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        id_children = [e for e in subdirs if is_id_name(e.name) and _has_image(e.path)]
        qualified_children = [e for e in subdirs if is_qualified_dir(e.name)]
        if id_children or (side == "03" and qualified_children):
            found.append(cur)
            continue
        if max_depth is not None and depth >= max_depth:
            continue
        for entry in subdirs:
            if is_aux_dir(entry.name):
                # 03 需要进入合格数据文件夹继续找编号；但批次判定已在上一层完成，
                # 这里只在没有识别出批次时兜底进入。
                if side == "03" and is_qualified_dir(entry.name):
                    stack.append((entry.path, depth + 1))
                continue
            stack.append((entry.path, depth + 1))
    return found


def _split_scope(rel_path):
    """从相对路径推断 (类目, 提交方)。

    示例：
      河南铸星提交/1124/11月24日提交2-...  -> 提交方=河南铸星提交, 类目=''
      类目一_1人物+1服饰/同证提交/1124/...  -> 类目=类目一_..., 提交方=同证提交
    """
    parts = [p for p in (rel_path or "").split(os.sep) if p]
    if not parts:
        return "", ""
    first = parts[0]
    if first.startswith("类目") or ("类目" in first and "_" in first):
        category = first
        submitter = parts[1] if len(parts) > 1 else ""
        return category, submitter
    return "", first


def _list_batch_items(batch_path, side):
    """读取批次下的编号文件夹和验收记录目录。"""
    items = {}
    records_dir = None
    try:
        entries = list(os.scandir(batch_path))
    except OSError:
        return [], None
    for entry in entries:
        if not entry.is_dir(follow_symlinks=False):
            continue
        if entry.name == "_质检记录":
            records_dir = entry.path
            continue
        if is_qualified_dir(entry.name):
            if side != "03":
                continue
            # 03 的编号在合格数据文件夹里
            try:
                for sub in os.scandir(entry.path):
                    if sub.is_dir(follow_symlinks=False) and is_id_name(sub.name):
                        items.setdefault(sub.name, sub.path)
            except OSError:
                pass
            continue
        if is_id_name(entry.name):
            items.setdefault(entry.name, entry.path)
    return [(iid, path) for iid, path in sorted(items.items())], records_dir


# === 📄 验收记录解析 ===
def _read_csv_rows(path):
    for enc in ("utf-8-sig", "gbk"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                yield list(csv.DictReader(f))
            return
        except UnicodeDecodeError:
            continue
        except OSError:
            return
        except Exception:
            return


# 验收员目录名里常见的“非姓名”片段：批次量词、任务词、类目词。
_BAD_NAME_WORDS = (
    "组", "张", "条", "个", "份", "套", "数据", "提交", "分割", "图", "服饰",
    "人物", "动作", "表情", "虚拟", "河南", "新标", "返修", "试产", "终验",
    "验收", "回访",
)
# 姓名后面可能直接跟这些词，用来识别“姓名+任务描述”的目录名。
_NAME_START_WORDS = (
    "三图", "河南", "虚拟", "同证", "新标", "提交", "返修", "试产", "终验",
    "验收", "回访", "数据",
)
_NAME_START_RE = re.compile(
    r"^([\u4e00-\u9fff]{2,4})(?=" + "|".join(_NAME_START_WORDS)
    + r"|\d|$|[\s_\-—–－])"
)


def _looks_like_name(text):
    """只接受 2-4 个纯汉字，且不含批次/任务/类目词。"""
    text = (text or "").strip()
    if not (2 <= len(text) <= 4):
        return False
    if not re.fullmatch(r"[\u4e00-\u9fff]+", text):
        return False
    return not any(word in text for word in _BAD_NAME_WORDS)


def derive_verifier_name(folder, batch_name=""):
    """从 `_质检记录/<目录>` 推断验收员姓名。

    旧目录常见两种写法：
      `11月24日提交2-... 朱代`  -> 取末尾姓名
      `王少雄11月18日提交3-...`  -> 取开头姓名

    无法可靠识别时返回「未署名」，避免把「25组」「91组」这类批次片段
    当成验收员写进统计。
    """
    s = (folder or "").strip()
    if not s:
        return "未署名"
    # 有名单时只认名单里的姓名，不再按位置猜，避免把批次片段当成验收员。
    roster = identity.roster_names()
    if roster:
        hit = identity.match_name_in_text(s, roster)
        return hit or "未署名"
    batch_name = (batch_name or "").strip()
    if batch_name:
        if s.startswith(batch_name):
            rest = s[len(batch_name):].strip(" _-—–－")
            if _looks_like_name(rest):
                return rest
        if s.endswith(batch_name):
            rest = s[:-len(batch_name)].strip(" _-—–－")
            if _looks_like_name(rest):
                return rest
    parts = [p for p in re.split(r"[\s_\-—–－]+", s) if p]
    if len(parts) > 1 and _looks_like_name(parts[-1]):
        return parts[-1]
    tail = s.split()[-1] if s.split() else ""
    if _looks_like_name(tail):
        return tail
    m = _NAME_START_RE.match(s)
    if m and _looks_like_name(m.group(1)):
        return m.group(1)
    return "未署名"


def parse_records(records_dir, batch_name=""):
    """返回 {(image_id, verifier_dir): record_dict}，同一人同一编号保留最新一条。"""
    result = {}
    if not records_dir or not os.path.isdir(records_dir):
        return result
    for dirpath, _dirnames, filenames in os.walk(records_dir):
        rel = os.path.relpath(dirpath, records_dir)
        verifier_dir = "" if rel == "." else rel.split(os.sep)[0]
        for fn in filenames:
            if not fn.endswith("_验收记录.csv"):
                continue
            record_path = os.path.join(dirpath, fn)
            for rows in _read_csv_rows(record_path):
                for row in rows:
                    image_id = (row.get("图片ID") or "").strip()
                    if not image_id:
                        continue
                    verifier = (row.get("验收员") or "").strip()
                    if verifier:
                        verifier = identity.canonical_name(verifier)
                    else:
                        verifier = derive_verifier_name(verifier_dir, batch_name)
                    checked_at = (row.get("质检时间") or "").strip()
                    rec = {
                        "image_id": image_id,
                        "verifier": verifier,
                        "verifier_dir": verifier_dir,
                        "result": (row.get("结果") or "").strip(),
                        "l1": (row.get("一级") or row.get("一级类目") or "").strip(),
                        "l2": (row.get("二级") or row.get("二级类目") or "").strip(),
                        "l3": (row.get("三级") or row.get("三级类目") or "").strip(),
                        "l4": (row.get("四级") or row.get("四级类目") or "").strip(),
                        "category_path": (row.get("类目路径") or "").strip(),
                        "note": (row.get("备注") or "").strip(),
                        "tags": (row.get("标签") or "").strip(),
                        "screenshots": (row.get("错误截图") or "").strip(),
                        "checked_at": checked_at,
                        "record_path": record_path,
                    }
                    key = (image_id, verifier_dir)
                    old = result.get(key)
                    if old is None or (checked_at or "") >= (old.get("checked_at") or ""):
                        result[key] = rec
    return result


def _records_signature(records_dir):
    """记录目录签名：文件路径 + mtime + size，用于判断是否需要重读。"""
    if not records_dir or not os.path.isdir(records_dir):
        return ""
    parts = []
    for dirpath, _dirnames, filenames in os.walk(records_dir):
        for fn in filenames:
            if not fn.endswith("_验收记录.csv"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                st = os.stat(p)
                parts.append(f"{p}|{int(st.st_mtime)}|{st.st_size}")
            except OSError:
                continue
    return ";".join(sorted(parts))


# === 🧮 状态计算 ===
def compute_status(side, total, done):
    if side == "03":
        return STATUS_DONE
    if total <= 0:
        return STATUS_PENDING
    if done <= 0:
        return STATUS_PENDING
    if done >= total:
        return STATUS_DONE
    return STATUS_DOING


def _now_text():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# === 🔄 刷新索引 ===
def refresh(projects=None, progress=None, incremental=True):
    """扫描 02/03 并写入本地索引。

    Args:
        projects: 项目名列表；None 表示所有启用项目。
        progress: 可选回调 (text, current, total)。
        incremental: True 时按批次目录 mtime / 记录签名跳过未变化批次。
    Returns:
        dict: new / updated / skipped / total / errors
    """
    config = load_projects_config()
    enabled = {p["name"] for p in enabled_projects(config)}
    wanted = [p for p in (projects or enabled) if p in enabled]

    stats = {"new": 0, "updated": 0, "skipped": 0, "total": 0, "errors": []}
    conn = _connect()
    try:
        cur = conn.cursor()
        version_row = cur.execute(
            "SELECT value FROM meta WHERE key='records_parser_version'").fetchone()
        if not version_row or version_row["value"] != RECORDS_PARSER_VERSION:
            incremental = False
        for project in wanted:
            for side in ("02", "03"):
                root = project_root(config, project, side)
                if not os.path.isdir(root):
                    continue
                batch_paths = discover_batch_dirs(root, side)
                stats["total"] += len(batch_paths)
                for idx, batch_path in enumerate(batch_paths, 1):
                    if progress:
                        progress(f"{project} / {'待验收' if side == '02' else '申请终验'}", idx, len(batch_paths))
                    try:
                        changed = _upsert_batch(cur, project, side, root, batch_path, incremental)
                        if changed == "new":
                            stats["new"] += 1
                        elif changed == "updated":
                            stats["updated"] += 1
                        else:
                            stats["skipped"] += 1
                    except Exception as e:
                        logging.warning("批次刷新失败: %s", batch_path, exc_info=True)
                        stats["errors"].append(f"{batch_path}: {e}")
                # 标记已不存在的批次（不删除，避免误删统计）
                _mark_missing(cur, root, side, set(batch_paths))
        _link_delivery_batches(cur)
        cur.execute("INSERT INTO meta(key,value) VALUES('last_scan',?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (_now_text(),))
        cur.execute("INSERT INTO meta(key,value) VALUES('records_parser_version',?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (RECORDS_PARSER_VERSION,))
        conn.commit()
    finally:
        conn.close()
    return stats


def _upsert_batch(cur, project, side, root, batch_path, incremental):
    rel_path = os.path.relpath(batch_path, root)
    name = os.path.basename(batch_path)
    category, submitter = _split_scope(rel_path)
    try:
        mtime = os.path.getmtime(batch_path)
    except OSError:
        mtime = 0

    row = cur.execute("SELECT * FROM batches WHERE path=?", (batch_path,)).fetchone()
    is_new = row is None

    if row and incremental and not row["missing"] and abs((row["mtime"] or 0) - mtime) < 0.001:
        # 目录没变，再看记录有没有变
        items, records_dir = _list_batch_items(batch_path, side)
        sig = _records_signature(records_dir)
        if sig == (row["records_sig"] or ""):
            return "skipped"
        _write_records(cur, row["id"], side, items, records_dir, name)
        return "updated"

    items, records_dir = _list_batch_items(batch_path, side)
    if is_new:
        cur.execute("""INSERT INTO batches
            (project, side, path, rel_path, name, submitter, category, total, done, status,
             verifiers, mtime, records_sig, scanned_at, missing, confirmed)
            VALUES (?,?,?,?,?,?,?,0,0,?,?,?,?,?,0,0)""",
                    (project, side, batch_path, rel_path, name, submitter, category,
                     STATUS_PENDING, "", mtime, "", _now_text()))
        batch_id = cur.lastrowid
    else:
        batch_id = row["id"]
        cur.execute("""UPDATE batches SET project=?, side=?, rel_path=?, name=?, submitter=?,
            category=?, mtime=?, scanned_at=?, missing=0 WHERE id=?""",
                    (project, side, rel_path, name, submitter, category, mtime, _now_text(), batch_id))

    # 编号列表
    cur.execute("DELETE FROM items WHERE batch_id=?", (batch_id,))
    cur.executemany(
        "INSERT OR REPLACE INTO items(batch_id,image_id,folder) VALUES (?,?,?)",
        [(batch_id, iid, path) for iid, path in items]
    )
    _write_records(cur, batch_id, side, items, records_dir, name)
    return "new" if is_new else "updated"


def _write_records(cur, batch_id, side, items, records_dir, batch_name):
    recs = parse_records(records_dir, batch_name)
    cur.execute("DELETE FROM records WHERE batch_id=?", (batch_id,))

    # 每个编号取最新一条记录（跨验收员）
    latest = {}
    for (image_id, _vdir), rec in recs.items():
        old = latest.get(image_id)
        if old is None or (rec.get("checked_at") or "") >= (old.get("checked_at") or ""):
            latest[image_id] = rec

    # 用户在确认导入时排除的编号不计入批次总数/进度。
    excluded = {row[0] for row in cur.execute(
        "SELECT image_id FROM excluded_items WHERE batch_id=?", (batch_id,))}
    active = [(iid, p) for iid, p in items if str(iid) not in excluded]

    total = len(active)
    done = sum(1 for iid, _p in active if (latest.get(iid) or {}).get("result") in FINAL_RESULTS)
    verifiers = sorted({r["verifier"] for r in recs.values() if r.get("verifier")})

    cur.executemany(
        """INSERT OR REPLACE INTO records
           (batch_id,image_id,verifier,verifier_dir,result,l1,l2,l3,l4,category_path,
            note,tags,screenshots,checked_at,record_path)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        [(batch_id, r["image_id"], r["verifier"], r["verifier_dir"], r["result"],
          r["l1"], r["l2"], r["l3"], r["l4"], r["category_path"], r["note"],
          r["tags"], r["screenshots"], r["checked_at"], r["record_path"])
         for r in recs.values()]
    )

    # 编号行补上最新结果，方便编号查询
    for iid, _path in active:
        rec = latest.get(iid)
        if rec:
            cur.execute("""UPDATE items SET result=?, verifier=?, note=?, checked_at=?, record_path=?
                           WHERE batch_id=? AND image_id=?""",
                        (rec["result"], rec["verifier"], rec["note"], rec["checked_at"],
                         rec["record_path"], batch_id, iid))

    cur.execute("""UPDATE batches SET total=?, done=?, status=?, verifiers=?, records_sig=?
                   WHERE id=?""",
                (total, done, compute_status(side, total, done), ",".join(verifiers),
                 _records_signature(records_dir), batch_id))

    # 已有验收记录（或 03 历史批次）自动入库，不需要用户确认。
    if recs or side == "03":
        cur.execute("""UPDATE batches SET confirmed=1,
                       confirmed_at=CASE WHEN IFNULL(confirmed_at,'')='' THEN ? ELSE confirmed_at END,
                       confirmed_by=CASE WHEN IFNULL(confirmed_by,'')='' THEN ? ELSE confirmed_by END
                       WHERE id=? AND confirmed=0""",
                    (_now_text(), "自动：已有验收记录", batch_id))
    return len(recs)


def _mark_missing(cur, root, side, found_paths):
    prefix = root.rstrip("\\/") + os.sep
    rows = cur.execute("SELECT id, path FROM batches WHERE side=? AND path LIKE ?",
                       (side, prefix + "%")).fetchall()
    for row in rows:
        missing = 0 if row["path"] in found_paths else 1
        cur.execute("UPDATE batches SET missing=? WHERE id=?", (missing, row["id"]))


def _link_delivery_batches(cur):
    """03 批次通过编号交集关联到 02 批次，便于统计与追溯。"""
    rows = cur.execute("SELECT id FROM batches WHERE side='03'").fetchall()
    for row in rows:
        match = cur.execute("""
            SELECT i2.batch_id AS bid, COUNT(*) AS c
            FROM items i3
            JOIN items i2 ON i2.image_id = i3.image_id
            JOIN batches b2 ON b2.id = i2.batch_id AND b2.side = '02'
            WHERE i3.batch_id = ?
              AND NOT EXISTS (SELECT 1 FROM excluded_items e
                              WHERE e.batch_id=i3.batch_id AND e.image_id=i3.image_id)
            GROUP BY i2.batch_id
            ORDER BY c DESC LIMIT 1
        """, (row["id"],)).fetchone()
        cur.execute("UPDATE batches SET linked_batch_id=? WHERE id=?",
                    (match["bid"] if match else None, row["id"]))


# === 🚀 启动快速发现（只提示，不写入） ===
def quick_discover(max_depth=6):
    """浅层扫描，返回数据库中尚不存在的批次列表（用于启动提示）。"""
    config = load_projects_config()
    result = []
    conn = _connect()
    try:
        for project in enabled_projects(config):
            for side in ("02", "03"):
                root = project_root(config, project["name"], side)
                if not os.path.isdir(root):
                    continue
                for path in discover_batch_dirs(root, side, max_depth=max_depth):
                    row = conn.execute("SELECT id FROM batches WHERE path=?", (path,)).fetchone()
                    if not row:
                        result.append({"project": project["name"], "side": side, "path": path})
    finally:
        conn.close()
    return result


# === 📊 查询接口 ===
def list_batches(project=None, side=None, status=None, keyword=None, include_missing=False,
                 verifier=None, include_pending=False):
    conn = _connect()
    try:
        sql = "SELECT * FROM batches b WHERE 1=1"
        args = []
        if not include_pending:
            sql += " AND b.confirmed=1"
        if project:
            sql += " AND b.project=?"
            args.append(project)
        if side:
            sql += " AND b.side=?"
            args.append(side)
        if status:
            sql += " AND b.status=?"
            args.append(status)
        if keyword:
            sql += (" AND (b.name LIKE ? OR b.submitter LIKE ? OR b.category LIKE ?"
                    " OR b.rel_path LIKE ? OR b.verifiers LIKE ?"
                    " OR EXISTS (SELECT 1 FROM items i WHERE i.batch_id=b.id AND i.image_id LIKE ?))")
            like = f"%{keyword}%"
            args.extend([like, like, like, like, like, like])
        if verifier:
            sql += " AND (',' || b.verifiers || ',') LIKE ?"
            args.append(f"%,{verifier},%")
        if not include_missing:
            sql += " AND b.missing=0"
        sql += " ORDER BY b.mtime DESC, b.id DESC"
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def list_pending_batches(project=None):
    """待确认收件箱：已扫描到、但用户还没确认导入的新批次。"""
    conn = _connect()
    try:
        sql = "SELECT * FROM batches WHERE confirmed=0 AND missing=0"
        args = []
        if project:
            sql += " AND project=?"
            args.append(project)
        sql += " ORDER BY scanned_at DESC, mtime DESC, id DESC"
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def count_pending():
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM batches WHERE confirmed=0 AND missing=0").fetchone()
        return int(row["c"] if row else 0)
    finally:
        conn.close()


def excluded_item_ids(batch_id):
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT image_id FROM excluded_items WHERE batch_id=?", (batch_id,)).fetchall()
        return {str(r["image_id"]) for r in rows}
    finally:
        conn.close()


def _recount_batch(cur, batch_id):
    """按排除编号后的实际编号重算 total / done / status。"""
    row = cur.execute("SELECT side FROM batches WHERE id=?", (batch_id,)).fetchone()
    if not row:
        return
    excluded = {r[0] for r in cur.execute(
        "SELECT image_id FROM excluded_items WHERE batch_id=?", (batch_id,))}
    rows = cur.execute("SELECT image_id, result FROM items WHERE batch_id=?",
                       (batch_id,)).fetchall()
    active = [r for r in rows if str(r["image_id"]) not in excluded]
    total = len(active)
    done = sum(1 for r in active if (r["result"] or "") in FINAL_RESULTS)
    cur.execute("UPDATE batches SET total=?, done=?, status=? WHERE id=?",
                (total, done, compute_status(row["side"], total, done), batch_id))


def confirm_batch(batch_id, excluded_ids=None, by=""):
    """确认导入一个批次；excluded_ids 里的编号不纳入系统。"""
    conn = _connect()
    try:
        cur = conn.cursor()
        row = cur.execute("SELECT id FROM batches WHERE id=?", (batch_id,)).fetchone()
        if not row:
            return None
        clean = []
        for x in excluded_ids or []:
            x = str(x or "").strip()
            if x and x not in clean:
                clean.append(x)
        cur.execute("DELETE FROM excluded_items WHERE batch_id=?", (batch_id,))
        cur.executemany("INSERT OR IGNORE INTO excluded_items(batch_id, image_id) VALUES (?,?)",
                        [(batch_id, x) for x in clean])
        _recount_batch(cur, batch_id)
        cur.execute("""UPDATE batches SET confirmed=1, confirmed_at=?, confirmed_by=?
                       WHERE id=?""", (_now_text(), by or "本机", batch_id))
        conn.commit()
        updated = cur.execute("SELECT * FROM batches WHERE id=?", (batch_id,)).fetchone()
        return dict(updated) if updated else None
    finally:
        conn.close()


def get_batch(batch_id):
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM batches WHERE id=?", (batch_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_batch_by_path(path):
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM batches WHERE path=?", (path,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_batch_items(batch_id):
    conn = _connect()
    try:
        rows = conn.execute("""SELECT i.image_id, i.folder, i.result, i.verifier, i.note,
                                      i.checked_at, i.record_path
                               FROM items i
                               WHERE i.batch_id=?
                                 AND NOT EXISTS (SELECT 1 FROM excluded_items e
                                                 WHERE e.batch_id=i.batch_id
                                                   AND e.image_id=i.image_id)
                               ORDER BY i.image_id""", (batch_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_qualified_items(batch_id):
    """当前批次里最终结果为「合格 / 修改后合格」的编号（用于复制到待终验）。"""
    conn = _connect()
    try:
        rows = conn.execute("""
            SELECT i.image_id, i.folder, i.result, i.verifier, i.checked_at
            FROM items i
            WHERE i.batch_id=? AND i.result IN ('合格', '修改后合格')
              AND NOT EXISTS (SELECT 1 FROM excluded_items e
                              WHERE e.batch_id=i.batch_id AND e.image_id=i.image_id)
            ORDER BY i.image_id
        """, (batch_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def batch_last_checked_at(batch_id):
    """批次内最新一条验收记录时间（用于推导验收 MMDD）。"""
    conn = _connect()
    try:
        row = conn.execute(
            "SELECT MAX(checked_at) AS last_at FROM records WHERE batch_id=? AND checked_at<>''",
            (batch_id,)).fetchone()
        return (row["last_at"] if row else "") or ""
    finally:
        conn.close()


def query_id(image_id):
    """按编号查询：返回所有批次内的记录（含批次信息）。"""
    image_id = str(image_id or "").strip()
    if not image_id:
        return []
    conn = _connect()
    try:
        rows = conn.execute("""
            SELECT r.*, b.project, b.side, b.name AS batch_name, b.path AS batch_path,
                   b.status AS batch_status, b.rel_path
            FROM records r JOIN batches b ON b.id = r.batch_id
            WHERE r.image_id = ? AND b.confirmed=1
            ORDER BY (r.checked_at IS NULL), r.checked_at DESC
        """, (image_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_item(batch_id, image_id):
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM items WHERE batch_id=? AND image_id=?",
                           (batch_id, str(image_id))).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def query_item_anywhere(image_id):
    """按编号查所有批次中的落点（即使还没有验收记录）。"""
    image_id = str(image_id or "").strip()
    if not image_id:
        return []
    conn = _connect()
    try:
        rows = conn.execute("""
            SELECT i.*, b.project, b.side, b.name AS batch_name, b.path AS batch_path,
                   b.status AS batch_status, b.rel_path
            FROM items i JOIN batches b ON b.id = i.batch_id
            WHERE i.image_id = ? AND b.missing = 0 AND b.confirmed = 1
              AND NOT EXISTS (SELECT 1 FROM excluded_items e
                              WHERE e.batch_id=i.batch_id AND e.image_id=i.image_id)
            ORDER BY b.mtime DESC
        """, (image_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def verifier_stats(project=None):
    conn = _connect()
    try:
        sql = """
            SELECT r.verifier AS verifier,
                   COUNT(DISTINCT r.batch_id) AS batches,
                   COUNT(DISTINCT r.image_id) AS images,
                   MAX(r.checked_at) AS last_at
            FROM records r JOIN batches b ON b.id = r.batch_id
            WHERE r.verifier <> ''
              AND b.confirmed=1
        """
        args = []
        if project:
            sql += " AND b.project=?"
            args.append(project)
        sql += " GROUP BY r.verifier ORDER BY last_at DESC"
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def known_verifiers(limit=30):
    """已知验收员姓名：本机名单优先，再补充历史记录里出现过的姓名。"""
    names = list(identity.roster_names())
    conn = _connect()
    try:
        rows = conn.execute(
            """
            SELECT verifier, MAX(checked_at) AS last_at
            FROM records
            WHERE verifier <> ''
              AND verifier <> '未署名'
              AND length(verifier) <= 8
              AND verifier NOT GLOB '*[0-9]*'
            GROUP BY verifier
            ORDER BY last_at DESC
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()
        for row in rows:
            if row["verifier"] not in names:
                names.append(row["verifier"])
        return names[:int(limit)]
    finally:
        conn.close()


def verifier_batches(verifier, project=None):
    conn = _connect()
    try:
        sql = """
            SELECT b.*, COUNT(DISTINCT r.image_id) AS verified,
                   MAX(r.checked_at) AS last_at
            FROM records r JOIN batches b ON b.id = r.batch_id
            WHERE r.verifier = ? AND b.confirmed=1
        """
        args = [verifier]
        if project:
            sql += " AND b.project=?"
            args.append(project)
        sql += " GROUP BY b.id ORDER BY last_at DESC"
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def result_counts_by_batch(batch_ids=None):
    """按批次汇总编号结果数量，用于看板合格率。"""
    conn = _connect()
    try:
        if batch_ids is None:
            sql = """
                SELECT i.batch_id AS batch_id, i.result AS result, COUNT(*) AS c
                FROM items i JOIN batches b ON b.id = i.batch_id
                WHERE b.missing = 0 AND b.confirmed = 1
                  AND NOT EXISTS (SELECT 1 FROM excluded_items e
                                  WHERE e.batch_id = i.batch_id AND e.image_id = i.image_id)
                GROUP BY i.batch_id, i.result
            """
            rows = conn.execute(sql).fetchall()
        else:
            ids = [int(x) for x in batch_ids]
            if not ids:
                return {}
            placeholders = ",".join("?" for _ in ids)
            sql = f"""
                SELECT i.batch_id AS batch_id, i.result AS result, COUNT(*) AS c
                FROM items i
                WHERE i.batch_id IN ({placeholders})
                  AND NOT EXISTS (SELECT 1 FROM excluded_items e
                                  WHERE e.batch_id = i.batch_id AND e.image_id = i.image_id)
                GROUP BY i.batch_id, i.result
            """
            rows = conn.execute(sql, ids).fetchall()
        out = {}
        for r in rows:
            out.setdefault(int(r["batch_id"]), {})[r["result"] or ""] = int(r["c"])
        return out
    finally:
        conn.close()


def counts_by_status(project=None, side=None):
    conn = _connect()
    try:
        sql = "SELECT status, COUNT(*) AS c FROM batches WHERE missing=0 AND confirmed=1"
        args = []
        if project:
            sql += " AND project=?"
            args.append(project)
        if side:
            sql += " AND side=?"
            args.append(side)
        sql += " GROUP BY status"
        return {r["status"]: r["c"] for r in conn.execute(sql, args).fetchall()}
    finally:
        conn.close()


def refresh_batch_records(batch_path):
    """保存验收记录后，只重算单个批次的记录与状态。"""
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM batches WHERE path=?", (batch_path,)).fetchone()
        if not row:
            return False
        items, records_dir = _list_batch_items(batch_path, row["side"])
        _write_records(conn.cursor(), row["id"], row["side"], items, records_dir, row["name"])
        conn.commit()
        return True
    except Exception:
        logging.warning("单批次记录刷新失败: %s", batch_path, exc_info=True)
        return False
    finally:
        conn.close()


def index_batch_path(path):
    """把刚创建/更新的单个批次立即写入本地索引，不整盘刷新。"""
    if not path or not os.path.isdir(path):
        return False
    config = load_projects_config()
    conn = _connect()
    try:
        cur = conn.cursor()
        for project in enabled_projects(config):
            for side in ("02", "03"):
                root = project_root(config, project["name"], side)
                if not root:
                    continue
                try:
                    rel = os.path.relpath(path, root)
                except ValueError:
                    continue
                if rel == os.curdir or rel.startswith(os.pardir):
                    continue
                _upsert_batch(cur, project["name"], side, root, path, incremental=False)
                _link_delivery_batches(cur)
                conn.commit()
                return True
        return False
    except Exception:
        logging.warning("批次索引更新失败: %s", path, exc_info=True)
        return False
    finally:
        conn.close()


def last_scan_text():
    conn = _connect()
    try:
        row = conn.execute("SELECT value FROM meta WHERE key='last_scan'").fetchone()
        return row["value"] if row else ""
    finally:
        conn.close()
