from __future__ import annotations

from typing import Optional

from app.config import SETTINGS

import requests


def synthesize_with_azure_speech(
    text: str,
    *,
    voice_name: Optional[str] = None,
    audio_format: Optional[str] = None,
    style: Optional[str] = None,
    style_degree: Optional[float] = None,
    prosody_rate: Optional[str] = None,
    prosody_pitch: Optional[str] = None,
    prosody_volume: Optional[str] = None,
) -> bytes:
    """Synthesize speech using Azure Cognitive Services Speech SDK.

    Returns raw audio bytes in the requested format (default MP3 mono 192kbps 48kHz).
    """
    if not text or not text.strip():
        raise ValueError("text must be non-empty")

    key = SETTINGS.keys.azure_speech_key
    region = SETTINGS.endpoints.azure_speech_region
    if not key or not region:
        raise RuntimeError("Azure Speech credentials are not configured. Set AZURE_SPEECH_KEY and AZURE_SPEECH_REGION.")

    # Build SSML for REST API
    voice_value = voice_name or SETTINGS.azure_speech.voice_name
    # Derive xml:lang from voice (e.g., en-US-JennyNeural -> en-US)
    try:
        parts = voice_value.split("-")
        if len(parts) >= 2:
            xml_lang = f"{parts[0]}-{parts[1]}"
        else:
            xml_lang = "en-US"
    except Exception:
        xml_lang = "en-US"
    use_style = style or SETTINGS.azure_speech.default_style
    use_degree = style_degree if style_degree is not None else SETTINGS.azure_speech.style_degree
    use_rate = prosody_rate or SETTINGS.azure_speech.prosody_rate
    use_pitch = prosody_pitch or SETTINGS.azure_speech.prosody_pitch
    use_volume = prosody_volume or SETTINGS.azure_speech.prosody_volume

    # Insert brief breaks after sentences to create reflective cadence
    text_with_breaks = _insert_sentence_breaks(text)

    ssml_adv = f"""
<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xmlns:mstts="https://www.w3.org/2001/mstts" xml:lang="{xml_lang}">
  <voice name="{voice_value}">
    <mstts:express-as style="{use_style}" styledegree="{use_degree}">
      <prosody rate="{use_rate}" pitch="{use_pitch}" volume="{use_volume}">{text_with_breaks}</prosody>
    </mstts:express-as>
  </voice>
</speak>
""".strip()

    ssml_simple = f"""
<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{xml_lang}">
  <voice name="{voice_value}">{_escape_xml(text)}</voice>
</speak>
""".strip()

    # Use Azure Speech REST API (no local device dependency)
    token = _get_speech_token(region, key)
    output_format_header = _map_audio_format_to_header(audio_format or SETTINGS.azure_speech.audio_format)
    url = f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1"
    headers = {
        # Both headers are accepted by different API gateways; include both for robustness
        "Authorization": f"Bearer {token}",
        "Ocp-Apim-Subscription-Key": key,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": output_format_header,
        "User-Agent": "quotes-tts-service",
    }
    resp = requests.post(url, data=ssml_adv.encode("utf-8"), headers=headers, timeout=30)
    if resp.status_code == 200:
        return resp.content
    # Fallback to simpler SSML if style/prosody caused a 4xx
    if 400 <= resp.status_code < 500:
        fallback = requests.post(url, data=ssml_simple.encode("utf-8"), headers=headers, timeout=30)
        if fallback.status_code == 200:
            return fallback.content
        raise RuntimeError(f"Azure Speech REST failed: {fallback.status_code} {fallback.text}")
    raise RuntimeError(f"Azure Speech REST failed: {resp.status_code} {resp.text}")


def _escape_xml(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _insert_sentence_breaks(s: str) -> str:
    # Safe XML content of text with <break> tags added after sentence ends
    escaped = _escape_xml(s)
    out_chunks: list[str] = []
    i = 0
    length = len(escaped)
    while i < length:
        ch = escaped[i]
        out_chunks.append(ch)
        if ch in ".!?":
            # add a short reflective pause
            out_chunks.append("<break time=\"400ms\"/>")
        i += 1
    return "".join(out_chunks)


def _get_speech_token(region: str, key: str) -> str:
    # Fetch a short-lived token
    url = f"https://{region}.api.cognitive.microsoft.com/sts/v1.0/issueToken"
    headers = {"Ocp-Apim-Subscription-Key": key}
    resp = requests.post(url, headers=headers, timeout=10)
    if resp.status_code != 200:
        raise RuntimeError(f"Failed to get Azure speech token: {resp.status_code} {resp.text}")
    return resp.text


def _map_audio_format_to_header(fmt_name: str) -> str:
    # Map SDK-like names to REST header values
    name = (fmt_name or "").lower()
    # Common defaults
    if "mp3" in name:
        # 48kHz, 192kbps, mono
        return "audio-48khz-192kbitrate-mono-mp3"
    if "ogg" in name or "opus" in name:
        return "ogg-24khz-16bit-mono-opus"
    if "wav" in name or "pcm" in name:
        return "riff-24khz-16bit-mono-pcm"
    # fallback
    return "audio-48khz-192kbitrate-mono-mp3"


