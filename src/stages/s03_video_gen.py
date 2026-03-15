"""Stage 03: 영상 생성 — Kling image-to-video (fal.ai)."""

from __future__ import annotations

import asyncio
from pathlib import Path

from src.clients import fal_client
from src.manifest import get_project_dir, load_manifest, save_manifest
from src.models.project import PipelineStage


def _get_image_url(image_path: str) -> str:
    """이미지 경로에서 fal.ai 호환 URL을 반환한다.

    로컬 파일인 경우 fal.ai 스토리지에 업로드한다.
    """
    if image_path.startswith("http"):
        return image_path

    # fal.ai 파일 업로드
    import httpx
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"이미지 파일을 찾을 수 없습니다: {image_path}")

    headers = {
        "Authorization": f"Key {fal_client.get_api_key()}",
        "Content-Type": "application/octet-stream",
    }
    resp = httpx.put(
        "https://fal.run/fal-ai/file-upload",
        headers=headers,
        content=path.read_bytes(),
        timeout=60,
    )

    if resp.status_code == 200:
        return resp.json().get("url", image_path)
    return image_path


def generate_clip(
    shot_id: int,
    image_path: str,
    video_prompt: str,
    output_path: Path,
    duration: str = "5",
    aspect_ratio: str = "9:16",
    end_image_path: str | None = None,
) -> Path:
    """개별 샷의 비디오 클립을 생성한다."""
    image_url = _get_image_url(image_path)

    print(f"  [영상] 샷 #{shot_id} 생성 중...")

    if end_image_path:
        end_url = _get_image_url(end_image_path)
        video_url = fal_client.generate_video_with_end_frame(
            start_image_url=image_url,
            end_image_url=end_url,
            prompt=video_prompt,
            duration=duration,
            aspect_ratio=aspect_ratio,
        )
    else:
        video_url = fal_client.generate_video(
            image_url=image_url,
            prompt=video_prompt,
            duration=duration,
            aspect_ratio=aspect_ratio,
        )

    if video_url:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fal_client.download_file(video_url, output_path)
        print(f"  [영상] 샷 #{shot_id} 완료: {output_path.name}")
    else:
        print(f"  [영상] 샷 #{shot_id} 실패!")

    return output_path


def run(project_id: str) -> None:
    """영상 생성 단계를 실행한다."""
    manifest = load_manifest(project_id)
    project_dir = get_project_dir(project_id)
    clips_dir = project_dir / "03_videos" / "clips"

    shots_to_generate = [s for s in manifest.planning.shots if not s.video_path]
    print(f"[영상] {len(shots_to_generate)}개 클립 생성 시작")

    for shot in manifest.planning.shots:
        if shot.video_path:
            print(f"  [영상] 샷 #{shot.shot_id} 이미 존재, 스킵")
            continue

        # 업스케일된 이미지 또는 원본 이미지 사용
        image_path = shot.image_upscaled_path or shot.image_path
        if not image_path:
            print(f"  [영상] 샷 #{shot.shot_id} 이미지 없음, 스킵")
            continue

        output_path = clips_dir / f"shot_{shot.shot_id:03d}.mp4"
        duration = str(int(shot.duration_sec))

        generate_clip(
            shot_id=shot.shot_id,
            image_path=image_path,
            video_prompt=shot.video_prompt,
            output_path=output_path,
            duration=duration,
            end_image_path=shot.end_image_path,
        )

        shot.video_path = str(output_path)

    manifest.stage = PipelineStage.VIDEO_GEN
    save_manifest(manifest)
    completed = sum(1 for s in manifest.planning.shots if s.video_path)
    print(f"\n[영상] 완료! {completed}/{len(manifest.planning.shots)}개 클립 생성")
