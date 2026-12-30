#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from engine import collect_input_files, load_config, redact_content


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Local-only PII redaction CLI.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to redaction-config.yaml; a sibling .local.yaml overlay is merged when present",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    redact_parser = subparsers.add_parser("redact", help="Redact sensitive data from files")
    redact_parser.add_argument("input", type=Path, help="Input file or directory")
    redact_parser.add_argument("--out", type=Path, required=True, help="Output file or directory")
    redact_parser.add_argument(
        "--recursive",
        action="store_true",
        help="Recursively process supported files in a directory",
    )
    redact_parser.add_argument(
        "--audit",
        type=Path,
        help="Optional audit JSON output path",
    )

    scan_parser = subparsers.add_parser("scan", help="Scan for sensitive data without writing redacted files")
    scan_parser.add_argument("input", type=Path, help="Input file")
    scan_parser.add_argument("--audit", type=Path, required=True, help="Audit JSON output path")

    return parser


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _output_path(input_path: Path, source_file: Path, output: Path, multiple_inputs: bool) -> Path:
    if not multiple_inputs and output.suffix:
        return output
    relative = source_file.name if input_path.is_file() else source_file.relative_to(input_path)
    return output / relative


def _process_file(path: Path, config: dict) -> tuple[str, list[dict]]:
    redacted_text, audit_entries = redact_content(path, _read_text(path), config)
    return redacted_text, [entry.to_dict() for entry in audit_entries]


def run_redact(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    input_files = collect_input_files(args.input, args.recursive)
    if not input_files:
        print("No supported input files found.", file=sys.stderr)
        return 1

    combined_audit: list[dict] = []
    for source_file in input_files:
        redacted_text, audit_entries = _process_file(source_file, config)
        destination = _output_path(args.input, source_file, args.out, len(input_files) > 1)
        _write_text(destination, redacted_text)
        for entry in audit_entries:
            combined_audit.append({"file": str(source_file), **entry})

    if args.audit:
        _write_audit(args.audit, combined_audit)

    print(f"Redacted {len(input_files)} file(s) to {args.out}")
    return 0


def run_scan(args: argparse.Namespace) -> int:
    if not args.input.is_file():
        print("Scan requires a single input file.", file=sys.stderr)
        return 1

    config = load_config(args.config)
    _, audit_entries = _process_file(args.input, config)
    payload = [{"file": str(args.input), **entry} for entry in audit_entries]
    _write_audit(args.audit, payload)
    print(f"Wrote audit for {args.input} to {args.audit}")
    return 0


def _write_audit(path: Path, payload: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "redact":
        return run_redact(args)
    if args.command == "scan":
        return run_scan(args)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
