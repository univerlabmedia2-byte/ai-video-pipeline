"""전체 파이프라인 오케스트레이터."""

from __future__ import annotations

from rich.console import Console

from src.manifest import generate_project_id, init_project, load_manifest

console = Console()


def run_pipeline(
    topic: str,
    template: str = "general",
    skip_upload: bool = True,
) -> str:
    """전체 파이프라인을 순차 실행한다.

    Returns:
        project_id
    """
    project_id = generate_project_id(topic)

    console.print(f"\n[bold green]{'='*60}[/bold green]")
    console.print(f"[bold]AI 영상 파이프라인 시작[/bold]")
    console.print(f"  프로젝트: {project_id}")
    console.print(f"  주제: {topic}")
    console.print(f"  템플릿: {template}")
    console.print(f"[bold green]{'='*60}[/bold green]\n")

    # 프로젝트 초기화
    init_project(project_id, template, topic)

    # Stage 1: 기획
    console.print("\n[bold cyan]▶ Stage 1: 기획[/bold cyan]")
    from src.stages.s01_planning import run as run_planning
    run_planning(project_id)

    # 스크립트 검수 포인트
    manifest = load_manifest(project_id)
    console.print(f"\n[yellow]스크립트 검수[/yellow]")
    console.print(f"  샷 수: {len(manifest.planning.shots)}")
    console.print(f"  캐릭터: {len(manifest.planning.characters)}명")
    for shot in manifest.planning.shots[:3]:
        console.print(f"  샷 #{shot.shot_id}: {shot.description[:50]}")
    if len(manifest.planning.shots) > 3:
        console.print(f"  ... 외 {len(manifest.planning.shots) - 3}개")

    response = input("\n계속 진행하시겠습니까? (y/n/edit): ").strip().lower()
    if response == "n":
        console.print("[red]파이프라인 중단[/red]")
        return project_id
    elif response == "edit":
        console.print("[yellow]project.json을 수정한 후 개별 단계를 다시 실행하세요.[/yellow]")
        return project_id

    # Stage 2: 이미지 생성
    console.print("\n[bold cyan]▶ Stage 2: 이미지 생성[/bold cyan]")
    from src.stages.s02_image_gen import run as run_images
    run_images(project_id)

    # 이미지 검수 포인트
    response = input("\n이미지를 확인하고 계속 진행하시겠습니까? (y/n): ").strip().lower()
    if response == "n":
        console.print("[yellow]이미지를 수정한 후 개별 단계를 다시 실행하세요.[/yellow]")
        return project_id

    # Stage 3: 영상 생성
    console.print("\n[bold cyan]▶ Stage 3: 영상 생성[/bold cyan]")
    from src.stages.s03_video_gen import run as run_videos
    run_videos(project_id)

    # Stage 4: 보이스
    console.print("\n[bold cyan]▶ Stage 4: 보이스[/bold cyan]")
    from src.stages.s04_voice import run as run_voice
    run_voice(project_id)

    # Stage 5: 편집
    console.print("\n[bold cyan]▶ Stage 5: 편집[/bold cyan]")
    from src.stages.s05_editing import run as run_editing
    run_editing(project_id)

    # Stage 6: 업로드 (선택)
    if not skip_upload:
        console.print("\n[bold cyan]▶ Stage 6: 업로드[/bold cyan]")
        from src.stages.s06_upload import run as run_upload
        run_upload(project_id)

    console.print(f"\n[bold green]{'='*60}[/bold green]")
    console.print(f"[bold]파이프라인 완료![/bold]")

    manifest = load_manifest(project_id)
    if manifest.assets.final_video:
        console.print(f"  최종 영상: {manifest.assets.final_video}")
    console.print(f"[bold green]{'='*60}[/bold green]\n")

    return project_id
