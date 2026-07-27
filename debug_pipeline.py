"""
debug_pipeline.py - 파이프라인 디버깅 도구
그래프 시각화(PNG) 생성 및 각 노드의 입출력/소요시간 기록
"""
import os
import time
import json
from pathlib import Path
from dotenv import load_dotenv
from pipeline.graph import build_graph

load_dotenv()

def main():
    input_pdf = "input_files/a.pdf"
    debug_dir = Path("debug")
    debug_dir.mkdir(exist_ok=True)
    
    print(f"[Debug] 초기화 시작: {input_pdf}")
    
    # 1. 그래프 이미지 생성
    graph = build_graph()
    try:
        png_data = graph.get_graph().draw_mermaid_png()
        png_path = debug_dir / "graph_structure.png"
        with open(png_path, "wb") as f:
            f.write(png_data)
        print(f"[Debug] 그래프 이미지 저장 완료: {png_path}")
    except Exception as e:
        print(f"[Debug] 그래프 이미지 저장 실패: {e}")

    # 2. 초기 상태 설정
    initial_state = {
        "input_path": str(input_pdf),
        "output_path": "output/debug_a.md",
        "doc_type": "",
        "raw_text": "",
        "sections": {},
        "academic_history": [],
        "attendance": [],
        "awards": [],
        "certifications": [],
        "career_aspirations": [],
        "creative_activities": [],
        "volunteer_records": [],
        "academic_performance": [],
        "subject_remarks": [],
        "reading_activities": [],
        "behavioral_summary": [],
        "skills_tools": [],
        "projects": [],
        "roles_contributions": [],
        "soft_skills": [],
        "interests_keywords": [],
        "ideation_insights": [],
        "errors": [],
    }

    # 3. 노드 실행 추적
    log_file = debug_dir / "execution_log.txt"
    json_log = debug_dir / "execution_io.json"
    
    execution_data = []
    
    start_time = time.time()
    last_time = start_time
    
    print(f"[Debug] 파이프라인 스트림 실행 시작")
    
    with open(log_file, "w", encoding="utf-8") as f:
        f.write("=== Pipeline Execution Debug Log ===\n")
        f.write(f"Input: {input_pdf}\n\n")
        
        # stream을 통해 각 노드별 실행 완료 시점을 잡습니다.
        for event in graph.stream(initial_state):
            current_time = time.time()
            elapsed_total = current_time - start_time
            elapsed_node = current_time - last_time
            last_time = current_time
            
            for node_name, node_output in event.items():
                log_msg = f"Node [{node_name}] 완료 | 소요 시간: {elapsed_node:.2f}초 | 전체 경과: {elapsed_total:.2f}초"
                print(log_msg)
                f.write(log_msg + "\n")
                
                # I/O 기록
                # node_output은 해당 노드가 반환한 state update dict입니다.
                execution_data.append({
                    "node": node_name,
                    "elapsed_time_sec": round(elapsed_node, 2),
                    "output": node_output
                })
    
    # JSON으로 세부 I/O 기록 저장
    # 문자열화 불가능한 객체(예: datetime 등)가 있을 수 있으므로 default 지정
    with open(json_log, "w", encoding="utf-8") as f:
        json.dump(execution_data, f, ensure_ascii=False, indent=2, default=str)
        
    print(f"[Debug] 디버그 로그 저장 완료: {log_file}, {json_log}")

if __name__ == "__main__":
    main()
