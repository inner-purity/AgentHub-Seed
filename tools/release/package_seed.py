#!/usr/bin/env python3
"""Build an immutable-style AgentHub Seed release archive from the current tree.

The archive contains Seed core only; user project data under projects/* is never
packaged. Outputs are written to dist/ by default:
  AgentHub-Seed-<seedVersion>.zip
  seed-release.json
  SHA256SUMS.txt
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXCLUDED_DIRS = {".git", "dist", "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "node_modules"}


def should_include(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    parts = rel.parts
    if not parts:
        return False
    if any(part in EXCLUDED_DIRS for part in parts):
        return False
    if parts[0] == ".github":
        return False
    if parts[0] == "projects":
        return rel.as_posix() == "projects/.gitkeep"
    # Hub-level sharing graph is user data (project names / relationships), not Seed core.
    if rel.as_posix() == "sharing.yaml":
        return False
    if path.suffix.lower() in {".pyc", ".pyo", ".log", ".bak"}:
        return False
    return path.is_file()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build AgentHub Seed release assets")
    parser.add_argument("--out", default=str(ROOT / "dist"), help="output directory (default: <Seed>/dist)")
    parser.add_argument("--check-tag", default="", help="fail unless tag equals seed-v<seedVersion>")
    args = parser.parse_args()

    manifest_path = ROOT / "seed.json"
    if not manifest_path.is_file():
        print(f"missing {manifest_path}", file=sys.stderr)
        return 2
    seed = json.loads(manifest_path.read_text(encoding="utf-8"))
    version = str(seed.get("seedVersion") or "").strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?", version):
        print(f"invalid seedVersion: {version!r} (expected SemVer)", file=sys.stderr)
        return 2
    release_tag = f"seed-v{version}"
    if args.check_tag and args.check_tag != release_tag:
        print(f"tag mismatch: git tag {args.check_tag!r} != manifest {release_tag!r}", file=sys.stderr)
        return 2
    if not isinstance(seed.get("contractVersion"), int):
        print("seed.json must contain an integer contractVersion", file=sys.stderr)
        return 2
    if not isinstance(seed.get("features"), list):
        print("seed.json must contain a features array", file=sys.stderr)
        return 2

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    asset_name = f"AgentHub-Seed-{version}.zip"
    zip_path = out_dir / asset_name
    top_name = f"AgentHub-Seed-{version}"

    files = sorted((p for p in ROOT.rglob("*") if should_include(p)), key=lambda p: p.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in files:
            arcname = f"{top_name}/{path.relative_to(ROOT).as_posix()}"
            zf.write(path, arcname)

    digest = sha256_file(zip_path)
    size = zip_path.stat().st_size
    release = dict(seed)
    release.update({
        "releaseTag": release_tag,
        "asset": asset_name,
        "sha256": digest,
        "size": size,
        "generatedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
    })
    manifest_asset = out_dir / "seed-release.json"
    manifest_asset.write_text(json.dumps(release, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    sums = out_dir / "SHA256SUMS.txt"
    sums.write_text(f"{digest}  {asset_name}\n{sha256_file(manifest_asset)}  seed-release.json\n", encoding="utf-8")

    print(json.dumps({
        "ok": True,
        "name": seed.get("name"),
        "seedVersion": version,
        "contractVersion": seed.get("contractVersion"),
        "releaseTag": release_tag,
        "asset": str(zip_path),
        "size": size,
        "sha256": digest,
        "files": len(files),
        "manifest": str(manifest_asset),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
