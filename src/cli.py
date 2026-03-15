"""AI Video Pipeline CLI."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from src.manifest import generate_project_id, init_project, list_projects, load_manifest

app = typer.Typer(name="avp", help="AI 숏폼 영상 자동화 파이프라인")
console = Console()


@app.command()
def new(
    topic: str = typer.Argument(help="영상 주제"),
    template: str = typer.Option("general", "--template", "-t", help="장르 템플릿"),
    project_id: str = typer.Option("", "--id", help="프로젝트 ID (미지정 시 자동 생성)"),
):
    """새 프로젝트를 생성한다."""
    if not project_id:
        project_id = generate_project_id(topic)

    manifest = init_project(project_id, template, topic)
    console.print(f"[green]프로젝트 생성 완료:[/green] {manifest.project_id}")
    console.print(f"  템플릿: {template}")
    console.print(f"  주제: {topic}")


@app.command()
def plan(
    project_id: str = typer.Argument(help="프로젝트 ID"),
):
    """기획 단계를 실행한다 (스크립트 + 샷 생성)."""
    from src.stages.s01_planning import run
    run(project_id)


@app.command()
def images(
    project_id: str = typer.Argument(help="프로젝트 ID"),
):
    """이미지 생성 단계를 실행한다."""
    from src.stages.s02_image_gen import run
    run(project_id)


@app.command()
def videos(
    project_id: str = typer.Argument(help="프로젝트 ID"),
):
    """영상 생성 단계를 실행한다."""
    from src.stages.s03_video_gen import run
    run(project_id)


@app.command()
def voice(
    project_id: str = typer.Argument(help="프로젝트 ID"),
):
    """보이스 생성 단계를 실행한다."""
    from src.stages.s04_voice import run
    run(project_id)


@app.command()
def edit(
    project_id: str = typer.Argument(help="프로젝트 ID"),
):
    """편집 단계를 실행한다."""
    from src.stages.s05_editing import run
    run(project_id)


@app.command()
def upload(
    project_id: str = typer.Argument(help="프로젝트 ID"),
    platform: str = typer.Option("instagram", "--platform", "-p", help="업로드 플랫폼"),
):
    """업로드 단계를 실행한다."""
    from src.stages.s06_upload import run
    run(project_id, platform)


@app.command()
def run_all(
    topic: str = typer.Argument(help="영상 주제"),
    template: str = typer.Option("general", "--template", "-t", help="장르 템플릿"),
):
    """전체 파이프라인을 실행한다."""
    from src.pipeline import run_pipeline
    run_pipeline(topic, template)


@app.command()
def status(
    project_id: str = typer.Argument(help="프로젝트 ID"),
):
    """프로젝트 상태를 확인한다."""
    manifest = load_manifest(project_id)

    console.print(f"\n[bold]프로젝트:[/bold] {manifest.project_id}")
    console.print(f"[bold]템플릿:[/bold] {manifest.template}")
    console.print(f"[bold]단계:[/bold] {manifest.stage.value}")
    console.print(f"[bold]주제:[/bold] {manifest.planning.topic}")

    if manifest.planning.shots:
        console.print(f"\n[bold]샷 수:[/bold] {len(manifest.planning.shots)}")

        table = Table(title="샷 목록")
        table.add_column("#", style="cyan", width=3)
        table.add_column("길이", width=5)
        table.add_column("설명", width=40)
        table.add_column("이미지", width=5)
        table.add_column("영상", width=5)
        table.add_column("음성", width=5)

        for shot in manifest.planning.shots:
            table.add_row(
                str(shot.shot_id),
                f"{shot.duration_sec}s",
                shot.description[:40],
                "O" if shot.image_path else "-",
                "O" if shot.video_path else "-",
                "O" if shot.voice_path else "-",
            )
        console.print(table)


@app.command(name="list")
def list_cmd():
    """모든 프로젝트 목록을 보여준다."""
    projects = list_projects()
    if not projects:
        console.print("[yellow]프로젝트가 없습니다.[/yellow]")
        return

    table = Table(title="프로젝트 목록")
    table.add_column("ID", style="cyan")
    table.add_column("템플릿")
    table.add_column("단계")
    table.add_column("주제")

    for p in projects:
        table.add_row(p["project_id"], p["template"], p["stage"], p["topic"][:30])
    console.print(table)


if __name__ == "__main__":
    app()
