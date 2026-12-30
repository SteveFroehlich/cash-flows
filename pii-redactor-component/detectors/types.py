from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DetectedEntity:
    entity_type: str
    start: int
    end: int
    score: float
    detector: str
    replacement: str | None = None


DETECTOR_PRIORITY = {
    "replacements": 4,
    "custom_terms": 3,
    "regex": 2,
    "presidio": 1,
}


def merge_entities(entities: list[DetectedEntity]) -> list[DetectedEntity]:
    if not entities:
        return []

    ranked = sorted(
        entities,
        key=lambda item: (
            -DETECTOR_PRIORITY.get(item.detector, 0),
            -(item.end - item.start),
            -item.score,
            item.start,
        ),
    )
    merged: list[DetectedEntity] = []

    for entity in ranked:
        if any(_overlaps(entity, kept) for kept in merged):
            continue
        merged.append(entity)

    return sorted(merged, key=lambda item: item.start)


def _overlaps(left: DetectedEntity, right: DetectedEntity) -> bool:
    return left.start < right.end and right.start < left.end
