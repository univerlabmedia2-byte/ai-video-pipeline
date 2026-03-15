"""Stage 06: 업로드 — Instagram, YouTube, TikTok 플랫폼 업로드."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

from src.manifest import get_project_dir, load_manifest, save_manifest
from src.models.project import PipelineStage
from src.stages.s01_planning import load_template


def upload_instagram(
    video_path: Path,
    caption: str,
    access_token: str,
    ig_user_id: str,
) -> dict:
    """Instagram Reels로 업로드한다.

    사전 요구사항:
    - Facebook Business 계정
    - Instagram Business/Creator 계정
    - Graph API 액세스 토큰
    - 비디오가 공개 URL에 접근 가능해야 함
    """
    base_url = "https://graph.facebook.com/v19.0"

    # Step 1: 미디어 컨테이너 생성
    # 주의: video_url은 공개 접근 가능한 URL이어야 함
    # 로컬 파일은 별도의 호스팅 필요 (S3, Cloudflare R2 등)
    print("  [업로드] Instagram: 미디어 컨테이너 생성 중...")

    # 실제 구현 시 S3 등에 업로드 후 URL을 사용해야 함
    raise NotImplementedError(
        "Instagram 업로드를 위해서는 다음이 필요합니다:\n"
        "1. Facebook/Instagram Business 계정\n"
        "2. Graph API 액세스 토큰 (INSTAGRAM_ACCESS_TOKEN 환경변수)\n"
        "3. 영상을 공개 URL로 호스팅 (S3, R2 등)\n"
        "환경 설정 후 이 함수를 구현하세요."
    )


def upload_youtube(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    category: str = "22",
) -> dict:
    """YouTube Shorts로 업로드한다.

    사전 요구사항:
    - Google Cloud 프로젝트 + YouTube Data API v3 활성화
    - OAuth 2.0 자격증명
    """
    print("  [업로드] YouTube: 업로드 중...")

    raise NotImplementedError(
        "YouTube 업로드를 위해서는 다음이 필요합니다:\n"
        "1. Google Cloud 프로젝트 (YouTube Data API v3 활성화)\n"
        "2. OAuth 2.0 클라이언트 자격증명 (credentials.json)\n"
        "pip install google-api-python-client google-auth-oauthlib\n"
        "환경 설정 후 이 함수를 구현하세요."
    )


def run(project_id: str, platform: str = "instagram") -> None:
    """업로드 단계를 실행한다."""
    manifest = load_manifest(project_id)
    template = load_template(manifest.template)
    project_dir = get_project_dir(project_id)

    final_video = manifest.assets.final_video
    if not final_video or not Path(final_video).exists():
        raise FileNotFoundError("최종 영상이 없습니다. 편집 단계를 먼저 실행하세요.")

    video_path = Path(final_video)
    upload_config = template.get("upload", {})

    # 캡션/설명 생성
    topic = manifest.planning.topic
    hashtags = upload_config.get(platform, {}).get("hashtags", [])
    hashtag_str = " ".join(hashtags) if hashtags else ""
    caption = f"{topic}\n\n{hashtag_str}".strip()

    print(f"[업로드] 플랫폼: {platform}")
    print(f"  영상: {video_path}")
    print(f"  캡션: {caption[:50]}...")

    try:
        if platform == "instagram":
            import os
            result = upload_instagram(
                video_path=video_path,
                caption=caption,
                access_token=os.environ.get("INSTAGRAM_ACCESS_TOKEN", ""),
                ig_user_id=os.environ.get("INSTAGRAM_USER_ID", ""),
            )
            manifest.upload.instagram.status = "uploaded"
            manifest.upload.instagram.post_id = result.get("id", "")

        elif platform == "youtube":
            tags = upload_config.get("youtube", {}).get("tags", [])
            category = upload_config.get("youtube", {}).get("category", "22")
            result = upload_youtube(
                video_path=video_path,
                title=topic,
                description=caption,
                tags=tags,
                category=category,
            )
            manifest.upload.youtube.status = "uploaded"
            manifest.upload.youtube.post_id = result.get("id", "")

        else:
            print(f"  [업로드] 지원하지 않는 플랫폼: {platform}")
            return

    except NotImplementedError as e:
        print(f"\n  [업로드] 설정 필요:\n{e}")
        return
    except Exception as e:
        print(f"  [업로드] 실패: {e}")
        if platform == "instagram":
            manifest.upload.instagram.status = "failed"
            manifest.upload.instagram.error = str(e)
        elif platform == "youtube":
            manifest.upload.youtube.status = "failed"
            manifest.upload.youtube.error = str(e)

    manifest.stage = PipelineStage.UPLOAD
    save_manifest(manifest)

    # 업로드 로그 저장
    log_path = project_dir / "06_upload" / "upload_log.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        manifest.upload.model_dump_json(indent=2),
        encoding="utf-8",
    )
    print(f"\n[업로드] 로그 저장: {log_path}")
