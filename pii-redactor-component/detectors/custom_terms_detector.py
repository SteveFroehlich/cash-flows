from __future__ import annotations

from detectors.types import DetectedEntity


class CustomTermsDetector:
    def __init__(self, terms: list[str] | None = None) -> None:
        self._terms = sorted({term for term in (terms or []) if term}, key=len, reverse=True)

    def detect(self, text: str) -> list[DetectedEntity]:
        entities: list[DetectedEntity] = []
        for term in self._terms:
            start = 0
            while True:
                index = text.find(term, start)
                if index == -1:
                    break
                entities.append(
                    DetectedEntity(
                        entity_type="CUSTOM_TERM",
                        start=index,
                        end=index + len(term),
                        score=1.0,
                        detector="custom_terms",
                    )
                )
                start = index + len(term)
        return entities
