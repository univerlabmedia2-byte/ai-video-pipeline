from __future__ import annotations

from pydantic import BaseModel, Field


class Shot(BaseModel):
    """개별 씬/샷을 나타내는 데이터 모델."""

    shot_id: int = Field(description="씬 번호 (1부터 시작)")
    duration_sec: float = Field(default=5.0, description="샷 길이 (초)")
    description: str = Field(description="장면 설명 (한국어)")
    narration: str = Field(default="", description="나레이션 텍스트")
    subtitle: str = Field(default="", description="화면에 표시할 자막")

    # 이미지 생성용
    image_prompt: str = Field(default="", description="Flux 이미지 생성 프롬프트 (영문)")
    image_negative_prompt: str = Field(default="", description="네거티브 프롬프트")

    # 영상 생성용
    video_prompt: str = Field(default="", description="Kling 모션 프롬프트 (영문)")
    camera_movement: str = Field(
        default="FIXED",
        description="카메라 움직임: FIXED, ZOOM_IN, ZOOM_OUT, PAN_LEFT, PAN_RIGHT, TILT_UP, TILT_DOWN, TRACKING",
    )
    needs_end_frame: bool = Field(
        default=False,
        description="Start + End 프레임 모두 필요한지 (패닝, 틸트, 트래킹 등)",
    )

    # 생성된 에셋 경로 (파이프라인 진행 중 채워짐)
    image_path: str | None = Field(default=None, description="생성된 이미지 경로")
    image_upscaled_path: str | None = Field(default=None, description="업스케일된 이미지 경로")
    end_image_path: str | None = Field(default=None, description="End 프레임 이미지 경로")
    video_path: str | None = Field(default=None, description="생성된 비디오 클립 경로")
    voice_path: str | None = Field(default=None, description="나레이션 오디오 경로")


class CharacterRef(BaseModel):
    """캐릭터 레퍼런스 정보."""

    name: str = Field(description="캐릭터 이름/역할 (예: '의사', '학부모')")
    description: str = Field(description="캐릭터 외형 설명 (영문, 이미지 생성용)")
    reference_image_path: str | None = Field(default=None, description="레퍼런스 이미지 경로")
    appears_in_shots: list[int] = Field(default_factory=list, description="등장하는 씬 번호 목록")
