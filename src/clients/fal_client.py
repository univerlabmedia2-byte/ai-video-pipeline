"""fal.ai API 클라이언트 래퍼 — Flux 이미지 생성 + Kling 영상 생성."""

from __future__ import annotations

import os
import time
from pathlib import Path

import httpx


FAL_API_BASE = "https://queue.fal.run"


def get_api_key() -> str:
    """fal.ai API 키를 반환한다."""
    key = os.environ.get("FAL_KEY")
    if not key:
        raise EnvironmentError("FAL_KEY 환경변수를 설정하세요.")
    return key


def _headers() -> dict:
    return {
        "Authorization": f"Key {get_api_key()}",
        "Content-Type": "application/json",
    }


def submit_request(model: str, arguments: dict) -> str:
    """비동기 요청을 제출하고 request_id를 반환한다."""
    url = f"{FAL_API_BASE}/{model}"
    resp = httpx.post(url, json=arguments, headers=_headers(), timeout=30)
    resp.raise_for_status()
    data = resp.json()
    return data["request_id"]


def poll_result(model: str, request_id: str, timeout_sec: int = 600) -> dict:
    """요청 완료를 폴링하고 결과를 반환한다."""
    status_url = f"{FAL_API_BASE}/{model}/requests/{request_id}/status"
    result_url = f"{FAL_API_BASE}/{model}/requests/{request_id}"

    start = time.time()
    while time.time() - start < timeout_sec:
        resp = httpx.get(status_url, headers=_headers(), timeout=30)
        resp.raise_for_status()
        status = resp.json()

        if status.get("status") == "COMPLETED":
            result_resp = httpx.get(result_url, headers=_headers(), timeout=30)
            result_resp.raise_for_status()
            return result_resp.json()
        elif status.get("status") == "FAILED":
            raise RuntimeError(f"fal.ai 요청 실패: {status}")

        time.sleep(5)

    raise TimeoutError(f"fal.ai 요청 시간 초과 ({timeout_sec}초)")


def subscribe(model: str, arguments: dict, timeout_sec: int = 600) -> dict:
    """요청 제출 + 완료 대기를 한 번에 수행한다."""
    request_id = submit_request(model, arguments)
    return poll_result(model, request_id, timeout_sec)


def download_file(url: str, output_path: str | Path) -> Path:
    """URL에서 파일을 다운로드한다."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with httpx.stream("GET", url, timeout=120) as resp:
        resp.raise_for_status()
        with open(output_path, "wb") as f:
            for chunk in resp.iter_bytes(chunk_size=8192):
                f.write(chunk)

    return output_path


# ── Flux 이미지 생성 ──────────────────────────────────────

def generate_image(
    prompt: str,
    negative_prompt: str = "",
    model: str = "fal-ai/flux/dev",
    width: int = 1080,
    height: int = 1920,
    guidance_scale: float = 7.5,
    num_images: int = 1,
) -> list[str]:
    """Flux로 이미지를 생성하고 URL 목록을 반환한다."""
    arguments = {
        "prompt": prompt,
        "image_size": {"width": width, "height": height},
        "num_images": num_images,
        "guidance_scale": guidance_scale,
        "enable_safety_checker": False,
    }
    if negative_prompt:
        arguments["negative_prompt"] = negative_prompt

    result = subscribe(model, arguments)
    return [img["url"] for img in result.get("images", [])]


def generate_image_with_face(
    prompt: str,
    face_image_url: str,
    negative_prompt: str = "",
    width: int = 1080,
    height: int = 1920,
    guidance_scale: float = 7.5,
) -> list[str]:
    """IP-Adapter FaceID를 사용하여 얼굴 일관성을 유지하며 이미지를 생성한다."""
    model = "fal-ai/ip-adapter-face-id"
    arguments = {
        "prompt": prompt,
        "face_image_url": face_image_url,
        "image_size": {"width": width, "height": height},
        "guidance_scale": guidance_scale,
        "num_images": 1,
    }
    if negative_prompt:
        arguments["negative_prompt"] = negative_prompt

    result = subscribe(model, arguments)
    return [img["url"] for img in result.get("images", [])]


# ── Kling 영상 생성 ──────────────────────────────────────

def generate_video(
    image_url: str,
    prompt: str,
    model: str = "fal-ai/kling-video/v3/pro/image-to-video",
    duration: str = "5",
    aspect_ratio: str = "9:16",
) -> str:
    """Kling image-to-video로 영상을 생성하고 URL을 반환한다."""
    arguments = {
        "image_url": image_url,
        "prompt": prompt,
        "duration": duration,
        "aspect_ratio": aspect_ratio,
    }

    result = subscribe(model, arguments, timeout_sec=900)
    video = result.get("video", {})
    return video.get("url", "")


def generate_video_with_end_frame(
    start_image_url: str,
    end_image_url: str,
    prompt: str,
    model: str = "fal-ai/kling-video/v3/pro/image-to-video",
    duration: str = "5",
    aspect_ratio: str = "9:16",
) -> str:
    """Start + End 프레임을 사용하여 영상을 생성한다."""
    arguments = {
        "image_url": start_image_url,
        "tail_image_url": end_image_url,
        "prompt": prompt,
        "duration": duration,
        "aspect_ratio": aspect_ratio,
    }

    result = subscribe(model, arguments, timeout_sec=900)
    video = result.get("video", {})
    return video.get("url", "")
