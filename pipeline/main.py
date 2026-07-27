"""
main.py - 생기부 PDF 추출 파이프라인 CLI 엔트리포인트
사용법: python -m pipeline.main --input input_files/a.pdf
"""
import argparse
import sys
import os
from pathlib import Path
from dotenv import load_dotenv

# .env 로드
load_dotenv()

# DEEPSEEK_API_KEY 검증
if not os.environ.get("DEEPSEEK_API_KEY"):
    print("[오류] DEEPSEEK_API_KEY가 설정되어 있지 않습니다.")
    print("프로젝트 루트의 '.env' 파일에 DEEPSEEK_API_KEY=<your_key> 를 추가하세요.")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="생기부 PDF에서 구조화 데이터를 추출하여 Markdown 파일로 저장합니다."
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="입력 생기부 PDF 경로 (예: input_files/a.pdf)"
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="output",
        help="출력 디렉토리 경로 (기본값: output)"
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"[오류] 입력 파일을 찾을 수 없습니다: {input_path}")
        sys.exit(1)
    if input_path.suffix.lower() != ".pdf":
        print(f"[오류] PDF 파일만 지원합니다: {input_path}")
        sys.exit(1)

    output_path = Path(args.output_dir) / (input_path.stem + ".md")

    print(f"\n{'='*50}")
    print(f"  생기부 데이터 추출 파이프라인")
    print(f"{'='*50}")
    print(f"  입력: {input_path}")
    print(f"  출력: {output_path}")
    print(f"{'='*50}\n")

    # 그래프 빌드 및 실행
    from pipeline.graph import build_graph
    graph = build_graph()

    initial_state = {
        "input_path":         str(input_path),
        "output_path":        str(output_path),
        "doc_type":           "",
        "raw_text":           "",
        "sections":           {},
        "academic_history":   [],
        "attendance":         [],
        "awards":             [],
        "certifications":     [],
        "career_aspirations": [],
        "creative_activities": [],
        "volunteer_records":  [],
        "academic_performance": [],
        "subject_remarks":    [],
        "reading_activities": [],
        "behavioral_summary": [],
        "skills_tools":       [],
        "projects":           [],
        "roles_contributions": [],
        "soft_skills":        [],
        "interests_keywords": [],
        "ideation_insights":  [],
        "errors":             [],
    }

    result = graph.invoke(initial_state)

    print(f"\n{'='*50}")
    if result.get("errors"):
        print("  ⚠️  처리 중 발생한 오류:")
        for err in result["errors"]:
            print(f"     - {err}")

    print(f"\n  ✅ 완료! 결과가 저장되었습니다:")
    print(f"     {output_path.resolve()}")
    print(f"{'='*50}\n")


if __name__ == "__main__":
    main()
