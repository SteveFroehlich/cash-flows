from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

import yaml


def _configure_offline_dependencies() -> None:
    import tldextract

    # Avoid runtime network fetches for public suffix data (compose uses network_mode: none).
    tldextract.TLDExtract(suffix_list_urls=())


_configure_offline_dependencies()

from detectors.custom_terms_detector import CustomTermsDetector
from detectors.presidio_detector import PresidioDetector
from detectors.regex_detector import RegexDetector
from detectors.replacements_detector import ReplacementsDetector
from detectors.types import DetectedEntity, merge_entities
from redactors.placeholder_redactor import AuditEntry, PlaceholderRedactor

SUPPORTED_EXTENSIONS = {".txt", ".md", ".csv"}
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "redaction-config.yaml"


def local_overlay_path(config_path: Path) -> Path:
    return config_path.with_name(f"{config_path.stem}.local{config_path.suffix}")


def _read_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config file must contain a mapping: {path}")
    return data


def _normalize_config(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "entities": list(data.get("entities") or []),
        "custom_terms": list(data.get("custom_terms") or []),
        "regex_patterns": list(data.get("regex_patterns") or []),
        "csv_redact_columns": list(data.get("csv_redact_columns") or []),
        "replacements": _normalize_replacements(data.get("replacements")),
    }


def _merge_configs(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key in ("entities", "custom_terms", "regex_patterns", "csv_redact_columns"):
        merged[key] = list(base.get(key) or []) + list(overlay.get(key) or [])
    merged["replacements"] = list(base.get("replacements") or []) + list(overlay.get("replacements") or [])
    return merged


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    config = _normalize_config(_read_yaml(path))
    overlay_path = local_overlay_path(path)
    if overlay_path.is_file():
        config = _merge_configs(config, _normalize_config(_read_yaml(overlay_path)))
    elif overlay_path.exists():
        raise ValueError(f"Local overlay path is not a file: {overlay_path}")
    return config



DetectorSet = tuple[PresidioDetector, RegexDetector, CustomTermsDetector, ReplacementsDetector]


def build_detectors(config: dict[str, Any]) -> DetectorSet:
    return (
        PresidioDetector(entities=config["entities"] or None),
        RegexDetector(patterns=config["regex_patterns"] or None),
        CustomTermsDetector(terms=config["custom_terms"]),
        ReplacementsDetector(replacements=config.get("replacements")),
    )


def detect_entities(
    text: str,
    config: dict[str, Any],
    detectors: DetectorSet | None = None,
) -> list[DetectedEntity]:
    presidio, regex, custom_terms, replacements = detectors or build_detectors(config)
    entities: list[DetectedEntity] = []
    entities.extend(presidio.detect(text))
    entities.extend(regex.detect(text))
    entities.extend(custom_terms.detect(text))
    entities.extend(replacements.detect(text))
    return merge_entities(entities)


def _normalize_replacements(raw: Any) -> list[dict[str, str]]:
    replacements: list[dict[str, str]] = []
    for item in raw or []:
        if not isinstance(item, dict):
            continue
        find = str(item.get("find") or "").strip()
        if not find or "replace" not in item:
            continue
        replace = item.get("replace")
        replacements.append({"find": find, "replace": "" if replace is None else str(replace)})
    return replacements


def redact_content(path: Path, text: str, config: dict[str, Any]) -> tuple[str, list[AuditEntry]]:
    redactor = PlaceholderRedactor()
    if path.suffix.lower() == ".csv" and config.get("csv_redact_columns"):
        return _redact_csv(text, config, redactor)
    entities = detect_entities(text, config)
    return redactor.redact(text, entities)


def _redact_csv(
    text: str,
    config: dict[str, Any],
    redactor: PlaceholderRedactor,
) -> tuple[str, list[AuditEntry]]:
    target_names = {name.casefold() for name in config["csv_redact_columns"]}
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return text, []

    headers = [column.lstrip("\ufeff").strip() for column in rows[0]]
    column_indexes = [index for index, name in enumerate(headers) if name.casefold() in target_names]
    if not column_indexes:
        return text, []

    detectors = build_detectors(config)
    audit: list[AuditEntry] = []
    for row_number, row in enumerate(rows[1:], start=2):
        for column_index in column_indexes:
            if column_index >= len(row) or not row[column_index]:
                continue
            cell = row[column_index]
            redacted_cell, entries = redactor.redact(cell, detect_entities(cell, config, detectors))
            row[column_index] = redacted_cell
            for entry in entries:
                entry.line_number = row_number + entry.line_number - 1
                audit.append(entry)

    output = io.StringIO()
    csv.writer(output, lineterminator="\n").writerows(rows)
    return output.getvalue(), audit


def collect_input_files(path: Path, recursive: bool) -> list[Path]:
    if path.is_file():
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {path}")
        return [path]

    if not path.is_dir():
        raise ValueError(f"Input path does not exist: {path}")

    pattern = "**/*" if recursive else "*"
    files = [
        candidate
        for candidate in path.glob(pattern)
        if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return sorted(files)
