from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from detectors.types import DetectedEntity

PLACEHOLDER_TYPES = {
    "PERSON": "PERSON",
    "EMAIL_ADDRESS": "EMAIL",
    "PHONE_NUMBER": "PHONE",
    "LOCATION": "LOCATION",
    "DATE_TIME": "DATE",
    "ORGANIZATION": "ORGANIZATION",
    "URL": "URL",
    "IP_ADDRESS": "IP",
    "CUSTOM_TERM": "CUSTOM",
    "ACCOUNT_NUMBER": "ACCOUNT",
}


@dataclass
class AuditEntry:
    entity_type: str
    confidence: float
    line_number: int
    replacement: str
    detector: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_type": self.entity_type,
            "confidence": round(self.confidence, 4),
            "line_number": self.line_number,
            "replacement": self.replacement,
            "detector": self.detector,
        }


class PlaceholderRedactor:
    def __init__(self) -> None:
        self._counters: dict[str, int] = defaultdict(int)
        self._mapping: dict[tuple[str, str], str] = {}

    def redact(self, text: str, entities: list[DetectedEntity]) -> tuple[str, list[AuditEntry]]:
        if not entities:
            return text, []

        line_starts = _line_starts(text)
        audit: list[AuditEntry] = []
        redacted = text

        for entity in sorted(entities, key=lambda item: (item.start, item.end), reverse=True):
            original = text[entity.start : entity.end]
            placeholder = self._placeholder_for(entity, original)
            redacted = redacted[: entity.start] + placeholder + redacted[entity.end :]
            audit.append(
                AuditEntry(
                    entity_type=entity.entity_type,
                    confidence=entity.score,
                    line_number=_line_number(entity.start, line_starts),
                    replacement=placeholder,
                    detector=entity.detector,
                )
            )

        audit.reverse()
        return redacted, audit

    def _placeholder_for(self, entity: DetectedEntity, value: str) -> str:
        if entity.replacement is not None:
            return entity.replacement
        normalized_type = PLACEHOLDER_TYPES.get(entity.entity_type, entity.entity_type.upper())
        key = (normalized_type, value)
        if key not in self._mapping:
            self._counters[normalized_type] += 1
            self._mapping[key] = f"[{normalized_type}_{self._counters[normalized_type]}]"
        return self._mapping[key]


def _line_starts(text: str) -> list[int]:
    starts = [0]
    for index, char in enumerate(text):
        if char == "\n":
            starts.append(index + 1)
    return starts


def _line_number(offset: int, line_starts: list[int]) -> int:
    line = 1
    for start in line_starts[1:]:
        if offset < start:
            break
        line += 1
    return line
