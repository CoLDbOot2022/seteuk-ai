"""
pdf_parser.py - b.pdf 전용 PDF 텍스트 추출 + 섹션 분리 노드 (PyMuPDF + single-pass 최적화)
"""
import re
import fitz  # PyMuPDF
import pdfplumber
from pipeline.state import PipelineState

# b.pdf의 정확한 번호 기반 섹션 헤더
SECTION_MARKERS = [
    (r"1\.\s*인\s*적\s*사\s*항", "personal_info"),
    (r"2\.\s*학\s*적\s*사\s*항", "academic_history"),
    (r"3\.\s*출\s*결\s*상\s*황", "attendance"),
    (r"4\.\s*수\s*상\s*경\s*력", "awards"),
    (r"5\.\s*자격증 및 인증 취득상황", "certifications"),
    (r"6\.\s*진로희망사항", "career_aspirations"),
    (r"7\.\s*창의적 체험활동상황", "creative_activities"),
    (r"8\.\s*교\s*과\s*학\s*습\s*발\s*달\s*상\s*황", "academic_performance"),
    (r"9\.\s*독서활동상황", "reading_activities"),
    (r"10\.\s*행동특성 및 종합의견", "behavioral_summary"),
]

def extract_sections(raw_text: str) -> dict:
    """b.pdf 전용: 원문 텍스트를 섹션별로 분리합니다."""
    positions = []
    for pattern, key in SECTION_MARKERS:
        match = re.search(pattern, raw_text)
        if match:
            positions.append((match.start(), match.group(), key))

    positions.sort(key=lambda x: x[0])

    sections = {}
    for i, (start_idx, marker, key) in enumerate(positions):
        end_idx = positions[i + 1][0] if i + 1 < len(positions) else len(raw_text)
        section_text = raw_text[start_idx:end_idx].strip()
        sections[key] = section_text

    return sections

def extract_tables_single_pass(pdf_path: str) -> tuple[str, str, str]:
    """PDF를 단 1번만 열어 독서활동, 수상경력, 봉사활동 표를 한 번에 구조화 추출합니다."""
    clean_reading = []
    clean_awards = []
    clean_volunteer = []
    
    current_reading_grade = "1"
    last_reading_subject = "공통"
    current_vol_grade = "1"
    
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            if not tables:
                continue
            for t in tables:
                if not t:
                    continue
                row0_str = str(t[0]).replace(" ", "")
                
                # 1. 독서활동상황 표 처리
                is_reading = False
                start_row = 0
                for i, row in enumerate(t[:2]):
                    r_str = str(row).replace(" ", "")
                    if "독서활동상황" in r_str or "과목또는영역" in r_str:
                        is_reading = True
                        start_row = i + 1
                        break
                if is_reading:
                    for row in t[start_row:]:
                        if not row or len(row) < 3:
                            continue
                        grade = row[0]
                        if grade and str(grade).strip().isdigit():
                            current_reading_grade = str(grade).strip()
                        subject = str(row[1]).replace("\n", "").strip() if row[1] else ""
                        if subject and subject != "None":
                            last_reading_subject = subject
                        content = str(row[2]).replace("\n", "").strip()
                        if content and content != "None":
                            clean_reading.append(f"{current_reading_grade} | {last_reading_subject} | {content}")
                            
                # 2. 수상경력 표 처리
                if len(t[0]) >= 3 and "수상명" in str(t[0]):
                    for row in t[1:]:
                        if not row or len(row) < 3:
                            continue
                        name = str(row[0]).replace("\n", "").strip() if row[0] else ""
                        rank = str(row[1]).replace("\n", "").strip() if row[1] else ""
                        date = str(row[2]).replace("\n", "").strip() if row[2] else ""
                        if name and name != "None":
                            clean_awards.append(f"{name} | {rank} | {date}")
                            
                # 3. 봉사활동실적 표 처리
                if "봉사활동실적" in row0_str or "봉사활동" in row0_str:
                    for row in t[1:]:
                        if len(row) >= 5 and "일자 또는 기간" not in str(row[1]):
                            grade = str(row[0]).strip() if row[0] else ""
                            if grade and grade.isdigit():
                                current_vol_grade = grade
                            date = str(row[1]).replace("\n", "").strip() if row[1] else ""
                            place = str(row[2]).replace("\n", "").strip() if row[2] else ""
                            content = str(row[3]).replace("\n", "").strip() if row[3] else ""
                            hours = str(row[4]).replace("\n", "").strip() if row[4] else ""
                            if date and content and content != "None":
                                clean_volunteer.append(f"{current_vol_grade} | {date} | {place} | {content} | {hours}")

    return "\n".join(clean_reading), "\n".join(clean_awards), "\n".join(clean_volunteer)

def parse_pdf(state: PipelineState) -> dict:
    """PyMuPDF(fitz)로 0.05초 만에 원문 추출 + single-pass 표 추출 + 섹션 분리."""
    input_path = state["input_path"]
    errors = list(state.get("errors", []))

    try:
        # PyMuPDF (fitz) 초고속 원문 추출
        doc = fitz.open(input_path)
        total_pages = len(doc)
        text_parts = [f"[PAGE {i + 1}]\n{page.get_text()}" for i, page in enumerate(doc)]
        doc.close()
        
        raw_text = "\n\n".join(text_parts)

        if not raw_text.strip():
            errors.append("PDF에서 텍스트를 추출하지 못했습니다.")
            return {"raw_text": "", "sections": {}, "errors": errors}

        sections = extract_sections(raw_text)
        
        # 표 추출 (single-pass 최적화)
        clean_reading, clean_awards, clean_volunteer = extract_tables_single_pass(input_path)
        if clean_reading:
            sections["reading_activities"] = clean_reading
        if clean_awards:
            sections["awards"] = clean_awards
        if clean_volunteer:
            sections["volunteer_records"] = clean_volunteer

        print(f"[parse_pdf] {total_pages}페이지, {len(raw_text)}자 추출 (PyMuPDF + single-pass 최적화) | 섹션: {list(sections.keys())}")
        return {"raw_text": raw_text, "sections": sections, "errors": errors}

    except FileNotFoundError:
        errors.append(f"파일을 찾을 수 없습니다: {input_path}")
        return {"raw_text": "", "sections": {}, "errors": errors}
    except Exception as e:
        errors.append(f"PDF 파싱 오류: {str(e)}")
        return {"raw_text": "", "sections": {}, "errors": errors}
