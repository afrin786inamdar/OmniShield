from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.ingestion.image import MAX_BYTES, OCRError, ocr_image

router = APIRouter()


@router.post("/ingest/image")
async def ingest_image(request: Request):
    """Body = raw PNG/JPEG bytes. A multipart upload could spill to a temp file."""
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "Image is larger than 10 MB.")
    try:
        result = await run_in_threadpool(ocr_image, bytes(data))
    except OCRError as exc:
        raise HTTPException(422, str(exc)) from None
    return result.to_dict()
