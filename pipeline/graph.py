"""
graph.py - ingestData 파이프라인 그래프 정의

흐름:
  START
    → parse_pdf
    → classify_document
    → [조건 분기]
        생기부  → route_to_extraction (passthrough)
                  → [병렬] extract_academic
        생기부  → extract_rule_based
                  → extract_with_llm
                  → generate_output → END
        그 외   → generate_unsupported → END
"""
from langgraph.graph import StateGraph, START, END
from pipeline.state import PipelineState
from pipeline.nodes.pdf_parser import parse_pdf
from pipeline.nodes.classify_document import classify_document
from pipeline.nodes.extract_rule_based import extract_rule_based
from pipeline.nodes.extract_with_llm import extract_with_llm
from pipeline.nodes.generate_output import generate_output, generate_unsupported


def _route_by_doc_type(state: PipelineState) -> str:
    """문서 유형에 따라 라우팅 경로를 반환합니다."""
    return "extraction" if state.get("doc_type") == "생기부" else "unsupported"


def _passthrough(state: PipelineState) -> dict:
    """병렬 추출 노드로의 fan-out을 위한 passthrough 노드."""
    return {}


def build_graph():
    """ingestData 파이프라인 그래프를 빌드하고 컴파일합니다."""
    builder = StateGraph(PipelineState)

    # ── 노드 등록 ──────────────────────────────────────────────
    builder.add_node("parse_pdf",            parse_pdf)
    builder.add_node("classify_document",    classify_document)
    builder.add_node("route_to_extraction",  _passthrough)
    builder.add_node("extract_rule_based",   extract_rule_based)
    builder.add_node("extract_with_llm",     extract_with_llm)
    builder.add_node("generate_output",      generate_output)
    builder.add_node("generate_unsupported", generate_unsupported)

    # ── 엣지 정의 ──────────────────────────────────────────────

    # 1단계: 파싱 → 분류
    builder.add_edge(START, "parse_pdf")
    builder.add_edge("parse_pdf", "classify_document")

    # 2단계: 문서 유형 조건 분기
    builder.add_conditional_edges(
        "classify_document",
        _route_by_doc_type,
        {
            "extraction": "extract_rule_based",
            "unsupported": "generate_unsupported",
        }
    )

    # 3단계: 파이프라인 흐름
    builder.add_edge("extract_rule_based", "extract_with_llm")
    builder.add_edge("extract_with_llm", "generate_output")

    # 4단계: 종료
    builder.add_edge("generate_output",      END)
    builder.add_edge("generate_unsupported", END)

    # 컴파일 및 그래프 이름 지정
    graph = builder.compile()
    graph.name = "ingestData"
    return graph
