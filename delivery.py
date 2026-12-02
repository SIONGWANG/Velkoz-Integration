# delivery.py — 1.26.2 复制到待终验
"""把 02 批次里已判定「合格 / 修改后合格」的编号复制成 03 新批次。

规则（与需求一致）：
- 新批次命名固定为 `{验收MMDD}完成验收{提交MMDD}提交数据`，不加 `-`、不加终验状态；
- 03 保留 `新标_..._合格数据_N组` 这一层，不铺平；
- 重复编号照样复制，只提示，不清理、不自动跳过；
- 只创建/复制，绝不删除、移动、改名共享盘源数据。
"""
import os
import re
import shutil
import datetime
import logging

import ledger

QUALIFIED_RESULTS = ("合格", "修改后合格")
_IGNORE_FILES = {"thumbs.db", "desktop.ini", ".ds_store"}
_BAD_CHARS_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


# === 🗓️ 日期解析 ===

def _valid_date(year, month, day):
    try:
        return datetime.date(int(year), int(month), int(day))
    except (TypeError, ValueError):
        return None


def date_from_checked_at(text):
    m = re.match(r"^(20\d{2})[-/.年]?(\d{1,2})[-/.月]?(\d{1,2})", str(text or "").strip())
    if not m:
        return None
    return _valid_date(m.group(1), m.group(2), m.group(3))


def parse_date_from_text(text):
    """从一段文字里解析出日期，解析不到返回 None。

    支持：`11月24日`、`2026-11-24`、`20261124`、`1124`、`...1124提交数据`。
    """
    s = str(text or "").strip()
    if not s:
        return None

    # 03 风格：1125完成验收1124提交数据 —— 取「提交」前面的那一个
    m = re.search(r"(\d{2})(\d{2})\s*提交数据", s)
    if m:
        d = _valid_date(datetime.date.today().year, m.group(1), m.group(2))
        if d:
            return d

    # 11月24日
    m = re.search(r"(?<!\d)(\d{1,2})\s*月\s*(\d{1,2})\s*日", s)
    if m:
        d = _valid_date(datetime.date.today().year, m.group(1), m.group(2))
        if d:
            return d

    # 2026-11-24 / 2026_11_24 / 20261124
    m = re.search(r"(?<!\d)(20\d{2})[-_.]?(\d{1,2})[-_.]?(\d{1,2})(?!\d)", s)
    if m:
        d = _valid_date(m.group(1), m.group(2), m.group(3))
        if d:
            return d

    # 独立 4 位 MMDD（如目录 1124、名称 1109【...】）
    for m in re.finditer(r"(?<!\d)(\d{2})(\d{2})(?!\d)", s):
        d = _valid_date(datetime.date.today().year, m.group(1), m.group(2))
        if d:
            return d
    return None


def derive_submit_date(batch_name, rel_path="", batch_path="", fallback=None):
    """推断「提交 MMDD」。

    优先批次名（`11月24日提交2-...`），其次逐级向上看父目录（`1124`、`2026-11-04`），
    最后退回批次目录的修改时间 / 今天。
    """
    d = parse_date_from_text(batch_name)
    if d:
        return d

    parts = [p for p in re.split(r"[\\/]+", rel_path or "") if p]
    if not parts and batch_path:
        try:
            parts = [os.path.basename(os.path.dirname(batch_path))]
        except Exception:
            parts = []
    for part in reversed(parts[:-1] if len(parts) > 1 else parts):
        d = parse_date_from_text(part)
        if d:
            return d

    if batch_path and os.path.isdir(batch_path):
        try:
            return datetime.date.fromtimestamp(os.path.getmtime(batch_path))
        except OSError:
            pass
    return fallback or datetime.date.today()


def derive_accept_date(checked_at_values, fallback=None):
    """验收日期 = 批次内最新一条验收记录的时间；没有记录时用今天。"""
    dates = []
    for value in checked_at_values or []:
        d = date_from_checked_at(value)
        if d:
            dates.append(d)
    return max(dates) if dates else (fallback or datetime.date.today())


def mmdd(value):
    return f"{value.month:02d}{value.day:02d}"


def build_batch_name(accept_date, submit_date):
    """`1125完成验收1124提交数据`（不带 `-`、不带终验状态）。"""
    return f"{mmdd(accept_date)}完成验收{mmdd(submit_date)}提交数据"


# === 📁 目标路径 ===

def safe_folder_name(name):
    name = _BAD_CHARS_RE.sub("_", str(name or "")).strip().rstrip(". ")
    return name or "未命名"


def _verifier_label(items, fallback=""):
    names = sorted({(it.get("verifier") or "").strip() for it in items} - {""})
    if len(names) == 1:
        return names[0]
    if len(names) > 1:
        return "多人"
    return (fallback or "").strip() or "未署名"


def build_qualified_folder_name(task_type, verifier, accept_date, total):
    """`新标_朱代_20261201_合格数据_64组`，保留 03 的合格数据层级。"""
    label = safe_folder_name(verifier or "未署名")
    return f"{task_type}_{label}_{accept_date:%Y%m%d}_合格数据_{total}组"


def delivery_batch_dir(config, project, category, submitter, batch_name):
    root = ledger.project_root(config, project, "03")
    parts = [root]
    if category:
        parts.append(safe_folder_name(category))
    if submitter:
        parts.append(safe_folder_name(submitter))
    parts.append(safe_folder_name(batch_name))
    return os.path.join(*parts)


def _existing_qualified_dir(batch_dir):
    try:
        for name in os.listdir(batch_dir):
            if "合格数据" in name and os.path.isdir(os.path.join(batch_dir, name)):
                return name
    except OSError:
        pass
    return ""


# === 🧭 复制计划 ===

def plan_delivery(batch, items, config=None, now=None, task_type="新标",
                  fallback_verifier="", accept_date=None):
    """生成复制计划，不写盘。

    Args:
        batch: ledger 批次 dict（project / name / rel_path / path）。
        items: 合格编号列表，每项含 image_id / folder / verifier / checked_at。
        config: 项目配置；缺省读取本地配置。
    Returns:
        dict: ok / reason / batch_dir / qualified_dir / items / duplicates /
              missing / batch_name / accept_date / submit_date / existing_batch / ...
    """
    config = config or ledger.load_projects_config()
    project = batch.get("project") or ""
    if not project:
        return {"ok": False, "reason": "批次缺少项目信息。"}
    if not items:
        return {"ok": False, "reason": "这个批次没有合格/修改后合格的编号。"}

    submit_date = derive_submit_date(
        batch.get("name", ""), batch.get("rel_path", ""), batch.get("path", ""))
    accept_date = accept_date or derive_accept_date(
        [it.get("checked_at") for it in items], fallback=now)
    batch_name = build_batch_name(accept_date, submit_date)
    batch_dir = delivery_batch_dir(
        config, project, batch.get("category"), batch.get("submitter"), batch_name)

    source_root = ledger.project_root(config, project, "02")
    if _same_or_inside(batch_dir, source_root):
        return {"ok": False,
                "reason": f"目标目录落在 02 数据目录内，已阻止：{batch_dir}"}

    existing_batch = os.path.isdir(batch_dir)
    existing_qualified = _existing_qualified_dir(batch_dir) if existing_batch else ""
    if existing_qualified:
        qualified_name = existing_qualified
    else:
        qualified_name = build_qualified_folder_name(
            task_type, _verifier_label(items, fallback_verifier), accept_date, len(items))
    qualified_dir = os.path.join(batch_dir, qualified_name)

    duplicates = []
    missing = []
    plan_items = []
    for it in items:
        image_id = str(it.get("image_id") or "").strip()
        if not image_id:
            continue
        src = it.get("folder") or ""
        dst = os.path.join(qualified_dir, image_id)
        if not src or not os.path.isdir(src):
            missing.append(image_id)
        if (os.path.isdir(os.path.join(batch_dir, image_id))
                or os.path.isdir(dst)):
            duplicates.append(image_id)
        plan_items.append({"image_id": image_id, "src": src, "dst": dst})

    return {
        "ok": True,
        "reason": "",
        "project": project,
        "batch_name": batch_name,
        "batch_dir": batch_dir,
        "qualified_dir": qualified_dir,
        "qualified_name": qualified_name,
        "items": plan_items,
        "total": len(plan_items),
        "duplicates": duplicates,
        "missing": missing,
        "existing_batch": existing_batch,
        "accept_date": accept_date,
        "submit_date": submit_date,
    }


def _same_or_inside(path, parent):
    try:
        p = os.path.normcase(os.path.abspath(path))
        q = os.path.normcase(os.path.abspath(parent))
    except Exception:
        return False
    return p == q or p.startswith(q.rstrip("\\/") + os.sep)


# === 📤 执行复制 ===

def _copy_dir_files(src, dst):
    """逐文件复制（同名覆盖、不删除目标已有文件），返回复制文件数。"""
    os.makedirs(dst, exist_ok=True)
    count = 0
    for dirpath, _dirnames, filenames in os.walk(src):
        rel = os.path.relpath(dirpath, src)
        target = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target, exist_ok=True)
        for fn in filenames:
            if fn.lower() in _IGNORE_FILES:
                continue
            shutil.copy2(os.path.join(dirpath, fn), os.path.join(target, fn))
            count += 1
    return count


def _missing_files(src, dst):
    """核对源文件是否都复制到了目标（大小一致）；返回缺失的相对路径。"""
    missing = []
    for dirpath, _dirnames, filenames in os.walk(src):
        rel = os.path.relpath(dirpath, src)
        for fn in filenames:
            if fn.lower() in _IGNORE_FILES:
                continue
            rel_name = fn if rel == "." else os.path.join(rel, fn)
            try:
                if (not os.path.isfile(os.path.join(dst, rel_name))
                        or os.path.getsize(os.path.join(dst, rel_name))
                        != os.path.getsize(os.path.join(dirpath, fn))):
                    missing.append(rel_name)
            except OSError:
                missing.append(rel_name)
    return missing


def execute_plan(plan, progress=None):
    """执行复制计划。只创建目标目录与文件，不动源数据。"""
    if not plan or not plan.get("ok"):
        return {"ok": False, "msg": (plan or {}).get("reason", "没有可执行的复制计划。")}

    total = len(plan["items"])
    copied = 0
    missing = []
    errors = []
    files = 0

    for idx, item in enumerate(plan["items"], 1):
        image_id = item["image_id"]
        src, dst = item["src"], item["dst"]
        if progress:
            try:
                progress(idx, total, image_id)
            except Exception:
                pass
        if not src or not os.path.isdir(src):
            missing.append(image_id)
            continue
        try:
            files += _copy_dir_files(src, dst)
            lost = _missing_files(src, dst)
            if lost:
                errors.append(f"{image_id}（缺失 {len(lost)} 个文件）")
            else:
                copied += 1
        except Exception as e:
            logging.warning("复制编号失败 %s: %s", image_id, e)
            errors.append(f"{image_id}（{e}）")

    return {
        "ok": True,
        "batch_dir": plan["batch_dir"],
        "qualified_dir": plan["qualified_dir"],
        "batch_name": plan["batch_name"],
        "total": total,
        "copied": copied,
        "missing": missing,
        "errors": errors,
        "duplicates": plan.get("duplicates", []),
        "files": files,
        "existing_batch": plan.get("existing_batch", False),
    }
