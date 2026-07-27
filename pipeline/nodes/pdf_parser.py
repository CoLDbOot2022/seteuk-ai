"""
pdf_parser.py - b.pdf 전용 PDF 텍스트 추출 + 섹션 분리 노드 (OCR 제외)
"""
import re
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
def get_clean_reading_activities(pdf_path: str) -> str:
    """b.pdf 전용: 독서활동상황 표를 구조적으로 추출하여 학년|과목|내용 문자열로 반환합니다."""
    clean_lines = []
    current_grade = "1"
    last_subject = "공통"
    
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables():
                if not t: continue
                # 헤더가 첫 번째 또는 두 번째 행에 있을 수 있음
                is_reading_table = False
                start_row = 0
                for i, row in enumerate(t[:2]):
                    row_str = str(row).replace(" ", "")
                    if "독서활동상황" in row_str or "과목또는영역" in row_str:
                        is_reading_table = True
                        start_row = i + 1
                        break
                        
                if is_reading_table:
                    for row in t[start_row:]:
                        if not row or len(row) < 3: continue
                        
                        grade = row[0]
                        if grade and str(grade).strip().isdigit():
                            current_grade = str(grade).strip()
                            
                        subject = str(row[1]).replace("\n", "").strip() if row[1] else ""
                        if subject and subject != "None":
                            last_subject = subject
                            
                        content = str(row[2]).replace("\n", "").strip()
                        if content and content != "None":
                            # 학기 정보 추출 (예: "(1학기) 책이름" -> 학기: 1, 내용: 책이름)
                            # 학기 정보가 없으면 이전 학기 상속하지 않고 일단 그대로 둠 (파서에서 처리)
                            clean_lines.append(f"{current_grade} | {last_subject} | {content}")
                            
    return "\n".join(clean_lines)

def get_clean_awards(pdf_path: str) -> str:
    """b.pdf 전용: 수상경력 표를 구조적으로 추출하여 수상명|등급|날짜 문자열로 반환합니다."""
    clean_lines = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables():
                if not t: continue
                # 수상경력 표 확인
                if len(t[0]) >= 3 and "수상명" in str(t[0]):
                    for row in t[1:]:
                        if not row or len(row) < 3: continue
                        name = str(row[0]).replace("\n", "").strip() if row[0] else ""
                        rank = str(row[1]).replace("\n", "").strip() if row[1] else ""
                        date = str(row[2]).replace("\n", "").strip() if row[2] else ""
                        
                        if name and name != "None":
                            clean_lines.append(f"{name} | {rank} | {date}")
    return "\n".join(clean_lines)

def get_clean_volunteer(pdf_path: str) -> str:
    """b.pdf 전용: 봉사활동 표를 구조적으로 추출하여 학년|날짜|장소|내용|시간 문자열로 반환합니다."""
    clean_lines = []
    current_grade = "1"
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables():
                if not t: continue
                if "봉사활동실적" in str(t[0]).replace(" ", "") or "봉사활동" in str(t[0]).replace(" ", ""):
                    for row in t[1:]:
                        if len(row) >= 5 and "일자 또는 기간" not in str(row[1]):
                            grade = str(row[0]).strip() if row[0] else ""
                            if grade and grade.isdigit():
                                current_grade = grade
                            
                            date = str(row[1]).replace("\n", "").strip() if row[1] else ""
                            place = str(row[2]).replace("\n", "").strip() if row[2] else ""
                            content = str(row[3]).replace("\n", "").strip() if row[3] else ""
                            hours = str(row[4]).replace("\n", "").strip() if row[4] else ""
                            
                            if date and content and content != "None":
                                clean_lines.append(f"{current_grade} | {date} | {place} | {content} | {hours}")
    return "\n".join(clean_lines)

def parse_pdf(state: PipelineState) -> dict:
    """PDF에서 전체 텍스트 추출 (OCR 제거) + 섹션 분리."""
    input_path = state["input_path"]
    errors = list(state.get("errors", []))

    try:
        text_parts = []
        with pdfplumber.open(input_path) as pdf:
            total_pages = len(pdf.pages)
            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(f"[PAGE {i + 1}]\n{page_text}")

        raw_text = "\n\n".join(text_parts)

        if not raw_text.strip():
            errors.append("PDF에서 텍스트를 추출하지 못했습니다. (b.pdf 전용이므로 OCR 작동 안함)")
            return {"raw_text": "", "sections": {}, "errors": errors}

        sections = extract_sections(raw_text)
        
        # 독서활동상황은 표가 깨지므로, 표 구조로 추출한 텍스트로 덮어씌웁니다.
        clean_reading = get_clean_reading_activities(input_path)
        if clean_reading:
            sections["reading_activities"] = clean_reading

        # 수상경력도 표가 깨지므로 덮어씌웁니다.
        clean_awards = get_clean_awards(input_path)
        if clean_awards:
            sections["awards"] = clean_awards
            
        # 봉사활동실적도 표로 뽑습니다.
        clean_volunteer = get_clean_volunteer(input_path)
        if clean_volunteer:
            sections["volunteer_records"] = clean_volunteer

        print(f"[parse_pdf] {total_pages}페이지, {len(raw_text)}자 추출 (b.pdf 전용) | 섹션: {list(sections.keys())}")
        return {"raw_text": raw_text, "sections": sections, "errors": errors}

    except FileNotFoundError:
        errors.append(f"파일을 찾을 수 없습니다: {input_path}")
        return {"raw_text": "", "sections": {}, "errors": errors}
    except Exception as e:
        errors.append(f"PDF 파싱 오류: {str(e)}")
        return {"raw_text": "", "sections": {}, "errors": errors}
