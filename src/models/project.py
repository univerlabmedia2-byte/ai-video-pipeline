from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field

from src.models.shot import CharacterRef, Shot


class PipelineStage(str, Enum):
    INIT = "init"
    PLANNING = "planning"
    IMAGE_GEN = "image_gen"
    VIDEO_GEN = "video_gen"
    VOICE = "voice"
    EDITING = "editing"
    UPLOAD = "upload"
    DONE = "done"


class ProjectConfig(BaseModel):
    """프로젝트 설정."""

    duration_target_sec: int = 60
    aspect_ratio: str = "9:16"
    resolution: str = "1080x1920"
    language: str = "ko"
    fps: int = 30
    style: str = ""


class PlanningData(BaseModel):
    """기획 단계 데이터."""

    topic: str = ""
    script: str = ""
    characters: list[CharacterRef] = Field(default_factory=list)
    shots: list[Shot] = Field(default_factory=list)


class UploadPlatformStatus(BaseModel):
    """개별 플랫폼 업로드 상태."""

    status: str = "pending"  # pending, uploaded, failed
    post_id: str = ""
    url: str = ""
    error: str = ""


class UploadStatus(BaseModel):
    """업로드 상태."""

    instagram: UploadPlatformStatus = Field(default_factory=UploadPlatformStatus)
    youtube: UploadPlatformStatus = Field(default_factory=UploadPlatformStatus)
    tiktok: UploadPlatformStatus = Field(default_factory=UploadPlatformStatus)


class AssetsData(BaseModel):
    """생성된 에셋 경로."""

    reference_characters: dict[str, str] = Field(
        default_factory=dict, description="캐릭터명 → 레퍼런스 이미지 경로"
    )
    voice_full: str = ""
    final_video: str = ""


class ProjectManifest(BaseModel):
    """프로젝트 매니페스트 — 전체 파이프라인의 중앙 데이터."""

    project_id: str
    template: str = "general"
    stage: PipelineStage = PipelineStage.INIT

    config: ProjectConfig = Field(default_factory=ProjectConfig)
    planning: PlanningData = Field(default_factory=PlanningData)
    assets: AssetsData = Field(default_factory=AssetsData)
    upload: UploadStatus = Field(default_factory=UploadStatus)
