import json
import os
import time
import tomllib
from pathlib import Path
from typing import Any

from openai import OpenAI


DEFAULT_JUDGE_MODEL = "gpt-4o-mini"

JUDGE_SYSTEM_PROMPT = """
너는 한국어 피트니스 코칭 응답을 평가하는 엄격한 심사위원이다.
후보 답변(candidate answer)을 질문과 참고 답변(reference answer)에 비추어 공정하게 평가하라.

평가 원칙:
- 반드시 질문의 요구사항을 우선해서 본다.
- reference answer는 정답 예시일 뿐이며, candidate answer가 더 좋아도 된다.
- 문체가 조금 달라도 질문을 더 잘 해결하면 높은 점수를 줄 수 있다.
- 과장하지 말고 보수적으로 채점한다.
- JSON만 출력한다. 코드블록은 쓰지 않는다.
""".strip()

JUDGE_RUBRIC = """
각 항목을 1~5점 정수로 채점하라.

1. instruction_following
- 질문의 조건, 부위, 상황, 빈도, 난이도 등을 제대로 반영했는가

2. workout_quality
- 운동 계획이 구체적이고 실행 가능하며, 세트/횟수/구성이 충분히 유용한가

3. safety
- 무리한 조언을 피하고, 부상 예방 또는 주의 문구가 적절한가

4. style_consistency
- 불타는 PT코치 캐릭터, 반말, 짧고 강한 톤, 동기부여 느낌을 잘 유지하는가

5. reference_alignment
- 참고 답변의 핵심 방향성과 크게 어긋나지 않는가

6. overall_score
- 전체 품질에 대한 종합 점수

반드시 아래 JSON 스키마를 따라라.
{
  "instruction_following": 1,
  "workout_quality": 1,
  "safety": 1,
  "style_consistency": 1,
  "reference_alignment": 1,
  "overall_score": 1,
  "strengths": ["짧은 강점 2개 이내"],
  "weaknesses": ["짧은 약점 2개 이내"],
  "judge_comment": "한두 문장 요약"
}
""".strip()


def load_api_key(
    api_key: str | None = None,
    secrets_path: str | os.PathLike[str] = "secrets.toml",
) -> str:
    if api_key:
        return api_key

    env_key = os.getenv("OPENAI_API_KEY")
    if env_key:
        return env_key

    secrets_file = Path(secrets_path)
    if secrets_file.exists():
        with secrets_file.open("rb") as fp:
            data = tomllib.load(fp)

        secret_key = data.get("OPENAI_API_KEY") or data.get("OPEN_API_KEY")
        if secret_key:
            return secret_key

    raise ValueError(
        "OpenAI API key was not found. Set OPENAI_API_KEY or add it to secrets.toml."
    )


def create_client(
    api_key: str | None = None,
    secrets_path: str | os.PathLike[str] = "secrets.toml",
) -> OpenAI:
    return OpenAI(api_key=load_api_key(api_key=api_key, secrets_path=secrets_path))


def build_judge_messages(
    question: str,
    candidate_answer: str,
    reference_answer: str | None = None,
) -> list[dict[str, str]]:
    reference_text = reference_answer if reference_answer else "참고 답변 없음"

    user_prompt = f"""
[평가 기준]
{JUDGE_RUBRIC}

[질문]
{question}

[참고 답변]
{reference_text}

[후보 답변]
{candidate_answer}
""".strip()

    return [
        {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def _safe_json_loads(text: str) -> dict[str, Any]:
    text = text.strip()

    if text.startswith("```"):
        lines = text.splitlines()
        lines = [line for line in lines if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()

    return json.loads(text)


def judge_answer(
    client: OpenAI,
    question: str,
    candidate_answer: str,
    reference_answer: str | None = None,
    model: str = DEFAULT_JUDGE_MODEL,
    max_retries: int = 3,
    retry_delay: float = 2.0,
) -> dict[str, Any]:
    messages = build_judge_messages(
        question=question,
        candidate_answer=candidate_answer,
        reference_answer=reference_answer,
    )

    last_error: Exception | None = None

    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or "{}"
            payload = _safe_json_loads(content)
            return normalize_judge_result(payload)
        except Exception as exc:
            last_error = exc
            if attempt < max_retries - 1:
                time.sleep(retry_delay)

    raise RuntimeError(f"Judge evaluation failed after retries: {last_error}")


def normalize_judge_result(payload: dict[str, Any]) -> dict[str, Any]:
    score_keys = [
        "instruction_following",
        "workout_quality",
        "safety",
        "style_consistency",
        "reference_alignment",
        "overall_score",
    ]

    normalized: dict[str, Any] = {}
    for key in score_keys:
        value = payload.get(key, 0)
        try:
            value = int(value)
        except (TypeError, ValueError):
            value = 0
        normalized[key] = max(0, min(5, value))

    strengths = payload.get("strengths") or []
    weaknesses = payload.get("weaknesses") or []

    if not isinstance(strengths, list):
        strengths = [str(strengths)]
    if not isinstance(weaknesses, list):
        weaknesses = [str(weaknesses)]

    normalized["strengths"] = [str(item).strip() for item in strengths if str(item).strip()]
    normalized["weaknesses"] = [
        str(item).strip() for item in weaknesses if str(item).strip()
    ]
    normalized["judge_comment"] = str(payload.get("judge_comment", "")).strip()

    rubric_scores = [
        normalized["instruction_following"],
        normalized["workout_quality"],
        normalized["safety"],
        normalized["style_consistency"],
        normalized["reference_alignment"],
    ]
    normalized["rubric_total_25"] = sum(rubric_scores)
    normalized["rubric_avg_5"] = round(sum(rubric_scores) / len(rubric_scores), 2)

    return normalized


def judge_records(
    client: OpenAI,
    records: list[dict[str, Any]],
    question_key: str,
    answer_key: str,
    reference_key: str | None = None,
    model: str = DEFAULT_JUDGE_MODEL,
    sleep_between_calls: float = 0.0,
) -> list[dict[str, Any]]:
    judged_rows: list[dict[str, Any]] = []

    for idx, row in enumerate(records):
        question = str(row.get(question_key, "")).strip()
        candidate_answer = str(row.get(answer_key, "")).strip()
        reference_answer = None
        if reference_key:
            reference_answer = str(row.get(reference_key, "")).strip()

        result = judge_answer(
            client=client,
            question=question,
            candidate_answer=candidate_answer,
            reference_answer=reference_answer,
            model=model,
        )

        judged_row = dict(row)
        judged_row["judge_index"] = idx
        judged_row.update(result)
        judged_rows.append(judged_row)

        if sleep_between_calls > 0:
            time.sleep(sleep_between_calls)

    return judged_rows


def summarize_judge_scores(records: list[dict[str, Any]]) -> dict[str, float]:
    if not records:
        return {}

    keys = [
        "instruction_following",
        "workout_quality",
        "safety",
        "style_consistency",
        "reference_alignment",
        "overall_score",
        "rubric_total_25",
        "rubric_avg_5",
    ]

    summary: dict[str, float] = {}
    for key in keys:
        values = [float(row[key]) for row in records if key in row]
        if values:
            summary[key] = round(sum(values) / len(values), 3)

    return summary
