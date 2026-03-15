"""Stage 02: 이미지 생성 — Flux + IP-Adapter 얼굴 일관성."""

from __future__ import annotations

from pathlib import Path

from src.clients import fal_client
from src.manifest import get_project_dir, load_manifest, save_manifest
from src.models.project import PipelineStage
from src.stages.s01_planning import load_template


def _upload_local_image(image_path: Path) -> str:
    """로컬 이미지를 fal.ai에 업로드하고 URL을 반환한다.

    fal.ai는 공개 URL을 필요로 하므로 fal storage에 업로드한다.
    """
    import httpx
    url = "https://fal.run/fal-ai/any-llm/storage/upload"
    headers = {"Authorization": f"Key {fal_client.get_api_key()}"}

    with open(image_path, "rb") as f:
        resp = httpx.post(
            "https://fal.run/fal-ai/workflows/storage/upload",
            headers=headers,
            content=f.read(),
            timeout=60,
        )

    if resp.status_code == 200:
        return resp.json().get("url", "")

    # Fallback: 로컬 파일은 일단 경로만 반환 (실제로는 S3 등 사용 필요)
    return str(image_path)


def generate_reference_character(
    character_description: str,
    output_dir: Path,
    template: dict,
    num_variants: int = 4,
) -> list[Path]:
    """레퍼런스 캐릭터 이미지를 생성한다."""
    style_prefix = template.get("image_generation", {}).get("style_prefix", "")
    negative = template.get("image_generation", {}).get("negative_prompt", "")
    guidance = template.get("image_generation", {}).get("guidance_scale", 7.5)

    prompt = f"{style_prefix}character reference sheet, front view portrait, {character_description}, neutral background, studio lighting, professional photography"

    print(f"  [이미지] 레퍼런스 캐릭터 생성 중... ({num_variants}개 변형)")
    urls = fal_client.generate_image(
        prompt=prompt,
        negative_prompt=negative,
        guidance_scale=guidance,
        num_images=num_variants,
        width=1024,
        height=1024,
    )

    paths = []
    for i, url in enumerate(urls):
        out_path = output_dir / f"ref_variant_{i+1}.png"
        fal_client.download_file(url, out_path)
        paths.append(out_path)
        print(f"  [이미지] 변형 {i+1} 저장: {out_path.name}")

    return paths


def generate_shot_image(
    shot_prompt: str,
    negative_prompt: str,
    face_ref_url: str | None,
    output_path: Path,
    template: dict,
) -> Path:
    """개별 샷의 Key Visual 이미지를 생성한다."""
    guidance = template.get("image_generation", {}).get("guidance_scale", 7.5)

    if face_ref_url:
        urls = fal_client.generate_image_with_face(
            prompt=shot_prompt,
            face_image_url=face_ref_url,
            negative_prompt=negative_prompt,
            guidance_scale=guidance,
        )
    else:
        urls = fal_client.generate_image(
            prompt=shot_prompt,
            negative_prompt=negative_prompt,
            guidance_scale=guidance,
        )

    if urls:
        fal_client.download_file(urls[0], output_path)

    return output_path


def run(project_id: str) -> None:
    """이미지 생성 단계를 실행한다."""
    manifest = load_manifest(project_id)
    template = load_template(manifest.template)
    project_dir = get_project_dir(project_id)
    ref_dir = project_dir / "02_images" / "reference"
    raw_dir = project_dir / "02_images" / "raw"

    # 1. 레퍼런스 캐릭터 생성
    face_ref_url = None
    for char in manifest.planning.characters:
        if char.reference_image_path:
            print(f"  [이미지] 캐릭터 '{char.name}' 레퍼런스 이미 존재, 스킵")
            continue

        variants = generate_reference_character(
            char.description, ref_dir, template
        )

        if variants:
            # 첫 번째 변형을 기본 선택 (실제로는 사용자 선택 필요)
            selected = variants[0]
            char.reference_image_path = str(selected)
            manifest.assets.reference_characters[char.name] = str(selected)
            print(f"  [이미지] 캐릭터 '{char.name}' 레퍼런스 설정: {selected.name}")

    # 메인 캐릭터의 레퍼런스 URL 가져오기
    if manifest.planning.characters:
        main_ref = manifest.planning.characters[0].reference_image_path
        if main_ref:
            # TODO: 로컬 파일을 공개 URL로 변환 필요
            face_ref_url = main_ref

    # 2. 샷별 이미지 생성
    print(f"\n[이미지] {len(manifest.planning.shots)}개 샷 이미지 생성 시작")
    for shot in manifest.planning.shots:
        if shot.image_path:
            print(f"  [이미지] 샷 #{shot.shot_id} 이미 존재, 스킵")
            continue

        out_path = raw_dir / f"shot_{shot.shot_id:03d}.png"
        print(f"  [이미지] 샷 #{shot.shot_id} 생성 중...")

        generate_shot_image(
            shot_prompt=shot.image_prompt,
            negative_prompt=shot.image_negative_prompt,
            face_ref_url=face_ref_url,
            output_path=out_path,
            template=template,
        )

        shot.image_path = str(out_path)
        # End 프레임이 필요한 경우
        if shot.needs_end_frame:
            end_path = raw_dir / f"shot_{shot.shot_id:03d}_end.png"
            end_prompt = shot.image_prompt.replace("start frame", "end frame")
            generate_shot_image(
                shot_prompt=end_prompt,
                negative_prompt=shot.image_negative_prompt,
                face_ref_url=face_ref_url,
                output_path=end_path,
                template=template,
            )
            shot.end_image_path = str(end_path)

        print(f"  [이미지] 샷 #{shot.shot_id} 완료")

    # 3. 업스케일링
    print("\n[이미지] 업스케일링 시작...")
    from src.utils.upscale import upscale_images
    upscaled_dir = project_dir / "02_images" / "upscaled"
    for shot in manifest.planning.shots:
        if shot.image_path and not shot.image_upscaled_path:
            src_path = Path(shot.image_path)
            dst_path = upscaled_dir / src_path.name
            upscale_images(src_path, dst_path)
            shot.image_upscaled_path = str(dst_path)

    # 4. 저장
    manifest.stage = PipelineStage.IMAGE_GEN
    save_manifest(manifest)
    print(f"\n[이미지] 완료! {len(manifest.planning.shots)}개 이미지 생성")
