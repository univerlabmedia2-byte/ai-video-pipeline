"""이미지 업스케일링 유틸리티.

Real-ESRGAN 설치 시 GPU 업스케일링, 미설치 시 Pillow 기반 fallback.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image


def upscale_images(
    input_path: Path,
    output_path: Path,
    target_width: int = 1080,
    target_height: int = 1920,
    scale: int = 2,
) -> Path:
    """이미지를 업스케일링한다."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        return _upscale_realesrgan(input_path, output_path, scale)
    except ImportError:
        print("    [업스케일] Real-ESRGAN 미설치, Pillow LANCZOS fallback 사용")
        return _upscale_pillow(input_path, output_path, target_width, target_height)


def _upscale_realesrgan(input_path: Path, output_path: Path, scale: int) -> Path:
    """Real-ESRGAN을 사용한 업스케일링."""
    from realesrgan import RealESRGANer
    from basicsr.archs.rrdbnet_arch import RRDBNet
    import numpy as np
    import cv2

    model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32)
    upsampler = RealESRGANer(
        scale=scale,
        model_path=None,  # 자동 다운로드
        model=model,
        half=False,
    )

    img = cv2.imread(str(input_path), cv2.IMREAD_UNCHANGED)
    output, _ = upsampler.enhance(img, outscale=scale)
    cv2.imwrite(str(output_path), output)
    return output_path


def _upscale_pillow(
    input_path: Path,
    output_path: Path,
    target_width: int,
    target_height: int,
) -> Path:
    """Pillow LANCZOS 리사이즈 (fallback)."""
    img = Image.open(input_path)

    # 타겟 비율에 맞게 리사이즈
    img_ratio = img.width / img.height
    target_ratio = target_width / target_height

    if img_ratio > target_ratio:
        new_height = target_height
        new_width = int(new_height * img_ratio)
    else:
        new_width = target_width
        new_height = int(new_width / img_ratio)

    img_resized = img.resize((new_width, new_height), Image.LANCZOS)

    # 중앙 크롭
    left = (new_width - target_width) // 2
    top = (new_height - target_height) // 2
    img_cropped = img_resized.crop((left, top, left + target_width, top + target_height))

    img_cropped.save(output_path, quality=95)
    print(f"    [업스케일] {input_path.name} → {target_width}x{target_height}")
    return output_path
