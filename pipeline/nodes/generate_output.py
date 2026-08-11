import os
from pipeline.state import PipelineState
import json

def generate_output(state: PipelineState) -> dict:
    """모든 추출 데이터를 마크다운 파일로 포매팅하여 저장합니다."""
    output_path = state.get("output_path", "output/result.md")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    lines = [
        "# 학생부 종합 분석 결과 (AI)",
        "",
    ]
    
    def add_section(title, data):
        lines.append(f"## {title}")
        if data:
            if isinstance(data, list) and isinstance(data[0], dict):
                lines.append("```json")
                lines.append(json.dumps(data, ensure_ascii=False, indent=2))
                lines.append("```")
            else:
                lines.append("```json")
                lines.append(json.dumps(data, ensure_ascii=False, indent=2))
                lines.append("```")
        else:
            lines.append("데이터 없음")
        lines.append("")

    # 모든 비정형 활동 데이터 통합 및 정렬 (타임라인)
    all_activities = []
    all_activities.extend(state.get("subject_remarks", []))
    all_activities.extend(state.get("creative_activities", []))
    all_activities.extend(state.get("behavioral_summary", []))
    
    # grade, semester 순으로 정렬 (없으면 기본값 처리)
    all_activities.sort(key=lambda x: (x.get("grade", 1) or 1, x.get("semester", 0) or 0))

    add_section("1. 정형 데이터 (출결, 독서, 학업성취, 수상, 봉사)", {
        "attendance": state.get("attendance", []),
        "academic_performance": state.get("academic_performance", []),
        "reading_activities": state.get("reading_activities", []),
        "awards": state.get("awards", []),
        "volunteer_records": state.get("volunteer_records", [])
    })
    add_section("2. 통합 활동 타임라인 (LLM)", all_activities)
    
    # 시간 로그 추가
    lines.append("## ⏱️ Execution Time Logs")
    lines.append("```text")
    for log in state.get("time_logs", []):
        lines.append(log)
    lines.append("```")
    lines.append("")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
        
    # JSON 파일로도 통합 저장
    json_output_path = os.path.splitext(output_path)[0] + ".json"
    final_data = {
        "attendance": state.get("attendance", []),
        "academic_performance": state.get("academic_performance", []),
        "reading_activities": state.get("reading_activities", []),
        "awards": state.get("awards", []),
        "volunteer_records": state.get("volunteer_records", []),
        "activities": all_activities,
        "time_logs": state.get("time_logs", [])
    }
    with open(json_output_path, "w", encoding="utf-8") as f:
        json.dump(final_data, f, ensure_ascii=False, indent=2)
        
    print(f"[generate_output] 저장 완료: {output_path}, {json_output_path}")
    return {}

def generate_unsupported(state: PipelineState) -> dict:
    output_path = state.get("output_path", "output/result.md")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("# Not Supported File\n\n이 파일은 생기부 파일이 아닙니다.\n")
    # JSON 파일도 생성 (API에서 존재 여부로 완료 판단하므로 필수)
    json_output_path = os.path.splitext(output_path)[0] + ".json"
    with open(json_output_path, "w", encoding="utf-8") as f:
        json.dump({"error": "지원하지 않는 문서 형식입니다.", "doc_type": state.get("doc_type", "기타")}, f, ensure_ascii=False, indent=2)
    print(f"[generate_unsupported] 저장 완료: {output_path}")
    return {}
