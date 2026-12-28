#!/usr/bin/env python3
"""Cross-platform SHA-256 checksum generator and verifier for Tauri bundle artifacts.

Uses only the Python standard library and writes deterministic LF-terminated
`<sha256>  <filename>` lines sorted by relative POSIX path.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Iterable

CHUNK_SIZE = 1024 * 1024  # 1 MiB


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def collect_files(base_dir: Path | None, explicit_files: list[str]) -> tuple[Path, list[Path]]:
    if explicit_files:
        root = base_dir.resolve() if base_dir is not None else Path.cwd().resolve()
        resolved: list[Path] = []
        missing: list[str] = []
        for raw in explicit_files:
            candidate = Path(raw)
            if not candidate.is_absolute() and base_dir is not None:
                candidate = base_dir / candidate
            candidate = candidate.resolve()
            if not candidate.is_file():
                missing.append(raw)
            else:
                resolved.append(candidate)
        if missing:
            raise FileNotFoundError(f"Missing artifact(s): {', '.join(missing)}")
        return root, resolved

    if base_dir is None:
        raise ValueError("Specify --dir <directory> or one or more file paths.")

    root = base_dir.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Bundle directory does not exist: {base_dir}")

    files = sorted(p for p in root.rglob("*") if p.is_file())
    if not files:
        raise FileNotFoundError(f"No files found in directory: {base_dir}")
    return root, files


def display_name(path: Path, root: Path, use_basename: bool) -> str:
    if use_basename:
        return path.name
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.name


def generate_entries(
    files: Iterable[Path],
    root: Path,
    use_basename: bool,
    exclude_paths: set[Path],
) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for path in files:
        if path.resolve() in exclude_paths:
            continue
        stat = path.stat()
        entries.append(
            {
                "filename": display_name(path, root, use_basename),
                "sha256": sha256_file(path),
                "size_bytes": stat.st_size,
            }
        )
    entries.sort(key=lambda item: str(item["filename"]))
    return entries


def parse_checksum_line(line: str, line_no: int) -> tuple[str, str]:
    parts = line.split("  ", 1)
    if len(parts) != 2:
        raise ValueError(f"Invalid checksum format on line {line_no}: expected '<sha256>  <filename>'")
    expected_hash, rel_name = parts
    expected_hash = expected_hash.strip().lower()
    if len(expected_hash) != 64 or any(c not in "0123456789abcdef" for c in expected_hash):
        raise ValueError(f"Invalid SHA-256 digest on line {line_no}")
    if not rel_name or "\\" in rel_name or "\x00" in rel_name:
        raise ValueError(f"Invalid filename on line {line_no}: {rel_name!r}")
    win_path = PureWindowsPath(rel_name)
    posix_path = PurePosixPath(rel_name)
    if (
        win_path.is_absolute()
        or win_path.drive
        or posix_path.is_absolute()
        or ".." in posix_path.parts
        or ".." in win_path.parts
    ):
        raise ValueError(f"Invalid filename on line {line_no}: {rel_name!r}")
    return expected_hash, rel_name


def verify_checksums(checksum_path: Path, base_dir: Path | None) -> int:
    if not checksum_path.is_file():
        print(f"ERROR: Checksum file not found: {checksum_path}", file=sys.stderr)
        return 1

    root = base_dir.resolve() if base_dir is not None else checksum_path.resolve().parent
    raw_lines = checksum_path.read_text(encoding="utf-8").splitlines()
    non_empty = [(idx + 1, line) for idx, line in enumerate(raw_lines) if line.strip()]
    if not non_empty:
        print(f"ERROR: Checksum file is empty: {checksum_path}", file=sys.stderr)
        return 1

    failures = 0
    for line_no, line in non_empty:
        try:
            expected_hash, rel_name = parse_checksum_line(line, line_no)
        except ValueError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            failures += 1
            continue

        target = (root / rel_name).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            print(f"ERROR: Path escapes bundle root on line {line_no}: {rel_name!r}", file=sys.stderr)
            failures += 1
            continue

        if not target.is_file():
            print(f"MISSING: {rel_name}", file=sys.stderr)
            failures += 1
            continue

        actual_hash = sha256_file(target)
        size_bytes = target.stat().st_size
        if actual_hash != expected_hash:
            print(
                f"MISMATCH: {rel_name} expected={expected_hash} actual={actual_hash}",
                file=sys.stderr,
            )
            failures += 1
        else:
            print(f"OK: {rel_name} ({size_bytes} bytes) {actual_hash}")

    if failures:
        print(f"Verification failed: {failures} error(s).", file=sys.stderr)
        return 1

    print(f"Verified {len(non_empty)} artifact(s) successfully.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate or verify deterministic LF SHA-256 checksums for bundle artifacts."
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=None,
        help="Staging or bundle directory (used to scan files in generate mode, or resolve paths in --verify mode).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Write `<sha256>  <filename>` lines with LF newlines to this file (stdout if omitted).",
    )
    parser.add_argument(
        "--manifest-json",
        type=Path,
        default=None,
        help="Optional path to write JSON manifest containing filename, sha256, and size_bytes.",
    )
    parser.add_argument(
        "--verify",
        type=Path,
        default=None,
        help="Verify mode: validate SHA-256 digests listed in this checksum file.",
    )
    parser.add_argument(
        "--basename",
        action="store_true",
        help="Record only the file basename instead of the path relative to --dir.",
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Optional explicit list of artifact file paths to hash.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.verify is not None:
        return verify_checksums(args.verify, args.dir)

    try:
        root, files = collect_files(args.dir, args.files)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    exclude_paths: set[Path] = set()
    if args.output is not None:
        exclude_paths.add(args.output.resolve())
    if args.manifest_json is not None:
        exclude_paths.add(args.manifest_json.resolve())

    entries = generate_entries(files, root, args.basename, exclude_paths)
    if not entries:
        print("ERROR: No artifact files remain after excluding output paths.", file=sys.stderr)
        return 1

    lines = [f"{item['sha256']}  {item['filename']}" for item in entries]
    content = "\n".join(lines) + "\n"

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
    else:
        sys.stdout.write(content)

    for item in entries:
        print(f"HASHED: {item['filename']} ({item['size_bytes']} bytes) {item['sha256']}")

    if args.manifest_json is not None:
        args.manifest_json.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "algorithm": "sha256",
            "count": len(entries),
            "artifacts": entries,
        }
        with args.manifest_json.open("w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
