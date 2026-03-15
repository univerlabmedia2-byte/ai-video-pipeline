"""FFmpeg 커맨드 빌더 유틸리티."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

# ~/.local/bin 에 설치된 ffmpeg를 찾을 수 있도록 PATH 보장
_LOCAL_BIN = str(Path.home() / ".local" / "bin")
if _LOCAL_BIN not in os.environ.get("PATH", ""):
    os.environ["PATH"] = _LOCAL_BIN + os.pathsep + os.environ.get("PATH", "")


def _ffmpeg_cmd() -> str:
    """ffmpeg 실행 경로를 반환한다."""
    return shutil.which("ffmpeg") or "ffmpeg"


def _ffprobe_cmd() -> str:
    """ffprobe 실행 경로를 반환한다."""
    return shutil.which("ffprobe") or "ffprobe"


def check_ffmpeg() -> bool:
    """FFmpeg 설치 여부를 확인한다."""
    try:
        subprocess.run([_ffmpeg_cmd(), "-version"], capture_output=True, check=True)
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


def get_duration(file_path: str | Path) -> float:
    """미디어 파일의 길이(초)를 반환한다."""
    result = subprocess.run(
        [
            _ffprobe_cmd(), "-v", "quiet",
            "-show_entries", "format=duration",
            "-of", "csv=p=0",
            str(file_path),
        ],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


def concat_videos(
    video_paths: list[Path],
    output_path: Path,
    transition: str = "crossfade",
    transition_duration: float = 0.4,
) -> Path:
    """비디오 클립들을 연결한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if transition == "none" or len(video_paths) <= 1:
        return _concat_simple(video_paths, output_path)

    return _concat_with_crossfade(video_paths, output_path, transition_duration)


def _concat_simple(video_paths: list[Path], output_path: Path) -> Path:
    """단순 연결 (전환 효과 없음)."""
    list_file = output_path.parent / "concat_list.txt"
    with open(list_file, "w") as f:
        for vp in video_paths:
            f.write(f"file '{vp.resolve()}'\n")

    subprocess.run(
        [
            _ffmpeg_cmd(), "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-c", "copy",
            str(output_path),
        ],
        check=True, capture_output=True,
    )
    list_file.unlink(missing_ok=True)
    return output_path


def _concat_with_crossfade(
    video_paths: list[Path],
    output_path: Path,
    duration: float,
) -> Path:
    """크로스페이드 전환으로 연결한다."""
    if len(video_paths) == 1:
        return _concat_simple(video_paths, output_path)

    # FFmpeg filter_complex로 크로스페이드
    inputs = []
    for vp in video_paths:
        inputs.extend(["-i", str(vp)])

    # 필터 체인 구성
    n = len(video_paths)
    filter_parts = []
    offset = 0.0

    for i in range(n):
        filter_parts.append(f"[{i}:v]setpts=PTS-STARTPTS[v{i}];")

    # 순차적 xfade
    if n == 2:
        d0 = get_duration(video_paths[0])
        offset = d0 - duration
        filter_parts.append(
            f"[v0][v1]xfade=transition=fade:duration={duration}:offset={offset}[vout];"
        )
        last_label = "vout"
    elif n > 2:
        d0 = get_duration(video_paths[0])
        offset = d0 - duration
        filter_parts.append(
            f"[v0][v1]xfade=transition=fade:duration={duration}:offset={offset}[xf0];"
        )
        for i in range(2, n):
            di = get_duration(video_paths[i - 1])
            offset += di - duration
            prev = f"xf{i-2}"
            curr = f"xf{i-1}" if i < n - 1 else "vout"
            filter_parts.append(
                f"[{prev}][v{i}]xfade=transition=fade:duration={duration}:offset={offset}[{curr}];"
            )
        last_label = "vout"
    else:
        last_label = "v0"

    filter_complex = "".join(filter_parts).rstrip(";")

    cmd = [
        _ffmpeg_cmd(), "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", f"[{last_label}]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p",
        str(output_path),
    ]

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def add_audio(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    audio_volume_db: float = 0,
) -> Path:
    """비디오에 오디오를 추가한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    volume_filter = f"volume={audio_volume_db}dB" if audio_volume_db != 0 else ""

    cmd = [_ffmpeg_cmd(), "-y", "-i", str(video_path), "-i", str(audio_path)]

    if volume_filter:
        cmd.extend(["-filter_complex", f"[1:a]{volume_filter}[a]", "-map", "0:v", "-map", "[a]"])
    else:
        cmd.extend(["-map", "0:v", "-map", "1:a"])

    cmd.extend([
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest",
        str(output_path),
    ])

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def mix_audio(
    narration_path: Path,
    bgm_path: Path,
    output_path: Path,
    bgm_volume_db: float = -18,
) -> Path:
    """나레이션과 BGM을 믹싱한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        _ffmpeg_cmd(), "-y",
        "-i", str(narration_path),
        "-i", str(bgm_path),
        "-filter_complex",
        f"[1:a]volume={bgm_volume_db}dB[bgm];"
        f"[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[out]",
        "-map", "[out]",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        str(output_path),
    ]

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def burn_subtitles(
    video_path: Path,
    subtitle_path: Path,
    output_path: Path,
) -> Path:
    """자막을 비디오에 하드코딩한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # ASS 또는 SRT 자막 burn-in
    subtitle_ext = subtitle_path.suffix.lower()
    if subtitle_ext == ".ass":
        vf = f"ass={subtitle_path.resolve()}"
    else:
        vf = f"subtitles={subtitle_path.resolve()}"

    cmd = [
        _ffmpeg_cmd(), "-y",
        "-i", str(video_path),
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "copy",
        "-pix_fmt", "yuv420p",
        str(output_path),
    ]

    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def export_final(
    video_path: Path,
    output_path: Path,
    max_size_mb: int = 50,
) -> Path:
    """최종 비디오를 플랫폼 업로드용으로 인코딩한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        _ffmpeg_cmd(), "-y",
        "-i", str(video_path),
        "-c:v", "libx264", "-preset", "slow", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(output_path),
    ]

    subprocess.run(cmd, check=True, capture_output=True)

    # 파일 크기 체크
    size_mb = output_path.stat().st_size / (1024 * 1024)
    if size_mb > max_size_mb:
        print(f"  [FFmpeg] 경고: 파일 크기 {size_mb:.1f}MB > {max_size_mb}MB 제한")

    return output_path
