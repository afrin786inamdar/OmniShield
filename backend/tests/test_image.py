import cv2
import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.image import router
from app.ingestion.image import OCRError, ocr_image

LINES = ["Contact Priya at priya.sharma@example.com", "Phone 9876543210", "password = sunshine2024"]


def render(dark=False, angle=0.0, noise=0, ext=".png"):
    img = np.full((300, 900), 255, np.uint8)
    for i, line in enumerate(LINES):
        cv2.putText(img, line, (40, 80 + i * 70), cv2.FONT_HERSHEY_SIMPLEX, 0.9, 0, 2, cv2.LINE_AA)
    if angle:
        m = cv2.getRotationMatrix2D((450, 150), angle, 1)
        img = cv2.warpAffine(img, m, (900, 300), borderValue=255)
    if noise:
        rng = np.random.default_rng(0)
        img = np.clip(img + rng.normal(0, noise, img.shape), 0, 255).astype(np.uint8)
    if dark:
        img = 255 - img
    return cv2.imencode(ext, img)[1].tobytes()


@pytest.mark.parametrize("options", [{}, {"dark": True}, {"angle": 5}, {"angle": -5},
                                     {"noise": 20}, {"ext": ".jpg"}])
def test_reads_sensitive_values(options):
    text = ocr_image(render(**options)).text
    for value in ("priya.sharma@example.com", "9876543210", "sunshine2024"):
        assert value in text, text


def test_offsets_and_boxes():
    result = ocr_image(render())
    for w in result.words:
        assert result.text[w.start:w.end] == w.text
    start = result.text.index("9876543210")
    (x, y, width, height), = result.boxes_for_span(start, start + 10)
    assert 100 < x < 250 and 110 < y < 160 and width > 100 and height < 50


@pytest.mark.parametrize("bad", [b"", b"hello", b"\x89PNG\r\n\x1a\nbroken"])
def test_rejects_bad_input(bad):
    with pytest.raises(OCRError):
        ocr_image(bad)


def test_api():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    assert "9876543210" in client.post("/ingest/image", content=render()).json()["text"]
    assert client.post("/ingest/image", content=b"nope").status_code == 422
