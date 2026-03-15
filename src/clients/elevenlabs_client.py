"""ElevenLabs TTS 클라이언트 래퍼."""

from __future__ import annotations

import os
from pathlib import Path

import httpx


ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1"


def get_api_key() -> str:
    """ElevenLabs API 키를 반환한다."""
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        raise EnvironmentError("ELEVENLABS_API_KEY 환경변수를 설정하세요.")
    return key


def _headers() -> dict:
    return {
        "xi-api-key": get_api_key(),
        "Content-Type": "application/json",
    }


def text_to_speech(
    text: str,
    voice_id: str,
    output_path: str | Path,
    model_id: str = "eleven_v3",
    stability: float = 0.7,
    similarity_boost: float = 0.8,
    style: float = 0.5,
) -> Path:
    """텍스트를 음성으로 변환하여 파일로 저장한다."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    url = f"{ELEVENLABS_API_BASE}/text-to-speech/{voice_id}"
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity_boost,
            "style": style,
            "use_speaker_boost": True,
        },
    }

    resp = httpx.post(url, json=payload, headers=_headers(), timeout=60)
    resp.raise_for_status()

    output_path.write_bytes(resp.content)
    return output_path


def list_voices(language: str = "ko") -> list[dict]:
    """사용 가능한 보이스 목록을 반환한다."""
    url = f"{ELEVENLABS_API_BASE}/voices"
    resp = httpx.get(url, headers=_headers(), timeout=30)
    resp.raise_for_status()
    voices = resp.json().get("voices", [])

    # 언어 필터링 (간단한 필터)
    if language:
        voices = [
            v for v in voices
            if language in str(v.get("labels", {}).values()).lower()
            or language in str(v.get("name", "")).lower()
        ]
    return voices


def get_audio_duration(audio_path: str | Path) -> float:
    """오디오 파일의 길이(초)를 반환한다."""
    from pydub import AudioSegment
    audio = AudioSegment.from_file(str(audio_path))
    return len(audio) / 1000.0
