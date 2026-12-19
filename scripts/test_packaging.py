#!/usr/bin/env python3
"""Unit & package verification tests for gizlet/openrunic-tl2 (Python 3.9+ stdlib)."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

import pack  # noqa: E402


def match_detect_rules(root: Path, rules: list[dict]) -> list[tuple[int, Path]]:
    hits: list[tuple[int, Path]] = []
    for cand in [root, *root.rglob("*")]:
        if not cand.is_dir():
            continue
        rel_depth = 0 if cand == root else len(cand.relative_to(root).parts)
        if rel_depth > 5:
            continue
        for idx, rule in enumerate(rules):
            dirs = [d.casefold() for d in rule.get("dirs", [])]
            if dirs and cand.name.casefold() not in dirs:
                continue
            files = rule.get("files", [])
            if not all((cand / f).is_file() for f in files):
                continue
            ok = True
            for chk in rule.get("checks", []):
                fp = cand / chk["file"]
                sz = fp.stat().st_size
                if "min_bytes" in chk and sz < chk["min_bytes"]:
                    ok = False
                    break
                if "equals" in chk:
                    raw = fp.read_bytes()
                    off = chk.get("offset", 0)
                    want = chk["equals"].encode("utf-8")
                    if raw[off : off + len(want)] != want:
                        ok = False
                        break
            if ok:
                mount_src = cand / rule["root"] if "root" in rule else cand
                hits.append((idx, mount_src))
                break
    return hits


def verify_gzl(gzl_path: Path) -> None:
    with zipfile.ZipFile(gzl_path, "r") as zf:
        names = set(zf.namelist())
        assert names == {"CHECKSUMS", "NOTICE.md", "icon.png", "manifest.json"}, f"Unexpected entries: {names}"
        for info in zf.infolist():
            assert info.file_size < (1 << 32), f"ZIP64 entry: {info.filename}"
            assert not info.filename.startswith("Data/") and info.filename != "Data"

        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        assert manifest["schema"] == 5
        assert manifest["kind"] == "app"
        assert manifest["id"] == "io.gizlet.openrunic-tl2"
        assert manifest["category"] == "game"
        assert manifest["platform"] == "port"
        assert manifest["runner"] == "github.com/gizlet/openrunic"
        assert manifest["entry"] == "Data/PAKS/DATA.PAK"
        assert manifest["icon"] == "icon.png"
        assert "hosted" not in manifest
        assert "subcategories" not in manifest

        assets = manifest["assets"]
        assert len(assets) == 1
        a = assets[0]
        assert a["name"] == "gamedata"
        assert a["mount"] == "Data"
        assert a["kind"] == "dir"
        assert a["download"] is False
        assert a["required"] is True
        assert "size" not in a and "sha256" not in a
        assert len(a["detect"]) == 2

        chk_lines = zf.read("CHECKSUMS").decode("utf-8").strip().splitlines()
        assert len(chk_lines) == 3
        for line in chk_lines:
            digest, rel = line.split("  ", 1)
            got = hashlib.sha256(zf.read(rel)).hexdigest()
            assert got == digest, f"CHECKSUMS mismatch for {rel}"


class TestOpenRunicTl2Packaging(unittest.TestCase):
    GZL_PATH: Path | None = None

    def test_gizlet_toml_valid(self) -> None:
        doc = pack.load_toml(REPO_ROOT / "gizlet.toml")
        pack.validate_gizlet_toml(doc, REPO_ROOT)

    def test_pack_roundtrip_and_determinism(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d1 = Path(td) / "a"
            d2 = Path(td) / "b"
            p1 = pack.write_gzl(REPO_ROOT, d1)[0]
            p2 = pack.write_gzl(REPO_ROOT, d2)[0]
            self.assertEqual(p1.read_bytes(), p2.read_bytes())
            verify_gzl(p1)

    def test_detect_install_and_prepacked_layouts(self) -> None:
        doc = pack.load_toml(REPO_ROOT / "gizlet.toml")
        rules = doc["assets"][0]["detect"]

        def fake_install(base: Path, prepacked: bool = False) -> None:
            paks = base / "PAKS"
            paks.mkdir(parents=True)
            # Sparse files: sizes pass the min_bytes checks without writing real data.
            with open(paks / "DATA.PAK", "wb") as fh:
                fh.truncate(100_000_001)
            with open(paks / "DATA.PAK.MAN", "wb") as fh:
                fh.truncate(1_000_001)
            if prepacked:
                (base / ".openrunic").mkdir()
                (base / ".openrunic" / "pack.json").write_text("{}", encoding="utf-8")

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            # 1. Steam / GOG / copied install folder with a known name
            fake_install(td / "steam/Torchlight II")
            hits = match_detect_rules(td / "steam", rules)
            self.assertEqual(hits, [(0, td / "steam/Torchlight II")])

            # 2. OpenRunic pre-packed install under any folder name
            fake_install(td / "cards/my-arpg", prepacked=True)
            hits2 = match_detect_rules(td / "cards", rules)
            self.assertEqual(hits2, [(1, td / "cards/my-arpg")])

            # 3. Unknown folder without the pre-pack, or a truncated PAK, is ignored
            fake_install(td / "other/misc")
            (td / "tiny/Torchlight 2/PAKS").mkdir(parents=True)
            (td / "tiny/Torchlight 2/PAKS/DATA.PAK").write_bytes(b"x")
            (td / "tiny/Torchlight 2/PAKS/DATA.PAK.MAN").write_bytes(b"x")
            self.assertEqual(match_detect_rules(td / "other", rules), [])
            self.assertEqual(match_detect_rules(td / "tiny", rules), [])

    def test_optional_gzl_artifact(self) -> None:
        if self.GZL_PATH is not None:
            verify_gzl(self.GZL_PATH)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gzl", type=Path, default=None)
    args, rest = ap.parse_known_args()
    TestOpenRunicTl2Packaging.GZL_PATH = args.gzl
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestOpenRunicTl2Packaging)
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if res.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
