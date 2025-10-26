from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.models.schemas import BaseModel, Field
from app.services.tts import synthesize_with_azure_speech


router = APIRouter()


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    voice_name: Optional[str] = None
    audio_format: Optional[str] = None
    style: Optional[str] = None
    style_degree: Optional[float] = None
    prosody_rate: Optional[str] = None
    prosody_pitch: Optional[str] = None
    prosody_volume: Optional[str] = None


@router.post("/tts")
async def tts_synthesize(payload: TTSRequest) -> Response:
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="text must be non-empty")

    try:
        audio_bytes = await _synthesize_async(payload)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    # Infer content-type from chosen audio_format; default to mp3
    fmt = (payload.audio_format or "").lower()
    if "ogg" in fmt or "opus" in fmt:
        content_type = "audio/ogg"
    elif "wav" in fmt or "pcm" in fmt:
        content_type = "audio/wav"
    else:
        content_type = "audio/mpeg"

    return Response(content=audio_bytes, media_type=content_type)


async def _synthesize_async(req: TTSRequest) -> bytes:
    # The Azure SDK is synchronous; run in thread pool if needed in future.
    return synthesize_with_azure_speech(
        req.text,
        voice_name=req.voice_name,
        audio_format=req.audio_format,
        style=req.style,
        style_degree=req.style_degree,
        prosody_rate=req.prosody_rate,
        prosody_pitch=req.prosody_pitch,
        prosody_volume=req.prosody_volume,
    )


