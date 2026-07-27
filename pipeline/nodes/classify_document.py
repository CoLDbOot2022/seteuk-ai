"""
classify_document.py - 문서 종류 분류 노드
키워드 휴리스틱으로 문서 유형 판별 (LLM 없음, 빠르고 신뢰성 높음)
지원 유형: "생기부" | "수행평가보고서" | "활동자료" | "기타"
"""
from pipeline.state import PipelineState

# 생기부 고유 섹션 헤더들 (이 중 2개 이상 존재하면 생기부로 판단)
SEGIBU_MARKERS = [
    "학교생활기록부",
    "출결상황",
    "학적사항",
    "세부능력 및 특기사항",
    "창의적 체험활동상황",
    "행동특성 및 종합의견",
    "교과학습발달상황",
]

PERFORMANCE_MARKERS = ["수행평가", "수행 평가", "평가 기준", "평가 결과"]
ACTIVITY_MARKERS    = ["활동 일지", "활동 기록", "활동 보고서"]


def classify_document(state: PipelineState) -> dict:
    """문서 앞부분 텍스트를 기반으로 문서 종류를 분류합니다."""
    raw_text = state.get("raw_text", "")
    errors   = list(state.get("errors", []))

    # 앞 4000자만 검사 (분류에 충분)
    sample = raw_text[:4000]
    sample_no_space = sample.replace(" ", "").replace("\n", "")

    segibu_score = sum(1 for m in SEGIBU_MARKERS if m.replace(" ", "") in sample_no_space)

    if segibu_score >= 2:
        doc_type = "생기부"
    elif any(m in sample for m in PERFORMANCE_MARKERS):
        doc_type = "수행평가보고서"
    elif any(m in sample for m in ACTIVITY_MARKERS):
        doc_type = "활동자료"
    else:
        doc_type = "기타"

    print(f"[classify_document] 문서 유형: {doc_type} (생기부 마커 {segibu_score}개 감지)")
    return {"doc_type": doc_type, "errors": errors}
