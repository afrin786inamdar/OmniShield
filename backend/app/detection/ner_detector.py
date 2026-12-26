"""Named entities via Microsoft Presidio + spaCy (FR-6)."""
import re

from .base import Detector, Span

# Emails are left to the regex detector: Presidio's email check downloads a domain list from the internet
LABELS = {"PERSON": "PERSON", "LOCATION": "ADDRESS"}


class NERDetector(Detector):
    name = "ner"

    def __init__(self, model: str) -> None:
        import spacy
        from presidio_analyzer import AnalyzerEngine
        from presidio_analyzer.nlp_engine import NlpEngineProvider

        if not spacy.util.is_package(model):
            # Presidio would otherwise try to download it, which breaks offline use
            raise RuntimeError(f"spaCy model '{model}' is not installed")
        nlp = NlpEngineProvider(
            nlp_configuration={"nlp_engine_name": "spacy", "models": [{"lang_code": "en", "model_name": model}]}
        ).create_engine()
        self.analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])

    def detect(self, text: str) -> list[Span]:
        results = self.analyzer.analyze(text=text, language="en", entities=list(LABELS))
        # Keep a possessive 's outside the placeholder
        return [self.span(r.start, r.end - 2 if text[r.start:r.end].endswith(("'s", "\u2019s")) else r.end,
                          LABELS[r.entity_type], round(r.score, 2)) for r in results
                # spaCy often tags random tokens in code as names
                if not (r.entity_type == "PERSON" and re.search(r"[\d_=]", text[r.start:r.end]))]
