"""Stage 01: 기획 — 스크립트 생성 + 스토리보드(샷 분해)."""

from __future__ import annotations

from pathlib import Path

import yaml

from src.clients.claude_client import generate_json, generate_text
from src.manifest import get_project_dir, load_manifest, save_manifest
from src.models.project import PipelineStage
from src.models.shot import CharacterRef, Shot


CONFIG_DIR = Path(__file__).parent.parent.parent / "config"


def load_template(template_name: str) -> dict:
    """장르 템플릿 YAML을 로드한다."""
    template_path = CONFIG_DIR / "templates" / f"{template_name}.yaml"
    if not template_path.exists():
        raise FileNotFoundError(f"템플릿을 찾을 수 없습니다: {template_name}")
    return yaml.safe_load(template_path.read_text(encoding="utf-8"))


def generate_script(topic: str, template: dict) -> str:
    """주제와 템플릿을 기반으로 나레이션 스크립트를 생성한다."""
    system_prompt = template["planning"]["system_prompt"]
    duration = template["planning"].get("duration_target_sec", 60)
    shot_count = template["planning"].get("shot_count_target", 10)

    user_prompt = f"""다음 주제로 숏폼 영상 나레이션 스크립트를 작성해주세요.

주제: {topic}

요구사항:
- 총 길이: 약 {duration}초
- 약 {shot_count}개의 씬으로 구성
- 각 씬의 나레이션은 자연스럽게 이어지도록
- 첫 3초 안에 시청자의 관심을 사로잡는 훅(Hook) 포함
- 마지막에 CTA(행동 유도) 포함
- 한국어로 작성

전체 나레이션 스크립트를 작성해주세요. 씬 구분 없이 하나의 흐름으로 작성합니다."""

    return generate_text(system_prompt, user_prompt)


def generate_shots(topic: str, script: str, template: dict) -> list[dict]:
    """스크립트를 기반으로 씬별 Shot 데이터를 생성한다."""
    system_prompt = """당신은 AI 영상 제작 전문가입니다.
주어진 스크립트를 씬 단위로 분해하고, 각 씬에 대해 이미지 생성 프롬프트와
영상 모션 프롬프트를 작성합니다.

프롬프트 작성 원칙:
- image_prompt: 영어로 작성. 구체적인 구도, 조명, 피사체 묘사. 시네마틱 품질.
- video_prompt: 영어로 작성. 카메라 움직임과 피사체의 동작을 물리적으로 묘사.
- camera_movement: FIXED, ZOOM_IN, ZOOM_OUT, PAN_LEFT, PAN_RIGHT, TILT_UP, TILT_DOWN, TRACKING 중 선택
- needs_end_frame: 카메라 구도가 크게 변하는 경우(패닝, 틸트, 트래킹)에만 true"""

    style_prefix = template.get("image_generation", {}).get("style_prefix", "")
    negative = template.get("image_generation", {}).get("negative_prompt", "")
    duration = template["planning"].get("duration_target_sec", 60)
    shot_count = template["planning"].get("shot_count_target", 10)

    avg_duration = round(duration / shot_count, 1)
    user_prompt = f"""다음 스크립트를 {shot_count}개 내외의 씬으로 분해하고,
각 씬의 상세 데이터를 JSON 배열로 출력해주세요.

주제: {topic}
스크립트:
{script}

이미지 스타일 접두어 (모든 image_prompt 앞에 붙여주세요): {style_prefix}
네거티브 프롬프트: {negative}
총 영상 길이: 약 {duration}초
샷당 평균 길이: 약 {avg_duration}초 (2~5초 범위, 장면에 따라 유동적으로 배분)

각 씬 객체 형식:
{{
  "shot_id": 1,
  "duration_sec": {avg_duration},
  "description": "장면 설명 (한국어)",
  "narration": "나레이션 텍스트 (한국어)",
  "subtitle": "화면 자막 (한국어, 핵심 키워드 중심으로 짧게)",
  "image_prompt": "영문 이미지 생성 프롬프트",
  "image_negative_prompt": "영문 네거티브 프롬프트",
  "video_prompt": "영문 모션/카메라 프롬프트",
  "camera_movement": "FIXED | ZOOM_IN | ...",
  "needs_end_frame": false
}}

주의: 모든 샷의 duration_sec 합이 약 {duration}초가 되도록 맞춰주세요.
JSON 배열만 출력하세요."""

    shots_data = generate_json(system_prompt, user_prompt)

    if isinstance(shots_data, dict) and "shots" in shots_data:
        shots_data = shots_data["shots"]

    return shots_data


def generate_characters(topic: str, script: str, template: dict) -> list[dict]:
    """스크립트에서 반복 등장하는 캐릭터를 추출하고 레퍼런스 설명을 생성한다."""
    archetype = template["planning"].get("character_archetype", "")

    system_prompt = """당신은 AI 영상 제작의 캐릭터 디자인 전문가입니다.
스크립트에서 반복 등장하는 인물을 추출하고, 각 인물의 외형을 상세하게 영문으로 설명합니다.
이 설명은 AI 이미지 생성에 직접 사용됩니다."""

    user_prompt = f"""다음 스크립트에서 반복 등장하는 캐릭터를 추출하고 JSON 배열로 출력해주세요.

주제: {topic}
스크립트: {script}
기본 캐릭터 아키타입: {archetype}

각 캐릭터 객체 형식:
{{
  "name": "캐릭터 이름/역할 (한국어)",
  "description": "상세 외형 설명 (영문, 50단어 이상). 나이, 성별, 체형, 헤어, 의상, 표정, 피부톤 등 포함",
  "appears_in_shots": [1, 2, 3]
}}

캐릭터가 없으면 빈 배열 []을 출력하세요.
JSON 배열만 출력하세요."""

    return generate_json(system_prompt, user_prompt)


def run(project_id: str) -> None:
    """기획 단계를 실행한다."""
    manifest = load_manifest(project_id)
    template = load_template(manifest.template)
    topic = manifest.planning.topic

    if not topic:
        raise ValueError("프로젝트 주제(topic)가 설정되지 않았습니다.")

    # 1. 스크립트 생성
    print(f"[기획] 스크립트 생성 중... (주제: {topic})")
    script = generate_script(topic, template)
    manifest.planning.script = script

    # 스크립트 파일로도 저장
    project_dir = get_project_dir(project_id)
    (project_dir / "01_planning" / "script.txt").write_text(script, encoding="utf-8")
    print(f"[기획] 스크립트 생성 완료 ({len(script)}자)")

    # 2. 캐릭터 추출
    print("[기획] 캐릭터 추출 중...")
    chars_data = generate_characters(topic, script, template)
    manifest.planning.characters = [CharacterRef.model_validate(c) for c in chars_data]
    print(f"[기획] 캐릭터 {len(chars_data)}명 추출")

    # 3. 샷 분해
    print("[기획] 샷 분해 중...")
    shots_data = generate_shots(topic, script, template)
    manifest.planning.shots = [Shot.model_validate(s) for s in shots_data]
    print(f"[기획] {len(shots_data)}개 샷 생성")

    # 4. 상태 업데이트 및 저장
    manifest.stage = PipelineStage.PLANNING
    save_manifest(manifest)

    # 샷 데이터도 별도 파일로 저장
    import json
    (project_dir / "01_planning" / "shots.json").write_text(
        json.dumps(shots_data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"[기획] 완료! 프로젝트: {project_id}")
    print(f"  스크립트: {project_dir / '01_planning' / 'script.txt'}")
    print(f"  샷 데이터: {project_dir / '01_planning' / 'shots.json'}")
