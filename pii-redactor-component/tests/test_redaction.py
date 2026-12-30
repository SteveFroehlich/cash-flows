from __future__ import annotations

import csv
import io
import json
import shutil
from pathlib import Path

import pytest

from detectors.replacements_detector import ReplacementsDetector
from detectors.types import merge_entities
from engine import detect_entities, load_config, local_overlay_path
from redact_cli import main
from redactors.placeholder_redactor import PlaceholderRedactor

FIXTURES_DIR = Path(__file__).parent / "fixtures"
SAMPLE_FIXTURE = FIXTURES_DIR / "sample.md"
BANK_CSV_FIXTURE = FIXTURES_DIR / "sample_bank.csv"

RAW_VALUES = [
    "Jordan Hale",
    "jordan.hale@example.com",
    "(415) 555-0199",
    "742 Evergreen Terrace",
    "Acme Analytics LLC",
    "123456789012",
    "https://internal.acme.example/onboarding",
    "192.168.0.44",
    "March 4, 2024",
    "Nightjar",
]


@pytest.fixture
def config():
    return load_config(Path(__file__).resolve().parents[1] / "redaction-config.yaml")


@pytest.fixture
def sample_text():
    return SAMPLE_FIXTURE.read_text(encoding="utf-8")


def test_fixture_detects_sensitive_values(config, sample_text):
    entities = detect_entities(sample_text, config)
    redactor = PlaceholderRedactor()
    redacted, _audit = redactor.redact(sample_text, entities)

    for value in RAW_VALUES:
        assert value not in redacted


def test_placeholders_are_consistent(config, sample_text):
    entities = detect_entities(sample_text, config)
    redactor = PlaceholderRedactor()
    redacted, _audit = redactor.redact(sample_text, entities)

    assert redacted.count("[PERSON_1]") >= 2
    assert redacted.count("[EMAIL_1]") == 1
    assert redacted.count("[ACCOUNT_1]") >= 2


def test_audit_does_not_contain_raw_pii(config, sample_text, tmp_path):
    entities = detect_entities(sample_text, config)
    redactor = PlaceholderRedactor()
    _redacted, audit_entries = redactor.redact(sample_text, entities)
    audit_payload = [entry.to_dict() for entry in audit_entries]
    audit_blob = json.dumps(audit_payload)

    for value in RAW_VALUES:
        assert value not in audit_blob

    for entry in audit_payload:
        if entry["detector"] == "replacements":
            assert entry["replacement"]
        else:
            assert entry["replacement"].startswith("[")
        assert entry["line_number"] >= 1


def test_redact_command_writes_output_without_modifying_source(tmp_path):
    source_dir = tmp_path / "private-data"
    output_dir = tmp_path / "redacted"
    audit_path = tmp_path / "audit.json"
    source_dir.mkdir()
    destination = source_dir / "sample.md"
    shutil.copy(SAMPLE_FIXTURE, destination)
    original = destination.read_text(encoding="utf-8")

    exit_code = main(
        [
            "redact",
            str(source_dir),
            "--out",
            str(output_dir),
            "--recursive",
            "--audit",
            str(audit_path),
        ]
    )

    assert exit_code == 0
    assert destination.read_text(encoding="utf-8") == original

    redacted = (output_dir / "sample.md").read_text(encoding="utf-8")
    for value in RAW_VALUES:
        assert value not in redacted

    audit_blob = audit_path.read_text(encoding="utf-8")
    for value in RAW_VALUES:
        assert value not in audit_blob


def test_csv_redacts_only_description_column(tmp_path):
    source_file = tmp_path / "sample_bank.csv"
    output_dir = tmp_path / "redacted"
    shutil.copy(BANK_CSV_FIXTURE, source_file)
    original = source_file.read_text(encoding="utf-8")
    original_rows = list(csv.reader(io.StringIO(original)))

    exit_code = main(["redact", str(source_file), "--out", str(output_dir)])

    assert exit_code == 0
    assert source_file.read_text(encoding="utf-8") == original

    redacted_rows = list(csv.reader((output_dir / "sample_bank.csv").read_text(encoding="utf-8").splitlines()))
    assert len(redacted_rows) == len(original_rows)
    assert [len(row) for row in redacted_rows] == [len(row) for row in original_rows]

    description_index = original_rows[0].index("Description")
    for original_row, redacted_row in zip(original_rows, redacted_rows):
        for index, (original_value, redacted_value) in enumerate(zip(original_row, redacted_row)):
            if index == description_index:
                continue
            assert redacted_value == original_value

    description_text = " ".join(row[description_index] for row in redacted_rows[1:])
    assert "Jordan Hale" not in description_text
    assert "jordan.hale@example.com" not in description_text
    assert "123456789012" not in description_text


def test_scan_command_writes_audit_only(tmp_path):
    source_file = tmp_path / "sample.md"
    audit_path = tmp_path / "audit.json"
    shutil.copy(SAMPLE_FIXTURE, source_file)

    exit_code = main(["scan", str(source_file), "--audit", str(audit_path)])

    assert exit_code == 0
    audit_blob = audit_path.read_text(encoding="utf-8")
    for value in RAW_VALUES:
        assert value not in audit_blob


def _redact_with_replacements(text: str, replacements: list[dict[str, str]]) -> str:
    detector = ReplacementsDetector(replacements)
    redactor = PlaceholderRedactor()
    redacted, _audit = redactor.redact(text, merge_entities(detector.detect(text)))
    return redacted


def test_replacements_use_configured_text():
    redacted = _redact_with_replacements(
        "Payment to Example Bank card. Example Village water bill.",
        [
            {"find": "Example Bank", "replace": "bank"},
            {"find": "Example Village", "replace": "Village"},
        ],
    )

    assert "Example Bank" not in redacted
    assert "Example Village" not in redacted
    assert "Payment to bank card." in redacted
    assert "Village water bill." in redacted


def test_replacements_are_case_insensitive():
    redacted = _redact_with_replacements(
        "EXAMPLE BANK transfer and Bank of America payment",
        [
            {"find": "Example Bank", "replace": "bank"},
            {"find": "Bank of America", "replace": "bank"},
        ],
    )

    assert redacted == "bank transfer and bank payment"


def test_replacements_do_not_match_inside_underscored_tokens():
    redacted = _redact_with_replacements(
        "EXAMPLE_BANK_TRANSFER and Example Bank card",
        [{"find": "Example Bank", "replace": "bank"}],
    )

    assert redacted == "EXAMPLE_BANK_TRANSFER and bank card"


def test_replacement_wins_over_overlapping_presidio():
    config = {
        "entities": ["LOCATION"],
        "custom_terms": [],
        "regex_patterns": [],
        "csv_redact_columns": [],
        "replacements": [{"find": "Example Village Heights", "replace": "Village"}],
    }
    text = "Paid Example Village Heights"

    entities = detect_entities(text, config)
    redacted, _audit = PlaceholderRedactor().redact(text, entities)

    assert "Example Village Heights" not in redacted
    assert redacted == "Paid Village"


def test_longer_replacement_wins_when_rules_overlap():
    redacted = _redact_with_replacements(
        "Bank of America",
        [
            {"find": "Bank", "replace": "org"},
            {"find": "Bank of America", "replace": "bank"},
        ],
    )

    assert redacted == "bank"


def test_csv_applies_configured_replacements(tmp_path):
    source_file = tmp_path / "bank.csv"
    source_file.write_text(
        "Details,Posting Date,Description,Amount,Type,Balance,Check or Slip #\n"
        'DEBIT,08/15/2024,"Payment to Example Bank card",-10.00,LOAN_PMT,1.00,\n'
        'DEBIT,08/16/2024,"Example Village bill",-5.00,BILLPAY,1.00,\n',
        encoding="utf-8",
    )
    config_path = tmp_path / "redaction-config.yaml"
    config_path.write_text(
        "entities: []\n"
        "custom_terms: []\n"
        "regex_patterns: []\n"
        "csv_redact_columns:\n"
        "  - Description\n"
        "replacements:\n"
        "  - find: Example Bank\n"
        "    replace: bank\n"
        "  - find: Example Village\n"
        "    replace: Village\n",
        encoding="utf-8",
    )
    output_dir = tmp_path / "redacted"

    exit_code = main(
        ["--config", str(config_path), "redact", str(source_file), "--out", str(output_dir)]
    )

    assert exit_code == 0
    redacted = (output_dir / "bank.csv").read_text(encoding="utf-8")
    assert "Example Bank" not in redacted
    assert "Example Village" not in redacted
    assert "Payment to bank card" in redacted
    assert "Village bill" in redacted


def test_load_config_merges_local_overlay(tmp_path):
    config_path = tmp_path / "redaction-config.yaml"
    config_path.write_text(
        "entities:\n"
        "  - PERSON\n"
        "custom_terms:\n"
        "  - Nightjar\n"
        "regex_patterns: []\n"
        "csv_redact_columns:\n"
        "  - Description\n"
        "replacements: []\n",
        encoding="utf-8",
    )
    overlay_path = local_overlay_path(config_path)
    overlay_path.write_text(
        "custom_terms:\n"
        "  - Example Household Term\n"
        "replacements:\n"
        "  - find: Example Bank\n"
        "    replace: bank\n",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config["entities"] == ["PERSON"]
    assert config["custom_terms"] == ["Nightjar", "Example Household Term"]
    assert config["csv_redact_columns"] == ["Description"]
    assert config["replacements"] == [{"find": "Example Bank", "replace": "bank"}]


def test_load_config_works_without_local_overlay(tmp_path):
    config_path = tmp_path / "redaction-config.yaml"
    config_path.write_text(
        "entities:\n"
        "  - PERSON\n"
        "custom_terms: []\n"
        "regex_patterns: []\n"
        "csv_redact_columns:\n"
        "  - Description\n"
        "replacements: []\n",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config["custom_terms"] == []
    assert config["replacements"] == []
    assert not local_overlay_path(config_path).exists()
