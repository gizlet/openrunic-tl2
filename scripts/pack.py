#!/usr/bin/env python3
"""Deterministic Schema 5 zero-binary .gzl packager for gizlet/openrunic-tl2.

Uses Python 3.9+ standard library only. Emits:
  dist/<id>-<version>-<target>-<tier>.gzl
containing manifest.json, icon.png, NOTICE.md, and CHECKSUMS.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import struct
import sys
import zipfile
from pathlib import Path
from typing import Any

try:
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:
    tomllib = None  # type: ignore[assignment]


FIXED_ZIP_DATE = (1980, 1, 1, 0, 0, 0)
FORBIDDEN_MANIFEST_FIELDS = {
    "subcategories",
    "tags",
    "cover",
    "screenshots",
    "about",
    "controls",
    "license",
    "publish",
    "hosted",
    "links",
}


def _strip_comment(line: str) -> str:
    in_str = False
    esc = False
    out = []
    for ch in line:
        if esc:
            out.append(ch)
            esc = False
            continue
        if ch == "\\" and in_str:
            out.append(ch)
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            out.append(ch)
            continue
        if ch == "#" and not in_str:
            break
        out.append(ch)
    return "".join(out).strip()


def _split_top_level(s: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    depth = 0
    in_str = False
    esc = False
    for ch in s:
        if esc:
            cur.append(ch)
            esc = False
            continue
        if ch == "\\" and in_str:
            cur.append(ch)
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            cur.append(ch)
            continue
        if not in_str:
            if ch in "[{":
                depth += 1
            elif ch in "]}":
                depth -= 1
            elif ch == sep and depth == 0:
                part = "".join(cur).strip()
                if part:
                    parts.append(part)
                cur = []
                continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_value(raw: str) -> Any:
    raw = raw.strip()
    if raw.startswith('"') and raw.endswith('"'):
        return json.loads(raw)
    if raw == "true":
        return True
    if raw == "false":
        return False
    if re.fullmatch(r"-?\d+", raw):
        return int(raw)
    if raw.startswith("[") and raw.endswith("]"):
        inner = raw[1:-1].strip()
        if not inner:
            return []
        return [_parse_value(x) for x in _split_top_level(inner, ",")]
    if raw.startswith("{") and raw.endswith("}"):
        inner = raw[1:-1].strip()
        obj: dict[str, Any] = {}
        if not inner:
            return obj
        for item in _split_top_level(inner, ","):
            k, v = item.split("=", 1)
            k = k.strip().strip('"')
            obj[k] = _parse_value(v)
        return obj
    raise ValueError(f"Unsupported TOML value: {raw!r}")


def load_toml(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if tomllib is not None:
        return tomllib.loads(data.decode("utf-8"))

    # Minimal stdlib fallback parser for Python 3.9/3.10 covering gizlet.toml syntax.
    doc: dict[str, Any] = {}
    cur: dict[str, Any] = doc
    lines = data.decode("utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = _strip_comment(lines[i])
        i += 1
        if not line:
            continue
        if line.startswith("[[") and line.endswith("]]"):
            keys = [k.strip() for k in line[2:-2].split(".")]
            target: Any = doc
            for k in keys[:-1]:
                val = target.setdefault(k, [])
                target = val[-1] if isinstance(val, list) else val
            arr = target.setdefault(keys[-1], [])
            new_tbl: dict[str, Any] = {}
            arr.append(new_tbl)
            cur = new_tbl
            continue
        if line.startswith("[") and line.endswith("]"):
            keys = [k.strip() for k in line[1:-1].split(".")]
            target = doc
            for k in keys:
                val = target.setdefault(k, {})
                target = val[-1] if isinstance(val, list) else val
            cur = target
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            k = k.strip().strip('"')
            v = v.strip()
            # Join multi-line arrays
            while v.count("[") > v.count("]") and i < len(lines):
                nxt = _strip_comment(lines[i])
                i += 1
                if nxt:
                    v += " " + nxt
            cur[k] = _parse_value(v)
            continue
        raise ValueError(f"Unexpected TOML line: {line!r}")
    return doc


def image_dimensions(path: Path) -> tuple[int, int, str]:
    raw = path.read_bytes()
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24:
        w, h = struct.unpack(">II", raw[16:24])
        return w, h, "png"
    if raw[:2] == b"\xff\xd8":
        pos = 2
        while pos + 4 <= len(raw):
            if raw[pos] != 0xFF:
                break
            while pos < len(raw) and raw[pos] == 0xFF:
                pos += 1
            if pos >= len(raw):
                break
            marker = raw[pos]
            pos += 1
            if marker in (0xD8, 0xD9):
                continue
            if pos + 2 > len(raw):
                break
            seg_len = struct.unpack(">H", raw[pos : pos + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3) and pos + 7 <= len(raw):
                h, w = struct.unpack(">HH", raw[pos + 3 : pos + 7])
                return w, h, "jpeg"
            pos += seg_len
    raise ValueError(f"Unsupported or corrupt image format: {path}")


def validate_gizlet_toml(doc: dict[str, Any], repo_root: Path) -> None:
    assert "hosted" not in doc, "GitHub-published repo must NOT set hosted in gizlet.toml"
    assert doc.get("kind") == "app", f"Expected kind='app', got {doc.get('kind')!r}"
    assert doc.get("category") == "game", f"Expected category='game', got {doc.get('category')!r}"
    assert doc.get("platform") == "port", f"Expected platform='port', got {doc.get('platform')!r}"
    assert doc.get("runtime") == 1, f"Expected runtime=1, got {doc.get('runtime')!r}"

    app_id = doc["id"]
    assert re.fullmatch(r"[a-z0-9_-]+(\.[a-z0-9_-]+)+", app_id) and len(app_id) <= 128

    desc = doc["description"]
    assert 1 <= len(desc) <= 500, f"description length {len(desc)} out of range"
    for lang, val in doc.get("descriptions", {}).items():
        assert 1 <= len(val) <= 500, f"descriptions.{lang} length {len(val)} out of range"

    for idx, ctrl in enumerate(doc.get("controls", [])):
        assert ctrl["button"] in {"dpad", "a", "b", "x", "y", "l", "r", "start", "select"}
        assert len(ctrl["action"]) <= 60, f"controls[{idx}].action too long ({len(ctrl['action'])})"
        for lang, val in ctrl.get("actions", {}).items():
            assert len(val) <= 60, f"controls[{idx}].actions.{lang} too long ({len(val)})"

    # Artwork checks
    icon_p = repo_root / doc["icon"]
    iw, ih, _ = image_dimensions(icon_p)
    assert iw == ih and iw >= 256, f"icon must be square >= 256x256, got {iw}x{ih}"
    assert icon_p.stat().st_size <= 10 * 1024 * 1024

    cover_p = repo_root / doc["cover"]
    cw, ch, _ = image_dimensions(cover_p)
    assert cw >= 1280 and ch >= 720 and abs((cw / ch) - (16 / 9)) < 0.02, f"cover must be 16:9 >= 1280x720, got {cw}x{ch}"

    shots = doc.get("screenshots", [])
    assert 1 <= len(shots) <= 8
    for s in shots:
        sp = repo_root / s
        sw, sh, _ = image_dimensions(sp)
        assert sw >= 1024 and sh >= 768 and abs((sw / sh) - (4 / 3)) < 0.02, f"screenshot {s} must be 4:3 >= 1024x768, got {sw}x{sh}"

    for lang, rel in doc.get("about", {}).items():
        assert (repo_root / rel).is_file(), f"missing about.{lang}: {rel}"

    # Assets & detect checks
    assets = doc.get("assets", [])
    assert len(assets) == 1
    asset = assets[0]
    assert asset["name"] == "gamedata"
    assert asset["kind"] == "dir"
    assert asset["mount"] == "Data"
    assert asset["download"] is False
    assert asset["required"] is True
    assert len(asset["title"]) <= 80
    for lang, val in asset.get("titles", {}).items():
        assert len(val) <= 80, f"assets.titles.{lang} too long"
    rules = asset.get("detect", [])
    assert 1 <= len(rules) <= 4
    for r in rules:
        files = r.get("files", [])
        assert 1 <= len(files) <= 16
        assert len(r.get("dirs", [])) <= 8
        for chk in r.get("checks", []):
            assert chk["file"] in files, f"check.file {chk['file']!r} must be listed in files"

    # Packages checks
    pkgs = doc.get("packages", [])
    assert len(pkgs) >= 1
    for pkg in pkgs:
        assert pkg["runner"] == "github.com/gizlet/openrunic", f"unexpected runner: {pkg.get('runner')!r}"
        assert pkg["entry"].startswith("Data/"), f"entry must start with 'Data/' for mount='Data', got {pkg['entry']!r}"
        assert "gamedata" in pkg.get("assets", [])


def build_manifest(doc: dict[str, Any], pkg: dict[str, Any]) -> dict[str, Any]:
    assets_by_name = {a["name"]: a for a in doc.get("assets", [])}
    pkg_assets = []
    for name in pkg.get("assets", []):
        src = assets_by_name[name]
        entry: dict[str, Any] = {
            "name": src["name"],
            "mount": src["mount"],
            "kind": src["kind"],
            "download": src["download"],
            "required": src["required"],
        }
        if "title" in src:
            entry["title"] = src["title"]
        if "titles" in src:
            entry["titles"] = src["titles"]
        if "detect" in src:
            entry["detect"] = src["detect"]
        assert "size" not in entry and "sha256" not in entry
        pkg_assets.append(entry)

    manifest: dict[str, Any] = {
        "schema": 5,
        "kind": doc["kind"],
        "id": doc["id"],
        "name": doc["name"],
        "version": doc["version"],
        "category": doc["category"],
        "platform": doc["platform"],
        "description": doc["description"],
        "color": doc["color"],
        "runtime": doc["runtime"],
        "icon": "icon.png",
        "target": pkg["target"],
        "tier": pkg["tier"],
        "runner": pkg["runner"],
        "entry": pkg["entry"],
        "assets": pkg_assets,
    }
    if "names" in doc:
        manifest["names"] = doc["names"]
    if "descriptions" in doc:
        manifest["descriptions"] = doc["descriptions"]
    if pkg.get("args"):
        manifest["args"] = pkg["args"]

    bad = FORBIDDEN_MANIFEST_FIELDS.intersection(manifest.keys())
    assert not bad, f"Forbidden Store-only fields in manifest.json: {bad}"
    return manifest


def write_gzl(repo_root: Path, out_dir: Path) -> list[Path]:
    doc = load_toml(repo_root / "gizlet.toml")
    validate_gizlet_toml(doc, repo_root)

    icon_bytes = (repo_root / doc["icon"]).read_bytes()
    notice_bytes = (repo_root / "NOTICE.md").read_bytes()

    out_dir.mkdir(parents=True, exist_ok=True)
    emitted: list[Path] = []

    for pkg in doc["packages"]:
        manifest = build_manifest(doc, pkg)
        manifest_bytes = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

        files: dict[str, bytes] = {
            "NOTICE.md": notice_bytes,
            "icon.png": icon_bytes,
            "manifest.json": manifest_bytes,
        }
        # Ensure zero collision with mount="Data"
        for rel in files:
            assert rel != "Data" and not rel.startswith("Data/"), f"Mount collision: {rel}"

        checksum_lines = [
            f"{hashlib.sha256(files[rel]).hexdigest()}  {rel}\n"
            for rel in sorted(files)
        ]
        files["CHECKSUMS"] = "".join(checksum_lines).encode("utf-8")

        fname = f"{doc['id']}-{doc['version']}-{pkg['target']}-{pkg['tier']}.gzl"
        out_path = out_dir / fname
        if out_path.exists():
            out_path.unlink()

        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=False) as zf:
            for rel in sorted(files):
                zi = zipfile.ZipInfo(rel, date_time=FIXED_ZIP_DATE)
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.create_system = 3
                zi.external_attr = (stat.S_IFREG | 0o644) << 16
                zf.writestr(zi, files[rel])

        emitted.append(out_path)
    return emitted


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build Schema 5 zero-binary .gzl package for openrunic-tl2.")
    ap.add_argument("--out-dir", type=Path, default=Path("dist"))
    args = ap.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    out_dir = args.out_dir if args.out_dir.is_absolute() else (repo_root / args.out_dir)
    emitted = write_gzl(repo_root, out_dir)
    for p in emitted:
        print(f"Packaged {p} ({p.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
