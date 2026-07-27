import json
import pprint
from pipeline.nodes.pdf_parser import parse_pdf
from pipeline.nodes.classify_document import classify_document
from pipeline.nodes.extract_rule_based import extract_rule_based

def main():
    state = {
        "input_path": "input_files/b.pdf",
        "output_path": "output/test_rule_based_b.md",
        "time_logs": []
    }
    
    print("1. Parsing PDF...")
    state.update(parse_pdf(state))
    
    print("2. Classifying Document...")
    state.update(classify_document(state))
    
    print("3. Running Rule-Based Extraction...")
    extracted_state = extract_rule_based(state)
    
    print("\n=== Rule-Based Extraction Results ===")
    
    # JSON 파일로 전체 Rule-based 결과 저장
    output_json_path = "output/rule_based_test_b.json"
    rule_based_data = {
        "awards": extracted_state.get("awards", []),
        "attendance": extracted_state.get("attendance", []),
        "academic_performance": extracted_state.get("academic_performance", []),
        "reading_activities": extracted_state.get("reading_activities", [])
    }
    
    import os
    os.makedirs("output", exist_ok=True)
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(rule_based_data, f, ensure_ascii=False, indent=4)
        
    print(f"\n✅ All rule-based data saved to: {output_json_path}")
    print("\n[Summary of extracted items]")
    print(f"- Awards: {len(rule_based_data['awards'])}")
    print(f"- Attendance: {len(rule_based_data['attendance'])}")
    print(f"- Academic Performance: {len(rule_based_data['academic_performance'])}")
    print(f"- Reading Activities: {len(rule_based_data['reading_activities'])}")

if __name__ == "__main__":
    main()
