"""프로젝트 매니페스트(project.json) CRUD 관리."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from src.models.project import PipelineStage, ProjectManifest


PROJECTS_DIR = Path(__file__).parent.parent / "projects"


def get_project_dir(project_id: str) -> Path:
    """프로젝트 디렉토리 경로 반환."""
    return PROJECTS_DIR / project_id


def init_project(project_id: str, template: str = "general", topic: str = "") -> ProjectManifest:
    """새 프로젝트를 초기화하고 디렉토리 구조를 생성한다."""
    project_dir = get_project_dir(project_id)

    if project_dir.exists():
        raise FileExistsError(f"프로젝트가 이미 존재합니다: {project_id}")

    # 디렉토리 구조 생성
    subdirs = [
        "01_planning",
        "02_images/reference",
        "02_images/raw",
        "02_images/upscaled",
        "03_videos/clips",
        "04_voice/segments",
        "05_editing",
        "06_upload",
    ]
    for subdir in subdirs:
        (project_dir / subdir).mkdir(parents=True, exist_ok=True)

    # 매니페스트 생성
    manifest = ProjectManifest(
        project_id=project_id,
        template=template,
        stage=PipelineStage.INIT,
    )
    manifest.planning.topic = topic

    save_manifest(manifest)
    return manifest


def load_manifest(project_id: str) -> ProjectManifest:
    """프로젝트 매니페스트를 로드한다."""
    project_dir = get_project_dir(project_id)
    manifest_path = project_dir / "project.json"

    if not manifest_path.exists():
        raise FileNotFoundError(f"프로젝트를 찾을 수 없습니다: {project_id}")

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return ProjectManifest.model_validate(data)


def save_manifest(manifest: ProjectManifest) -> Path:
    """프로젝트 매니페스트를 저장한다."""
    project_dir = get_project_dir(manifest.project_id)
    manifest_path = project_dir / "project.json"

    manifest_path.write_text(
        manifest.model_dump_json(indent=2),
        encoding="utf-8",
    )
    return manifest_path


def update_stage(project_id: str, stage: PipelineStage) -> ProjectManifest:
    """프로젝트의 현재 단계를 업데이트한다."""
    manifest = load_manifest(project_id)
    manifest.stage = stage
    save_manifest(manifest)
    return manifest


def list_projects() -> list[dict]:
    """모든 프로젝트 목록을 반환한다."""
    if not PROJECTS_DIR.exists():
        return []

    projects = []
    for project_dir in sorted(PROJECTS_DIR.iterdir()):
        manifest_path = project_dir / "project.json"
        if manifest_path.exists():
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            projects.append({
                "project_id": data.get("project_id", project_dir.name),
                "template": data.get("template", ""),
                "stage": data.get("stage", ""),
                "topic": data.get("planning", {}).get("topic", ""),
            })
    return projects


def generate_project_id(topic: str) -> str:
    """주제에서 프로젝트 ID를 생성한다."""
    date_str = datetime.now().strftime("%Y%m%d")
    # 한글/영문에서 간단한 슬러그 생성
    slug = topic[:20].strip().replace(" ", "-").lower()
    # 특수문자 제거
    slug = "".join(c for c in slug if c.isalnum() or c == "-")
    return f"{slug}-{date_str}" if slug else f"project-{date_str}"
