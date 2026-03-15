"""로컬 Flux 이미지 생성 클라이언트 (Apple Silicon MPS 지원).

FLUX.1-dev 모델을 로컬에서 실행한다.
첫 실행 시 HuggingFace에서 모델을 다운로드한다 (~12GB).

요구사항:
  pip install torch diffusers transformers accelerate sentencepiece protobuf
"""

from __future__ import annotations

from pathlib import Path

# 모듈 레벨 캐시 — 모델 로딩은 한 번만
_pipe = None


def _get_pipe():
    """Flux 파이프라인을 로드하고 캐시한다."""
    global _pipe
    if _pipe is not None:
        return _pipe

    import torch
    from diffusers import FluxPipeline

    print("[Flux 로컬] 모델 로딩 중... (첫 실행 시 다운로드 ~12GB)")

    # Apple Silicon MPS
    if torch.backends.mps.is_available():
        device = "mps"
        dtype = torch.float16
    elif torch.cuda.is_available():
        device = "cuda"
        dtype = torch.float16
    else:
        device = "cpu"
        dtype = torch.float32
        print("[Flux 로컬] 경고: GPU 없이 CPU로 실행합니다. 매우 느릴 수 있습니다.")

    _pipe = FluxPipeline.from_pretrained(
        "black-forest-labs/FLUX.1-dev",
        torch_dtype=dtype,
    )
    _pipe = _pipe.to(device)

    # 메모리 최적화
    _pipe.enable_attention_slicing()
    if hasattr(_pipe, "enable_model_cpu_offload") and device != "cpu":
        _pipe.enable_model_cpu_offload()

    print(f"[Flux 로컬] 모델 로딩 완료 (device: {device})")
    return _pipe


def generate_image(
    prompt: str,
    negative_prompt: str = "",
    width: int = 1080,
    height: int = 1920,
    guidance_scale: float = 7.5,
    num_images: int = 1,
    num_inference_steps: int = 30,
    output_dir: Path | None = None,
) -> list[Path]:
    """로컬 Flux로 이미지를 생성한다.

    Returns:
        생성된 이미지 파일 경로 목록
    """
    pipe = _get_pipe()

    if output_dir is None:
        output_dir = Path("/tmp/flux_output")
    output_dir.mkdir(parents=True, exist_ok=True)

    # 메모리 절약: 해상도 제한 (24GB에서 안정적인 최대)
    max_pixels = 1024 * 1024  # ~1MP
    if width * height > max_pixels:
        scale = (max_pixels / (width * height)) ** 0.5
        width = int(width * scale) // 8 * 8
        height = int(height * scale) // 8 * 8
        print(f"[Flux 로컬] 메모리 절약을 위해 해상도 조정: {width}x{height}")

    images = pipe(
        prompt=prompt,
        width=width,
        height=height,
        guidance_scale=guidance_scale,
        num_images_per_prompt=num_images,
        num_inference_steps=num_inference_steps,
    ).images

    paths = []
    for i, img in enumerate(images):
        import time
        filename = f"flux_{int(time.time())}_{i}.png"
        path = output_dir / filename
        img.save(path)
        paths.append(path)

    return paths
