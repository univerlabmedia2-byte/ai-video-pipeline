"""Stage 05: 편집 — FFmpeg로 자막, 전환, 오디오 믹싱, 최종 익스포트."""

from __future__ import annotations

from pathlib import Path

from src.manifest import get_project_dir, load_manifest, save_manifest
from src.models.project import PipelineStage
from src.stages.s01_planning import load_template
from src.utils import ffmpeg as ff
from src.utils.subtitle import generate_ass, generate_srt


def run(project_id: str) -> None:
    """편집 단계를 실행한다."""
    manifest = load_manifest(project_id)
    template = load_template(manifest.template)
    project_dir = get_project_dir(project_id)
    edit_dir = project_dir / "05_editing"

    if not ff.check_ffmpeg():
        raise RuntimeError("FFmpeg가 설치되어 있지 않습니다. brew install ffmpeg")

    edit_config = template.get("editing", {})
    sub_style = edit_config.get("subtitle_style", {})

    # 1. 자막 생성
    print("[편집] 자막 생성 중...")
    ass_path = generate_ass(
        shots=manifest.planning.shots,
        output_path=edit_dir / "subtitles.ass",
        font_name=sub_style.get("font", "NotoSansKR-Bold"),
        font_size=sub_style.get("size", 48),
        primary_color=sub_style.get("color", "&H00FFFFFF"),
        outline_color=sub_style.get("outline_color", "&H00000000"),
        outline_width=sub_style.get("outline_width", 3),
        margin_bottom=sub_style.get("margin_bottom", 120),
        position=sub_style.get("position", "bottom_center"),
    )
    srt_path = generate_srt(
        shots=manifest.planning.shots,
        output_path=edit_dir / "subtitles.srt",
    )
    print(f"  [편집] ASS: {ass_path.name}, SRT: {srt_path.name}")

    # 2. 비디오 클립 연결
    print("[편집] 클립 연결 중...")
    video_paths = []
    for shot in sorted(manifest.planning.shots, key=lambda s: s.shot_id):
        if shot.video_path and Path(shot.video_path).exists():
            video_paths.append(Path(shot.video_path))

    if not video_paths:
        raise RuntimeError("연결할 비디오 클립이 없습니다.")

    transition = edit_config.get("transition_type", "crossfade")
    transition_dur = edit_config.get("transition_duration_sec", 0.4)

    concat_path = edit_dir / "concat.mp4"
    ff.concat_videos(video_paths, concat_path, transition, transition_dur)
    print(f"  [편집] 연결 완료: {concat_path.name}")

    # 3. 자막 번인
    print("[편집] 자막 번인 중...")
    subtitled_path = edit_dir / "subtitled.mp4"
    ff.burn_subtitles(concat_path, ass_path, subtitled_path)
    print(f"  [편집] 자막 번인 완료")

    # 4. 오디오 믹싱
    current_video = subtitled_path

    if manifest.assets.voice_full and Path(manifest.assets.voice_full).exists():
        print("[편집] 나레이션 추가 중...")
        narration_path = Path(manifest.assets.voice_full)

        # BGM이 있으면 나레이션과 믹싱
        bgm_path_str = edit_config.get("bgm", "")
        if bgm_path_str and Path(bgm_path_str).exists():
            print("[편집] BGM 믹싱 중...")
            bgm_volume = edit_config.get("bgm_volume_db", -18)
            mixed_audio = edit_dir / "mixed_audio.mp3"
            ff.mix_audio(narration_path, Path(bgm_path_str), mixed_audio, bgm_volume)
            audio_to_add = mixed_audio
        else:
            audio_to_add = narration_path

        with_audio_path = edit_dir / "with_audio.mp4"
        ff.add_audio(current_video, audio_to_add, with_audio_path)
        current_video = with_audio_path
        print(f"  [편집] 오디오 추가 완료")

    # 5. 최종 익스포트
    print("[편집] 최종 익스포트 중...")
    final_path = edit_dir / "final.mp4"
    ff.export_final(current_video, final_path)
    manifest.assets.final_video = str(final_path)

    size_mb = final_path.stat().st_size / (1024 * 1024)
    duration = ff.get_duration(final_path)

    manifest.stage = PipelineStage.EDITING
    save_manifest(manifest)

    print(f"\n[편집] 완료!")
    print(f"  최종 영상: {final_path}")
    print(f"  크기: {size_mb:.1f}MB")
    print(f"  길이: {duration:.1f}초")
