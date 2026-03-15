"""Stage 04: 보이스 — ElevenLabs TTS 나레이션 생성."""

from __future__ import annotations

from pathlib import Path

from src.clients.elevenlabs_client import get_audio_duration, text_to_speech
from src.manifest import get_project_dir, load_manifest, save_manifest
from src.models.project import PipelineStage
from src.stages.s01_planning import load_template


def run(project_id: str) -> None:
    """보이스 생성 단계를 실행한다."""
    manifest = load_manifest(project_id)
    template = load_template(manifest.template)
    project_dir = get_project_dir(project_id)
    segments_dir = project_dir / "04_voice" / "segments"

    voice_config = template.get("voice", {})
    voice_id = voice_config.get("voice_id", "")

    if not voice_id:
        raise ValueError(
            "voice_id가 설정되지 않았습니다. "
            "config/templates/{template}.yaml 또는 ElevenLabs에서 보이스를 선택하세요."
        )

    stability = voice_config.get("stability", 0.7)
    similarity = voice_config.get("similarity_boost", 0.8)
    style = voice_config.get("style", 0.5)
    model_id = voice_config.get("model", "eleven_v3")

    print(f"[보이스] {len(manifest.planning.shots)}개 샷 나레이션 생성 시작")

    for shot in manifest.planning.shots:
        if shot.voice_path:
            print(f"  [보이스] 샷 #{shot.shot_id} 이미 존재, 스킵")
            continue

        if not shot.narration.strip():
            print(f"  [보이스] 샷 #{shot.shot_id} 나레이션 없음, 스킵")
            continue

        output_path = segments_dir / f"shot_{shot.shot_id:03d}.mp3"
        print(f"  [보이스] 샷 #{shot.shot_id} 생성 중...")

        text_to_speech(
            text=shot.narration,
            voice_id=voice_id,
            output_path=output_path,
            model_id=model_id,
            stability=stability,
            similarity_boost=similarity,
            style=style,
        )

        shot.voice_path = str(output_path)

        # 실제 오디오 길이 측정 후 샷 duration 업데이트
        try:
            actual_duration = get_audio_duration(output_path)
            shot.duration_sec = max(shot.duration_sec, actual_duration)
            print(f"  [보이스] 샷 #{shot.shot_id} 완료 ({actual_duration:.1f}초)")
        except Exception:
            print(f"  [보이스] 샷 #{shot.shot_id} 완료")

    # 전체 나레이션 합치기
    print("\n[보이스] 전체 나레이션 병합 중...")
    full_narration_path = project_dir / "04_voice" / "narration_full.mp3"
    _merge_audio_segments(manifest, full_narration_path)
    manifest.assets.voice_full = str(full_narration_path)

    manifest.stage = PipelineStage.VOICE
    save_manifest(manifest)
    completed = sum(1 for s in manifest.planning.shots if s.voice_path)
    print(f"\n[보이스] 완료! {completed}개 세그먼트 생성")


def _merge_audio_segments(manifest, output_path: Path) -> None:
    """오디오 세그먼트를 하나의 파일로 병합한다."""
    try:
        from pydub import AudioSegment

        combined = AudioSegment.empty()
        for shot in sorted(manifest.planning.shots, key=lambda s: s.shot_id):
            if shot.voice_path and Path(shot.voice_path).exists():
                segment = AudioSegment.from_file(shot.voice_path)
                combined += segment
                # 샷 사이 짧은 무음 추가 (200ms)
                combined += AudioSegment.silent(duration=200)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        combined.export(str(output_path), format="mp3")
        print(f"  [보이스] 전체 나레이션: {len(combined)/1000:.1f}초")
    except ImportError:
        print("  [보이스] pydub 미설치, 병합 스킵")
