"""Claude API 클라이언트 래퍼."""

from __future__ import annotations

import json
import os

import anthropic


def get_client() -> anthropic.Anthropic:
    """Anthropic 클라이언트를 반환한다."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY 환경변수를 설정하세요.")
    return anthropic.Anthropic(api_key=api_key)


def generate_text(
    system_prompt: str,
    user_prompt: str,
    model: str = "claude-sonnet-4-20250514",
    max_tokens: int = 4096,
    temperature: float = 0.7,
) -> str:
    """Claude API로 텍스트를 생성한다."""
    client = get_client()
    message = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return message.content[0].text


def generate_json(
    system_prompt: str,
    user_prompt: str,
    model: str = "claude-sonnet-4-20250514",
    max_tokens: int = 8192,
    temperature: float = 0.5,
) -> dict | list:
    """Claude API로 JSON 구조화 데이터를 생성한다.

    응답에서 JSON 블록을 추출하여 파싱한다.
    """
    full_system = (
        system_prompt
        + "\n\n중요: 반드시 유효한 JSON 형식으로만 응답하세요. "
        "```json 블록으로 감싸서 출력하세요."
    )

    raw = generate_text(full_system, user_prompt, model, max_tokens, temperature)

    # ```json ... ``` 블록 추출
    if "```json" in raw:
        start = raw.index("```json") + len("```json")
        end = raw.index("```", start)
        json_str = raw[start:end].strip()
    elif "```" in raw:
        start = raw.index("```") + len("```")
        end = raw.index("```", start)
        json_str = raw[start:end].strip()
    else:
        json_str = raw.strip()

    return json.loads(json_str)
