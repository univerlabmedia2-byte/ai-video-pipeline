"""ASS 자막 파일 생성 유틸리티."""

from __future__ import annotations

from pathlib import Path

from src.models.shot import Shot


def generate_ass(
    shots: list[Shot],
    output_path: Path,
    font_name: str = "NotoSansKR-Bold",
    font_size: int = 48,
    primary_color: str = "&H00FFFFFF",
    outline_color: str = "&H00000000",
    outline_width: int = 3,
    margin_bottom: int = 120,
    position: str = "bottom_center",
    resolution_x: int = 1080,
    resolution_y: int = 1920,
) -> Path:
    """Shot 데이터에서 ASS 자막 파일을 생성한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # ASS 정렬 코드
    alignment = 2  # bottom center
    if position == "center":
        alignment = 5  # middle center
    elif position == "top_center":
        alignment = 8

    header = f"""[Script Info]
Title: AI Video Pipeline Subtitles
ScriptType: v4.00+
PlayResX: {resolution_x}
PlayResY: {resolution_y}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},{primary_color},&H000000FF,{outline_color},&H80000000,-1,0,0,0,100,100,0,0,1,{outline_width},0,{alignment},30,30,{margin_bottom},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []
    current_time = 0.0

    for shot in sorted(shots, key=lambda s: s.shot_id):
        subtitle_text = shot.subtitle.strip()
        if not subtitle_text:
            current_time += shot.duration_sec
            continue

        start = _format_time(current_time)
        end = _format_time(current_time + shot.duration_sec)

        # 줄바꿈 처리
        text = subtitle_text.replace("\n", "\\N")

        events.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")
        current_time += shot.duration_sec

    content = header + "\n".join(events) + "\n"
    output_path.write_text(content, encoding="utf-8")
    return output_path


def _format_time(seconds: float) -> str:
    """초를 ASS 타임코드 형식으로 변환 (H:MM:SS.cc)."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds % 1) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def generate_srt(shots: list[Shot], output_path: Path) -> Path:
    """Shot 데이터에서 SRT 자막 파일을 생성한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    entries = []
    current_time = 0.0
    idx = 1

    for shot in sorted(shots, key=lambda s: s.shot_id):
        subtitle_text = shot.subtitle.strip()
        if not subtitle_text:
            current_time += shot.duration_sec
            continue

        start = _format_srt_time(current_time)
        end = _format_srt_time(current_time + shot.duration_sec)

        entries.append(f"{idx}\n{start} --> {end}\n{subtitle_text}\n")
        idx += 1
        current_time += shot.duration_sec

    content = "\n".join(entries)
    output_path.write_text(content, encoding="utf-8")
    return output_path


def _format_srt_time(seconds: float) -> str:
    """초를 SRT 타임코드 형식으로 변환 (HH:MM:SS,mmm)."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
