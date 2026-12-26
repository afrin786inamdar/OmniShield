from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from ..backends.base import BackendError
from ..config import settings
from ..ingestion.audio import AudioError, ModelMissing, Transcriber
from ..ingestion.documents import extract
from ..pipeline import Review
from ..schemas import AnalyzeIn, RestoreIn, ReviewIn

router = APIRouter(prefix="/api")
transcriber = Transcriber(settings.whisper_model, settings.max_audio_seconds)


def _pipeline(request: Request):
    return request.app.state.pipeline


def _preview(pipeline, sid: str, body: ReviewIn) -> dict:
    redacted, mapping, _ = pipeline.preview(sid, body.message_id, Review(set(body.rejected), body.added))
    return {"redacted": redacted, "placeholders": [p for _, p in mapping]}


@router.get("/status")
def status(request: Request):
    p = _pipeline(request)
    return {"backend": settings.backend, "network": "none",
            "model": settings.ollama_model if settings.backend == "ollama" else None,
            "detectors": [d.name for d in p.engine.detectors], "unavailable": p.engine.unavailable}


@router.post("/sessions")
def create_session(request: Request):
    return {"session_id": _pipeline(request).new_session()}


@router.delete("/sessions/{sid}", status_code=204)
def delete_session(sid: str, request: Request):
    _pipeline(request).end_session(sid)


async def _read_body(request: Request) -> bytes:
    # Raw request body rather than multipart: multipart spools large files to a temp file on disk
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(413, "File is too large")
    return bytes(data)


@router.post("/transcribe")
async def transcribe(request: Request):
    data = await _read_body(request)
    try:
        return await run_in_threadpool(transcriber.transcribe, data)
    except AudioError as exc:
        raise HTTPException(422, str(exc))
    except ModelMissing as exc:
        raise HTTPException(503, str(exc))


@router.post("/extract")
async def extract_file(filename: str, request: Request):
    data = await _read_body(request)
    try:
        result = await run_in_threadpool(extract, filename, data)
    except ValueError as exc:
        raise HTTPException(415, str(exc))
    except Exception:
        raise HTTPException(422, "Could not read this file. It may be damaged or password protected.")
    return result


@router.post("/sessions/{sid}/analyze")
def analyze(sid: str, body: AnalyzeIn, request: Request):
    if len(body.text) > settings.max_text_chars:
        raise HTTPException(413, "Text is too long")
    p = _pipeline(request)
    message_id, pending = p.analyze(sid, body.text)
    detections = [{"id": i, "value": pending.text[s.start:s.end], "label": s.label, "score": s.score,
                   "detectors": s.detectors, "start": s.start, "end": s.end}
                  for i, s in enumerate(pending.spans)]
    # Segments avoid Python/JavaScript string offset differences in the UI
    segments, pos = [], 0
    for i, s in enumerate(pending.spans):
        segments += [{"text": pending.text[pos:s.start]}, {"text": pending.text[s.start:s.end], "id": i}]
        pos = s.end
    segments.append({"text": pending.text[pos:]})
    return {"message_id": message_id, "detections": detections, "segments": segments,
            "warnings": pending.warnings, **_preview(p, sid, ReviewIn(message_id=message_id))}


@router.post("/sessions/{sid}/preview")
def preview(sid: str, body: ReviewIn, request: Request):
    return _preview(_pipeline(request), sid, body)


@router.post("/sessions/{sid}/send")
async def send(sid: str, body: ReviewIn, request: Request):
    """Calling this is the user's approval."""
    p = _pipeline(request)
    adapter = p.adapter()
    review = Review(set(body.rejected), body.added)
    if adapter is None:
        return {"mode": "copy_paste", "sanitized": p.approve(sid, body.message_id, review)}
    sanitized = _preview(p, sid, body)["redacted"]
    try:
        reply = await adapter.complete(sanitized)
    except BackendError as exc:
        raise HTTPException(502, str(exc))  # pending message is kept, so the user can retry
    p.approve(sid, body.message_id, review)
    restored, unresolved = p.restore(sid, reply)
    return {"mode": adapter.name, "sanitized": sanitized, "raw_reply": reply,
            "reply": restored, "unresolved": unresolved}


@router.post("/sessions/{sid}/restore")
def restore_pasted(sid: str, body: RestoreIn, request: Request):
    restored, unresolved = _pipeline(request).restore(sid, body.response)
    return {"reply": restored, "unresolved": unresolved}


@router.get("/sessions/{sid}/stats")
def stats(sid: str, request: Request):
    return _pipeline(request).audit.stats(sid)
