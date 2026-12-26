"""Precision / recall / F1 for each detector alone and the ensemble (VR-2).
Run from the repository root:  python evaluation/evaluate.py [--errors]"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import settings  # noqa: E402
from app.detection.engine import DetectionEngine  # noqa: E402
from app.detection.fusion import fuse  # noqa: E402

# Fake secrets assembled at runtime so that no scanner treats the repo as leaking
FAKE = {
    "{AWS}": "AKIA" + "IOSFODNN7ABCDEFG",
    "{OPENAI}": "sk-" + "proj-Zk3mP9qLx7Vb2Nc8Rt5Wy1Ha4",
    "{GITHUB}": "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8",
    "{JWT}": "eyJhbGciOiJIUzI1NiJ9" + ".eyJzdWIiOiIxMjM0NSJ9.dBjftJeZ4CVPmB92K27uhbUJU1p1r",
}


def load():
    for line in (Path(__file__).parent / "dataset.jsonl").read_text().splitlines():
        for key, value in FAKE.items():
            line = line.replace(key, value)
        yield json.loads(line)


def score(cases, predict):
    """Recall: an expected value counts only if fully covered. Precision: a detection must touch an expected value."""
    found = total = correct = predicted = 0
    errors = []
    for case in cases:
        text = case["text"]
        spans = predict(text)
        gold = [(text.index(v), text.index(v) + len(v)) for v in case["expected"]]
        for (start, end), value in zip(gold, case["expected"]):
            total += 1
            if all(any(s.start <= i < s.end for s in spans) for i in range(start, end) if text[i].isalnum()):
                found += 1
            else:
                errors.append(("MISSED", value, text))
        for s in spans:
            predicted += 1
            if any(s.start < end and start < s.end for start, end in gold):
                correct += 1
            else:
                errors.append(("FALSE POSITIVE", text[s.start:s.end], text))
    p = correct / predicted if predicted else 0.0
    r = found / total if total else 0.0
    return p, r, 2 * p * r / (p + r) if p + r else 0.0, errors


def main():
    engine = DetectionEngine(settings)
    cases = list(load())
    threshold, per_label = settings.default_threshold, settings.thresholds
    runs = {d.name: (lambda t, d=d: fuse(d.detect(t), per_label, threshold)) for d in engine.detectors}
    runs["ensemble"] = lambda t: engine.detect(t)[0]
    print(f"{len(cases)} cases\n{'detector':<10}{'precision':>10}{'recall':>8}{'F1':>8}")
    for name, predict in runs.items():
        p, r, f1, errors = score(cases, predict)
        print(f"{name:<10}{p:>10.1%}{r:>8.1%}{f1:>8.1%}")
    if "--errors" in sys.argv:
        print()
        for kind, value, text in errors:  # errors of the ensemble
            print(f"{kind}: {value!r} in {text!r}")


if __name__ == "__main__":
    main()
