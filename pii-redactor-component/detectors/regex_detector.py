from __future__ import annotations

import re
from typing import Any

from detectors.types import DetectedEntity

DEFAULT_REGEX_PATTERNS: list[dict[str, Any]] = [
    {
        "name": "phone_number",
        "pattern": r"\b(?:\+1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}\b",
        "score": 0.8,
    },
    {
        "name": "url",
        "pattern": r"https?://[^\s<>\"']+",
        "score": 0.85,
    },
    {
        "name": "ip_address",
        "pattern": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
        "score": 0.85,
    },
    {
        "name": "email_address",
        "pattern": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
        "score": 0.85,
    },
]


class RegexDetector:
    def __init__(self, patterns: list[dict[str, Any]] | None = None) -> None:
        merged_patterns = _merge_patterns(patterns)
        self._patterns: list[tuple[str, re.Pattern[str], float]] = []
        for entry in merged_patterns:
            self._patterns.append(
                (
                    str(entry["name"]).upper(),
                    re.compile(str(entry["pattern"])),
                    float(entry.get("score", 0.75)),
                )
            )

    def detect(self, text: str) -> list[DetectedEntity]:
        entities: list[DetectedEntity] = []
        for entity_type, pattern, score in self._patterns:
            for match in pattern.finditer(text):
                entities.append(
                    DetectedEntity(
                        entity_type=entity_type,
                        start=match.start(),
                        end=match.end(),
                        score=score,
                        detector="regex",
                    )
                )
        return entities


def _merge_patterns(patterns: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    if not patterns:
        return DEFAULT_REGEX_PATTERNS

    by_name = {str(entry["name"]): entry for entry in DEFAULT_REGEX_PATTERNS}
    for entry in patterns:
        by_name[str(entry["name"])] = entry
    return list(by_name.values())
