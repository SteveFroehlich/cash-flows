from __future__ import annotations

from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider

from detectors.types import DetectedEntity

DEFAULT_ENTITIES = [
    "PERSON",
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "LOCATION",
    "DATE_TIME",
    "ORGANIZATION",
    "URL",
    "IP_ADDRESS",
]

SPACY_MODEL = "en_core_web_sm"


class PresidioDetector:
    def __init__(self, entities: list[str] | None = None) -> None:
        configuration = {
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": SPACY_MODEL}],
        }
        provider = NlpEngineProvider(nlp_configuration=configuration)
        nlp_engine = provider.create_engine()
        self._analyzer = AnalyzerEngine(
            nlp_engine=nlp_engine,
            supported_languages=["en"],
        )
        self._entities = entities or DEFAULT_ENTITIES

    def detect(self, text: str) -> list[DetectedEntity]:
        results = self._analyzer.analyze(
            text=text,
            language="en",
            entities=self._entities,
        )
        return [
            DetectedEntity(
                entity_type=result.entity_type,
                start=result.start,
                end=result.end,
                score=result.score,
                detector="presidio",
            )
            for result in results
        ]
