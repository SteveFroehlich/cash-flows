from __future__ import annotations

import re

from detectors.types import DetectedEntity


class ReplacementsDetector:
    def __init__(self, replacements: list[dict[str, str]] | None = None) -> None:
        rules: list[tuple[str, str, re.Pattern[str]]] = []
        for item in replacements or []:
            find = item["find"]
            replace = item["replace"]
            pattern = re.compile(
                r"(?<![A-Za-z0-9_])" + re.escape(find) + r"(?![A-Za-z0-9_])",
                re.IGNORECASE,
            )
            rules.append((find, replace, pattern))
        rules.sort(key=lambda rule: len(rule[0]), reverse=True)
        self._rules = rules

    def detect(self, text: str) -> list[DetectedEntity]:
        entities: list[DetectedEntity] = []
        for _find, replace, pattern in self._rules:
            for match in pattern.finditer(text):
                entities.append(
                    DetectedEntity(
                        entity_type="REPLACEMENT",
                        start=match.start(),
                        end=match.end(),
                        score=1.0,
                        detector="replacements",
                        replacement=replace,
                    )
                )
        return entities
