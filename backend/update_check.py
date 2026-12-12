"""GitHub 自动更新检测：查询仓库最新 tag，与本地 VERSION 比较。"""
from __future__ import annotations

import asyncio
import json
import shutil
import urllib.parse
import urllib.request

from . import config, state

REPO = "Light0913/CFLite"
_URL_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
_URL_TAGS = f"https://api.github.com/repos/{REPO}/tags?per_page=1"


def _get(url: str):
    req = urllib.request.Request(url, headers={
        "User-Agent": "CFLite-update-check",
        "Accept": "application/vnd.github+json",
    })
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8"))


def _ver_tuple(v: str) -> tuple:
    v = (v or "").strip().lstrip("vV")
    out = []
    for part in v.split("."):
        num = ""
        for ch in part:
            if ch.isdigit():
                num += ch
            else:
                break
        out.append(int(num or 0))
    return tuple(out)


def latest_version() -> str | None:
    """优先 releases/latest，失败则退回 tags。"""
    try:
        data = _get(_URL_LATEST)
        if isinstance(data, dict) and data.get("tag_name"):
            return str(data["tag_name"])
    except Exception:
        pass
    try:
        data = _get(_URL_TAGS)
        if isinstance(data, list) and data:
            return str(data[0].get("name") or "")
    except Exception:
        pass
    return None


def check() -> dict:
    """执行一次检查，结果写入 runtime_settings 并返回。"""
    from .utils import now_iso

    cur = config.VERSION
    latest = latest_version()
    result = {"current": cur, "latest": latest or "", "has_update": False,
              "checked_at": now_iso(), "ok": latest is not None}
    if latest:
        try:
            result["has_update"] = _ver_tuple(latest) > _ver_tuple(cur)
        except Exception:
            pass
    state.db.set_runtime_setting("update.state", result)
    return result


def cached() -> dict:
    return state.db.get_runtime_setting("update.state", {}) or {}


def download(tag: str) -> dict:
    """下载指定 tag 的源码包到 updates/ 目录（不自动覆盖当前代码）。"""
    tag = (tag or "").strip()
    if not tag:
        raise ValueError("缺少版本号")
    safe = "".join(c for c in tag if c not in '\\/:*?"<>|') or "update"
    url = "https://github.com/%s/archive/refs/tags/%s.zip" % (
        REPO, urllib.parse.quote(tag, safe=""))
    d = config.DIRS["updates"]
    d.mkdir(parents=True, exist_ok=True)
    dest = d / ("CFLite-%s.zip" % safe)
    req = urllib.request.Request(url, headers={"User-Agent": "CFLite-update-check"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    return {"ok": True, "tag": tag, "path": str(dest), "size": dest.stat().st_size}


# 只覆盖这些代码/资源，运行数据（data、users.json、contests、problems 等）原样保留
_APPLY_NAMES = ("backend", "web", "judge", "tools", "vendor",
                "main.py", "build.bat", "run.bat", "requirements.txt", "README.md")


def apply(zip_path: str) -> dict:
    """解压更新包并把代码覆盖到项目根目录（保留运行数据）。"""
    import pathlib
    import zipfile

    zp = pathlib.Path(zip_path)
    if not zp.is_file():
        raise ValueError("找不到更新包：%s" % zip_path)
    dst = config.DIRS["updates"] / ("extract-" + zp.stem)
    if dst.is_dir():
        shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        z.extractall(dst)
    tops = [p for p in dst.iterdir() if p.is_dir()]
    top = tops[0] if len(tops) == 1 else dst
    copied = []
    for name in _APPLY_NAMES:
        src = top / name
        if not src.exists():
            continue
        dest = config.ROOT / name
        if src.is_dir():
            shutil.copytree(src, dest, dirs_exist_ok=True)
        else:
            shutil.copy2(src, dest)
        copied.append(name)
    shutil.rmtree(dst, ignore_errors=True)
    return {"ok": True, "copied": copied}


async def background_loop(interval_hours: int = 6) -> None:
    while True:
        try:
            await asyncio.to_thread(check)
        except Exception:
            pass
        await asyncio.sleep(interval_hours * 3600)
