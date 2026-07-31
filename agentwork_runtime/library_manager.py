"""
Per-system document / image / prompt / skill libraries with image thumbnails.
Systems: open-design, cyber-skills (and any registered under E:\\agents\\libraries).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO

HUB = Path(os.environ.get("AGENTWORK_HUB", "E:/"))
LIB_ROOT = HUB / "agents" / "libraries"
REGISTRY = LIB_ROOT / "registry.json"

BUCKETS = ("documents", "images", "prompts", "skills")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}
DOC_EXT = {".md", ".txt", ".pdf", ".docx", ".json", ".yaml", ".yml", ".html", ".csv"}
PROMPT_EXT = {".md", ".txt", ".json", ".prompt"}

LIB_ROOT.mkdir(parents=True, exist_ok=True)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_registry() -> dict[str, Any]:
    if REGISTRY.exists():
        try:
            return json.loads(REGISTRY.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return {"version": 1, "systems": []}


def save_registry(reg: dict[str, Any]) -> None:
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(reg, indent=2, ensure_ascii=False), encoding="utf-8")


def list_systems() -> list[dict[str, Any]]:
    reg = load_registry()
    out = []
    for s in reg.get("systems") or []:
        sid = s.get("id")
        if not sid:
            continue
        base = LIB_ROOT / sid
        counts = {}
        for b in BUCKETS:
            d = base / b
            counts[b] = 0
            if d.exists():
                # count real files; skip sidecar *.meta.json only
                counts[b] = sum(
                    1
                    for p in d.rglob("*")
                    if p.is_file() and not p.name.endswith(".meta.json")
                )
        meta_path = base / "meta" / "system.json"
        meta = s
        if meta_path.exists():
            try:
                meta = {**s, **json.loads(meta_path.read_text(encoding="utf-8-sig"))}
            except Exception:
                pass
        out.append({**meta, "counts": counts, "library_path": str(base)})
    return out


def ensure_system(
    system_id: str,
    *,
    title: str | None = None,
    source_path: str | None = None,
    kind: str = "custom",
) -> dict[str, Any]:
    sid = _safe_id(system_id)
    base = LIB_ROOT / sid
    for b in list(BUCKETS) + ["_thumbs", "meta"]:
        (base / b).mkdir(parents=True, exist_ok=True)
    meta = {
        "id": sid,
        "title": title or sid,
        "source_path": source_path or "",
        "kind": kind,
        "buckets": list(BUCKETS),
        "updated": utcnow(),
    }
    meta_path = base / "meta" / "system.json"
    if meta_path.exists():
        try:
            old = json.loads(meta_path.read_text(encoding="utf-8-sig"))
            meta = {**old, **{k: v for k, v in meta.items() if v}}
            meta["updated"] = utcnow()
        except Exception:
            pass
    else:
        meta["created"] = utcnow()
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    reg = load_registry()
    systems = reg.setdefault("systems", [])
    found = False
    for i, s in enumerate(systems):
        if s.get("id") == sid:
            systems[i] = {**s, **meta}
            found = True
            break
    if not found:
        systems.append(meta)
    save_registry(reg)
    return meta


def _safe_id(s: str) -> str:
    import re

    x = re.sub(r"[^a-zA-Z0-9._-]+", "-", s).strip("-").lower()
    return x[:64] or "system"


def _system_base(system_id: str) -> Path:
    sid = _safe_id(system_id)
    base = LIB_ROOT / sid
    if not base.exists():
        raise KeyError(f"unknown system: {system_id}")
    return base


def list_assets(system_id: str, bucket: str, *, limit: int = 200) -> list[dict[str, Any]]:
    if bucket not in BUCKETS:
        raise ValueError(f"bucket must be one of {BUCKETS}")
    base = _system_base(system_id)
    folder = base / bucket
    thumbs = base / "_thumbs"
    items = []
    files = sorted(folder.rglob("*"), key=lambda p: p.stat().st_mtime, reverse=True)
    for f in files:
        if not f.is_file():
            continue
        if f.name.startswith("."):
            continue
        if f.suffix.lower() == ".json" and f.name.endswith(".meta.json"):
            continue
        rel = str(f.relative_to(folder)).replace("\\", "/")
        st = f.stat()
        item = {
            "id": _asset_id(system_id, bucket, rel),
            "system_id": system_id,
            "bucket": bucket,
            "name": f.name,
            "rel": rel,
            "path": str(f),
            "size": st.st_size,
            "mtime": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
            "ext": f.suffix.lower(),
            "is_image": f.suffix.lower() in IMAGE_EXT,
        }
        # meta sidecar
        meta_p = f.with_suffix(f.suffix + ".meta.json")
        if not meta_p.exists():
            meta_p = Path(str(f) + ".meta.json")
        if meta_p.exists():
            try:
                item["meta"] = json.loads(meta_p.read_text(encoding="utf-8-sig"))
            except Exception:
                pass
        if item["is_image"]:
            thumb = thumbs / f"{_hash(rel)}.jpg"
            if thumb.exists():
                item["thumb_url"] = f"/api/libraries/{system_id}/thumb?rel={rel}"
            else:
                # lazy generate
                try:
                    tpath = make_thumb(system_id, f, rel)
                    if tpath:
                        item["thumb_url"] = f"/api/libraries/{system_id}/thumb?rel={rel}"
                except Exception:
                    item["thumb_url"] = f"/api/libraries/{system_id}/file?bucket={bucket}&rel={rel}"
            item["file_url"] = f"/api/libraries/{system_id}/file?bucket={bucket}&rel={rel}"
        else:
            item["file_url"] = f"/api/libraries/{system_id}/file?bucket={bucket}&rel={rel}"
        items.append(item)
        if len(items) >= limit:
            break
    return items


def _hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def _asset_id(system_id: str, bucket: str, rel: str) -> str:
    return _hash(f"{system_id}:{bucket}:{rel}")


def make_thumb(system_id: str, src: Path, rel: str, size: int = 240) -> Path | None:
    if src.suffix.lower() == ".svg":
        return None
    from PIL import Image

    base = _system_base(system_id)
    thumbs = base / "_thumbs"
    thumbs.mkdir(parents=True, exist_ok=True)
    out = thumbs / f"{_hash(rel)}.jpg"
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    with Image.open(src) as im:
        im = im.convert("RGB")
        im.thumbnail((size, size))
        im.save(out, "JPEG", quality=82)
    return out


def _safe_rel_path(rel: str) -> Path:
    """Normalize a relative path (folder upload): drop .., sanitize segments, keep tree."""
    raw = (rel or "").replace("\\", "/").strip().lstrip("/")
    parts: list[str] = []
    for seg in Path(raw).parts:
        if seg in ("", ".", ".."):
            continue
        clean = "".join(c if c not in '<>:"|?*' else "_" for c in seg).strip()
        if clean and clean not in (".", ".."):
            parts.append(clean)
    return Path(*parts) if parts else Path()


def save_upload(
    system_id: str,
    bucket: str,
    *,
    filename: str,
    data: bytes,
    title: str = "",
    tags: list[str] | None = None,
    note: str = "",
    subdir: str = "",
    preserve_tree: bool = True,
) -> dict[str, Any]:
    if bucket not in BUCKETS:
        raise ValueError(f"bucket must be one of {BUCKETS}")
    base = _system_base(system_id)
    # filename may be "folder/sub/file.ext" (webkitdirectory) or plain name
    rel_in = _safe_rel_path(filename)
    if not rel_in.name:
        raise ValueError("empty filename")
    safe_name = rel_in.name
    nested = rel_in.parent if preserve_tree and len(rel_in.parts) > 1 else Path()
    extra = _safe_rel_path(subdir) if subdir else Path()
    ext = Path(safe_name).suffix.lower()
    if bucket == "images" and ext not in IMAGE_EXT and ext not in {".svg"}:
        pass
    dest_dir = base / bucket
    if extra.parts:
        dest_dir = dest_dir / extra
    if nested.parts:
        dest_dir = dest_dir / nested
    dest_dir.mkdir(parents=True, exist_ok=True)
    # unique if exists
    dest = dest_dir / safe_name
    if dest.exists():
        stem, suf = dest.stem, dest.suffix
        dest = dest_dir / f"{stem}-{uuid.uuid4().hex[:6]}{suf}"
    # resolve + escape check
    bucket_root = (base / bucket).resolve()
    if not str(dest.resolve()).lower().startswith(str(bucket_root).lower()):
        raise ValueError("path escape blocked")
    dest.write_bytes(data)
    rel = str(dest.relative_to(base / bucket)).replace("\\", "/")
    meta = {
        "title": title or safe_name,
        "tags": tags or [],
        "note": note,
        "uploaded": utcnow(),
        "original_name": filename.replace("\\", "/"),
        "size": len(data),
    }
    meta_path = Path(str(dest) + ".meta.json")
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    item = {
        "id": _asset_id(system_id, bucket, rel),
        "system_id": system_id,
        "bucket": bucket,
        "name": dest.name,
        "rel": rel,
        "path": str(dest),
        "size": len(data),
        "meta": meta,
        "is_image": ext in IMAGE_EXT,
        "file_url": f"/api/libraries/{system_id}/file?bucket={bucket}&rel={rel}",
    }
    if item["is_image"]:
        try:
            make_thumb(system_id, dest, rel)
            item["thumb_url"] = f"/api/libraries/{system_id}/thumb?rel={rel}"
        except Exception as e:
            item["thumb_error"] = str(e)
    return item


def save_upload_batch(
    system_id: str,
    bucket: str,
    items: list[dict[str, Any]],
    *,
    title: str = "",
    tags: list[str] | None = None,
    note: str = "",
) -> dict[str, Any]:
    """items: [{filename, data}, ...] — filename may include relative folder path."""
    ok: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for it in items:
        fn = it.get("filename") or "upload.bin"
        data = it.get("data") or b""
        try:
            ok.append(
                save_upload(
                    system_id,
                    bucket,
                    filename=fn,
                    data=data,
                    title=title or Path(fn.replace("\\", "/")).name,
                    tags=tags,
                    note=note,
                    preserve_tree=True,
                )
            )
        except Exception as e:
            errors.append({"filename": fn, "error": str(e)})
    return {"ok": True, "count": len(ok), "assets": ok, "errors": errors}


def resolve_file(system_id: str, bucket: str, rel: str) -> Path:
    if bucket not in BUCKETS:
        raise ValueError("bad bucket")
    base = _system_base(system_id) / bucket
    # prevent path escape
    target = (base / rel).resolve()
    if not str(target).lower().startswith(str(base.resolve()).lower()):
        raise PermissionError("path escape")
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(rel)
    return target


def resolve_thumb(system_id: str, rel: str) -> Path:
    base = _system_base(system_id)
    # find original under images
    src = (base / "images" / rel).resolve()
    img_root = (base / "images").resolve()
    if not str(src).lower().startswith(str(img_root).lower()):
        raise PermissionError("path escape")
    if not src.exists():
        raise FileNotFoundError(rel)
    t = make_thumb(system_id, src, rel)
    if t and t.exists():
        return t
    return src


def index_source_skills(system_id: str, source_path: str | None = None, *, limit: int = 500) -> dict[str, Any]:
    """Scan source tree for SKILL.md and register catalog entries under skills/."""
    meta = ensure_system(system_id)
    src = Path(source_path or meta.get("source_path") or "")
    if not src.exists():
        raise FileNotFoundError(str(src))
    base = _system_base(system_id)
    catalog_dir = base / "skills" / "_catalog"
    catalog_dir.mkdir(parents=True, exist_ok=True)
    found = []
    for skill_md in src.rglob("SKILL.md"):
        if "node_modules" in skill_md.parts:
            continue
        parent = skill_md.parent
        name = parent.name
        rel_src = str(parent.relative_to(src)).replace("\\", "/") if src in parent.parents or parent == src else name
        try:
            text = skill_md.read_text(encoding="utf-8-sig", errors="replace")[:4000]
        except Exception:
            text = ""
        entry = {
            "name": name,
            "source_path": str(parent),
            "skill_md": str(skill_md),
            "rel": rel_src,
            "indexed": utcnow(),
            "preview": text[:500],
        }
        out = catalog_dir / f"{_safe_id(name)}.json"
        # avoid overwrite unique
        if out.exists():
            out = catalog_dir / f"{_safe_id(name)}-{_hash(str(parent))[:6]}.json"
        out.write_text(json.dumps(entry, indent=2, ensure_ascii=False), encoding="utf-8")
        found.append(entry)
        if len(found) >= limit:
            break
    summary = {
        "system_id": system_id,
        "source": str(src),
        "indexed": len(found),
        "catalog_dir": str(catalog_dir),
    }
    (base / "meta" / "skills-index.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return {"ok": True, **summary, "sample": found[:10]}


def index_source_prompts(system_id: str, source_path: str | None = None, *, limit: int = 300) -> dict[str, Any]:
    meta = ensure_system(system_id)
    src = Path(source_path or meta.get("source_path") or "")
    if not src.exists():
        raise FileNotFoundError(str(src))
    base = _system_base(system_id)
    dest = base / "prompts" / "_imported"
    dest.mkdir(parents=True, exist_ok=True)
    count = 0
    patterns = ["**/prompt-templates/**/*.json", "**/prompt-templates/**/*.md", "**/*prompt*.md"]
    seen = set()
    for pat in patterns:
        for f in src.glob(pat):
            if not f.is_file() or f.suffix.lower() not in PROMPT_EXT | {".json"}:
                continue
            key = str(f)
            if key in seen:
                continue
            seen.add(key)
            target = dest / f"{_safe_id(f.stem)}-{_hash(key)[:6]}{f.suffix.lower()}"
            try:
                shutil.copy2(f, target)
                count += 1
            except Exception:
                continue
            if count >= limit:
                break
        if count >= limit:
            break
    return {"ok": True, "imported": count, "dest": str(dest)}
