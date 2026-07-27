"""
synthesize.py
모든 추출 데이터를 종합하여 Executive Summary와 Career Fit Analysis를 생성하는 노드
"""
import json
from langchain_deepseek import ChatDeepSeek
from langchain_core.messages import SystemMessage, HumanMessage
from pipeline.state import PipelineState

SYSTEM_PROMPT = """당신은 한국 고등학교 학교생활기록부 데이터를 분석하여 학생의 종합 프로필을 작성하는 전문가입니다.
추출된 데이터를 바탕으로 학생의 특성을 객관적으로 분석하세요.

규칙:
1. 제공된 데이터에 근거한 내용만 작성하세요.
2. 반드시 유효한 JSON만 반환하세요. 코드 블록(```json)을 사용하지 마세요.
3. 개인정보(이름, 주민번호, 주소 등)는 절대 포함하지 마세요.
4. 모든 텍스트는 한국어로 작성하세요.
"""

SYNTHESIS_PROMPT = """아래에 학생의 생기부에서 추출된 데이터가 있습니다.
이를 종합하여 Executive Summary와 Career Fit Analysis를 생성하고 JSON으로 반환하세요.

## 추출된 데이터 요약

- 보유 기술: {skills}
- 수행 프로젝트: {projects}
- 관심 키워드: {interests}
- 진로 희망: {career_aspirations}
- 수상 경력: {awards}
- 소프트 스킬: {soft_skills}

## 반환 형식

{{
  "executive_summary": "학생의 핵심 특성을 3~5문장으로 요약한 내용. 기술적 역량, 학습 태도, 성장 가능성을 포함.",
  "career_fit": {{
    "recommended_majors": ["컴퓨터공학", "소프트웨어학"],
    "recommended_jobs": ["소프트웨어 엔지니어", "데이터 분석가"],
    "rationale": "추천 근거를 2~3문장으로 설명"
  }}
}}
"""


def synthesize(state: PipelineState) -> dict:
    """추출된 데이터를 종합하여 Executive Summary와 Career Fit을 생성합니다."""
    errors = list(state.get("errors", []))

    # 핵심 데이터 요약 (프롬프트 길이 조절)
    skills_summary = json.dumps(state.get("skills_tools", [])[:5], ensure_ascii=False)
    projects_summary = json.dumps(state.get("projects", [])[:5], ensure_ascii=False)
    interests_summary = json.dumps(state.get("interests_keywords", [])[:10], ensure_ascii=False)
    career_summary = json.dumps(state.get("career_aspirations", []), ensure_ascii=False)
    awards_summary = json.dumps(state.get("awards", [])[:5], ensure_ascii=False)
    soft_skills_summary = json.dumps(state.get("soft_skills", [])[:8], ensure_ascii=False)

    try:
        model = ChatDeepSeek(model="deepseek-chat", temperature=0.3)
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=SYNTHESIS_PROMPT.format(
                skills=skills_summary,
                projects=projects_summary,
                interests=interests_summary,
                career_aspirations=career_summary,
                awards=awards_summary,
                soft_skills=soft_skills_summary
            ))
        ]
        response = model.invoke(messages)
        data = json.loads(response.content)
        print("[synthesize] 완료")
        return {
            "executive_summary": data.get("executive_summary", ""),
            "career_fit": data.get("career_fit", {}),
            "errors": errors
        }
    except json.JSONDecodeError as e:
        errors.append(f"synthesize JSON 파싱 오류: {e}")
        return {"executive_summary": "", "career_fit": {}, "errors": errors}
    except Exception as e:
        errors.append(f"synthesize 오류: {e}")
        return {"executive_summary": "", "career_fit": {}, "errors": errors}
