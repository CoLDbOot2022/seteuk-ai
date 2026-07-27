"""
LangGraph State 및 Pydantic 데이터 모델 정의
"""
from __future__ import annotations
from typing_extensions import TypedDict


class PipelineState(TypedDict):
    # 입력/출력 경로
    input_path: str
    output_path: str

    # 문서 분류 결과
    doc_type: str           # "생기부" | "수행평가보고서" | "활동자료" | "기타"

    # 파싱된 원문 텍스트
    raw_text: str

    # 사전 분리된 섹션 텍스트 (각 노드는 해당 섹션만 사용)
    sections: dict          # {section_key: section_text}

    # ── 표준 구조 데이터 (Rule-based) ──────────────────────────────    # [2] 규칙 기반 파싱 완료된 데이터 (LLM 미사용)
    academic_history: list[dict]
    attendance: list[dict]
    awards: list[dict]
    certifications: list[dict]
    career_aspirations: list[dict]
    volunteer_records: list[dict]
    reading_activities: list[dict]
    academic_performance: list[dict]

    # [3] 정규식으로 잘게 분할된 비정형 텍스트 블록 (LLM 입력용)
    creative_activity_blocks: list[str]  # e.g., ["1학년 자율활동: ...", ...]
    subject_remark_blocks: list[str]     # e.g., ["1학년 수학: ...", ...]
    behavioral_blocks: list[str]         # e.g., ["1학년 행특: ...", ...]

    # [4] LLM 분석 결과 (각 블록별 결과를 종합)
    subject_remarks: list[dict]
    creative_activities: list[dict]
    behavioral_summary: list[dict]
    
    # 종합 분석 성격의 데이터
    skills_tools: list[dict]
    projects: list[dict]
    roles_contributions: list[dict]
    soft_skills: list[dict]
    interests_keywords: list[dict]
    ideation_insights: list[dict]

    # 실행 및 디버깅
    time_logs: list[str]
    errors: list[str]
