import io

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.backends.ollama import OllamaAdapter
from app.config import settings
from app.detection.engine import DetectionEngine
from app.ingestion.documents import extract
from app.redaction.redactor import redact
from app.restoration.restorer import restore
from app.vault.vault import Vault

# Fake secrets are assembled at runtime so GitHub push protection does not block the repo
AWS = "AKIA" + "IOSFODNN7ABCDEFG"
EMAIL = "ravi@example.com"


@pytest.fixture(scope="module")
def engine():
    return DetectionEngine(settings)


def found(engine, text):
    spans, _ = engine.detect(text)
    return {(s.label, text[s.start:s.end]) for s in spans}


@pytest.mark.parametrize("text,label,value", [
    (f"mail me at {EMAIL} today", "EMAIL", EMAIL),
    (f"key is {AWS}", "API_KEY", AWS),
    ('password = "Tr0ub4dor&3"', "PASSWORD", "Tr0ub4dor&3"),
    ("postgres://admin:s3cretPass@db:5432/app", "PASSWORD", "s3cretPass"),
    ("call 98765 43210 now", "PHONE", "98765 43210"),
    ("token q7Rt2LmZ9xKp4VbN8sWd1", "SECRET", "q7Rt2LmZ9xKp4VbN8sWd1"),
])
def test_detects(engine, text, label, value):
    assert (label, value) in found(engine, text)


@pytest.mark.parametrize("text", [
    'password = "changeme"', 'api_key = os.environ["API_KEY"]', "def calculate_total_amount_for_user():",
    "see https://example.com/docs/getting-started/installation", "order number 1234567890123",
])
def test_benign_not_flagged(engine, text):
    assert not {l for l, _ in found(engine, text)} & {"PASSWORD", "API_KEY", "SECRET", "CREDIT_CARD"}


def test_round_trip_and_consistent_mapping(engine):
    vault = Vault(60)
    text = f"{EMAIL} and again {EMAIL}, key {AWS}"
    redacted, _ = redact(text, engine.detect(text)[0], vault)
    assert EMAIL not in redacted and AWS not in redacted
    assert redacted.count("<EMAIL_1>") == 2
    assert restore(redacted, vault) == (text, [])


@pytest.mark.parametrize("variant", ["<api_key_1>", "[API KEY 1]", "< API-KEY_1 >", "&lt;API_KEY_1&gt;",
                                     "API_KEY_1", "{{API_KEY_1}}", "<API\\_KEY\\_1>"])
def test_fuzzy_restore(variant):
    vault = Vault(60)
    vault.put("API_KEY", "secret-value")
    assert restore(f"use {variant}.", vault) == ("use secret-value.", [])


def test_ttl_expiry_and_no_number_reuse():
    now = [0.0]
    vault = Vault(10, clock=lambda: now[0])
    assert vault.put("EMAIL", EMAIL) == "<EMAIL_1>"
    now[0] = 11
    assert vault.get("<EMAIL_1>") is None and len(vault) == 0
    assert restore("<EMAIL_1>", vault) == ("<EMAIL_1>", ["<EMAIL_1>"])
    assert vault.put("EMAIL", "other@example.com") == "<EMAIL_2>"


def test_typed_placeholder_does_not_collide(engine):
    vault = Vault(60)
    text = f"the literal <EMAIL_1> and {EMAIL}"
    redacted, _ = redact(text, engine.detect(text)[0], vault)
    assert redacted == "the literal <EMAIL_1> and <EMAIL_2>"
    assert restore(redacted, vault)[0] == text


def test_docx_extraction():
    doc = Document()
    doc.add_paragraph(f"Contact {EMAIL}")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = AWS
    buffer = io.BytesIO()
    doc.save(buffer)
    result = extract("a.docx", buffer.getvalue())
    assert EMAIL in result.text and AWS in result.text


def test_remote_ollama_url_rejected():
    with pytest.raises(ValueError):
        OllamaAdapter("http://example.com:11434", "m")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_url", f"sqlite:///{tmp_path}/audit.db")
    monkeypatch.setattr(settings, "backend", "copy_paste")
    from app.main import app
    with TestClient(app) as test_client:
        yield test_client, tmp_path / "audit.db"


def test_api_flow(client):
    api, db = client
    sid = api.post("/api/sessions").json()["session_id"]
    base = f"/api/sessions/{sid}"
    a = api.post(f"{base}/analyze", json={"text": f"Project Falcon: write to {EMAIL} with key {AWS}"}).json()
    email_id = next(d["id"] for d in a["detections"] if d["label"] == "EMAIL")
    review = {"message_id": a["message_id"], "rejected": [email_id], "added": ["Falcon"]}
    sent = api.post(f"{base}/send", json=review).json()["sanitized"]
    assert EMAIL in sent and AWS not in sent and "Falcon" not in sent
    assert api.post(f"{base}/send", json=review).status_code == 404  # approval is single use
    assert api.post(f"{base}/restore", json={"response": sent}).json()["reply"].count("Falcon") == 1
    # exception list applies to later messages
    again = api.post(f"{base}/analyze", json={"text": EMAIL}).json()
    assert not [d for d in again["detections"] if d["label"] == "EMAIL"]
    # nothing sensitive on disk
    raw = db.read_bytes()
    assert all(v.encode() not in raw for v in (EMAIL, AWS, "Falcon"))
    assert api.delete(base).status_code == 204
    assert api.post(f"{base}/restore", json={"response": "x"}).status_code == 404


def test_invalid_request_does_not_echo_input(client):
    api, _ = client
    response = api.post("/api/sessions/x/analyze", json={"txt": AWS})
    assert response.status_code == 422 and AWS not in response.text


def test_detection_makes_no_network_calls(monkeypatch):
    import socket
    calls = []

    def block(*args, **kwargs):
        calls.append(args)
        raise OSError("network disabled")

    monkeypatch.setattr(socket.socket, "connect", block)
    monkeypatch.setattr(socket, "getaddrinfo", block)
    spans, warnings = DetectionEngine(settings).detect(f"Priya Sharma, {EMAIL}, Pune, {AWS}")
    assert spans and not warnings and not calls


def test_spoken_style_password(engine):
    assert ("PASSWORD", "sunshine42") in found(engine, "the password is sunshine42.")
    assert not found(engine, "the password is incorrect")


def test_sentence_period_not_part_of_password(engine):
    assert ("PASSWORD", "Winter@2026pune") in found(engine, "DB_PASSWORD=Winter@2026pune. Write to him.")


def test_possessive_stays_outside_name(engine):
    assert ("PERSON", "Rahul Deshmukh") in found(engine, "Rahul Deshmukh's email is rahul@example.com.")


def test_dictated_email(engine):
    assert ("EMAIL", "rahul at example dot com") in found(engine, "send it to rahul at example dot com today")
