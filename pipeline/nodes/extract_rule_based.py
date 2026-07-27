"""
extract_rule_based.py
정형 데이터(학적, 출결, 교과성적 등)를 규칙 기반으로 추출하고,
비정형 데이터(세특, 창체, 행특)를 정규식으로 잘게 쪼개는 네비게이션 역할을 합니다.
"""
import re
import time
from pipeline.state import PipelineState

def _clean_lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]

def _safe_int(value: str, pattern: str = r"\d+") -> int:
    m = re.search(pattern, str(value))
    return int(m.group()) if m else 0

def _split_whitespace(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"\s{2,}|\t", line) if c.strip()]

def parse_attendance(section_text: str) -> list[dict]:
    results = []
    # OCR 노이즈가 많으므로 "1", "2", "3" 학년 패턴과 결석/지각 숫자를 대략적으로 추출
    for line in _clean_lines(section_text):
        if "질병" in line or "미인정" in line or "기타" in line or "출결" in line:
            continue
        # 보통 1, 2, 3학년 숫자가 줄의 앞쪽에 있음
        m = re.search(r"^.*?([1-3])\s+(?:\[[^\]]*\])?\s*(\d+)?\s*(\d+)?\s*(\d+)?", line)
        if m:
            grade = _safe_int(m.group(1))
            if 1 <= grade <= 3:
                results.append({
                    "grade": grade,
                    "total_days": _safe_int(m.group(2) or "0"),
                    "absence": _safe_int(m.group(3) or "0"),
                    "note": line
                })
    return results

def _normalize_category(cat: str) -> str:
    if not cat: return ""
    if "사회" in cat or "역사" in cat or "도덕" in cat: return "사회(역사/도덕포함)"
    if "외국어" in cat or "한문" in cat or "기술" in cat or "가정" in cat or "교양" in cat: return "기술·가정/제2외국어/한문/교양"
    if "체육" in cat or "예술" in cat: return "체육·예술"
    if "과학" in cat: return "과학"
    if "수학" in cat: return "수학"
    if "국어" in cat: return "국어"
    if "영어" in cat: return "영어"
    return cat

def parse_academic_performance(section_text: str) -> list[dict]:
    results = []
    current_grade = 0
    last_category = ""
    
    # 단위, 원점수/평균(표준편차), 성취도(수강자수), 석차등급 매칭 패턴 (P/F 과목 지원 포함)
    block_pattern = r"(\d+)\s+(P|\d+/\d+\.\d+(?:\(\d+\.\d+\))?)\s+([A-EP](?:\(\d+\))?)(?:\s+([1-9]|·)(?!\s*(?:P|\d+/\d+\.\d+)))?"
    
    for line in _clean_lines(section_text):
        # 학년 마커 찾기 (예: [1학년], 2학년)
        grade_m = re.search(r"\[?([1-3])학년\]?", line)
        if grade_m:
            current_grade = int(grade_m.group(1))
            
        # 1. 먼저 이 줄에 성적(학기) 블록이 있는지 확인
        blocks = list(re.finditer(block_pattern, line))
        
        if blocks:
            # 첫 번째 블록 앞의 문자열을 카테고리/과목으로 파싱
            prefix = line[:blocks[0].start()].strip()
            
            parts = prefix.split()
            if len(parts) >= 2:
                # 첫 번째 단어가 전형적인 카테고리 기호나 명칭인지 확인
                first = parts[0]
                if "/" in first or "(" in first or ")" in first or first in ["국어", "수학", "영어", "과학", "사회", "체육", "예술", "기술·가정", "교양", "탐구"]:
                    category = first
                    subject = " ".join(parts[1:])
                else:
                    category = last_category
                    subject = prefix
            else:
                category = last_category
                subject = parts[0] if parts else ""
                
            if category:
                last_category = category
                
            norm_category = _normalize_category(category)
            
            # 너무 짧은 한글은 과목명이 아닐 확률이 높음
            if len(subject) >= 2 and subject not in ["등급", "성취도", "단위"]:
                for i, b in enumerate(blocks):
                    raw_rank = b.group(4)
                    results.append({
                        "grade": current_grade if current_grade > 0 else 1,
                        "semester": i + 1,
                        "category": norm_category,
                        "subject": subject,
                        "units": int(b.group(1)),
                        "achievement": b.group(3),
                        "rank": raw_rank if raw_rank and raw_rank != "·" else ""
                    })
        else:
            # 기록 줄이 아니면 카테고리 갱신용으로 쓸 수 있음 (예: "사회(역사/도덕포함)")
            words = line.split()
            if len(words) == 1 and not re.search(r"\d", words[0]):
                last_category = words[0]
                
    return results

def parse_reading(section_text: str) -> list[dict]:
    results = []
    
    # b.pdf 전용: section_text는 이미 "학년 | 과목 | 내용" 형태로 정제되어 들어옵니다.
    lines = [ln.strip() for ln in section_text.splitlines() if ln.strip()]
    
    for line in lines:
        parts = line.split(" | ")
        if len(parts) >= 3:
            grade_str = parts[0]
            subject = parts[1]
            content = " | ".join(parts[2:]) # 혹시 내용에 | 가 있을까봐
            
            grade = int(grade_str) if grade_str.isdigit() else 1
            
            # 1. 괄호 안의 학기 정보 추출 (예: "(1학기)", "(2학기)")
            semester_match = re.search(r"\(([1-2])학기\)", content)
            semester = int(semester_match.group(1)) if semester_match else 0
            
            # 2. 책(저자) 패턴 모두 추출
            # 학기 정보는 깔끔하게 지운 뒤 탐색
            content_clean = re.sub(r"\([1-3]?학기\)", "", content).strip()
            
            # 책 제목(저자) 패턴 매칭
            books = re.findall(r"([가-힣A-Za-z0-9][^\(]*?)\s*\((.*?)\)", content_clean)
            
            for book_title, author in books:
                book_title = book_title.strip()
                author = author.replace("(", "").strip()
                
                # 가끔 저자 부분에 쉼표나 불필요한 단어가 남을 수 있으므로 정리
                if book_title.endswith(","):
                    book_title = book_title[:-1].strip()
                    
                if len(book_title) >= 1 and len(author) >= 1:
                    item = {
                        "grade": grade,
                        "subject": subject,
                        "title": book_title,
                        "author": author
                    }
                    if semester > 0:
                        item["semester"] = semester
                    results.append(item)
                    
    return results

def parse_awards(section_text: str) -> list[dict]:
    results = []
    
    # b.pdf 전용: section_text는 이미 "수상명 | 등급(위) | 수상연월일" 형태로 정제되어 들어옵니다.
    lines = [ln.strip() for ln in section_text.splitlines() if ln.strip()]
    
    for line in lines:
        parts = line.split(" | ")
        if len(parts) >= 3:
            name = parts[0].strip()
            rank = parts[1].strip()
            date_str = parts[2].strip()
            
            # 헤더 행 스킵
            if "수상명" in name or "등급" in rank or "연월일" in date_str:
                continue
                
            results.append({
                "name": name,
                "rank": rank,
                "date": date_str
            })
            
    return results

def parse_volunteer(section_text: str) -> list[dict]:
    results = []
    lines = [ln.strip() for ln in section_text.splitlines() if ln.strip()]
    for line in lines:
        parts = line.split(" | ")
        if len(parts) >= 5:
            grade_str = parts[0].strip()
            date = parts[1].strip()
            place = parts[2].strip()
            content = parts[3].strip()
            hours = parts[4].strip()
            
            grade = int(grade_str) if grade_str.isdigit() else 1
            results.append({
                "grade": grade,
                "date": date,
                "place": place,
                "content": content,
                "hours": int(hours) if hours.isdigit() else hours
            })
    return results

def _clean_unstructured_block(text: str) -> str:
    lines = text.split("\n")
    clean_lines = []
    
    footer_pattern = r"가온고등학교\s+\d+년\s+\d+월\s+\d+일\s+\d+/\d+\s+반\s+\d+\s+번호\s+\d+\s+이름\s+[가-힣]+"
    page_pattern = r"\[PAGE\s+\d+\]"
    grade_row_pattern = r"(\d+)\s+(P|\d+/\d+\.\d+(?:\(\d+\.\d+\))?)\s+([A-EP](?:\(\d+\))?)(?:\s+([1-9]|·)(?!\s*(?:P|\d+/\d+\.\d+)))?"
    
    skip_keywords = [
        "발급번호",
        "학교생활기록부",
        "사본임을증명합니다",
        "고등학교장",
        "주민등록번호",
        "전화번호",
        "담당부서",
        "담당자",
        "이수단위합계",
        "원점수/과목평균",
        "성취도(수강자수)",
        "성취도(이수자수)",
        "봉사활동실적",
        "창의적체험활동상황",
        "교과학습발달상황",
        "행동특성및종합의견",
        "세부능력및특기사항",
        "인적사항",
        "학적사항",
        "출결상황",
        "수상경력",
        "자격증및인증",
        "진로희망사항"
    ]
    
    for line in lines:
        l = line.strip()
        if not l:
            continue
            
        if re.search(footer_pattern, l): continue
        if re.search(page_pattern, l): continue
        if re.match(r"^\d+년\s+\d+월\s+\d+일$", l): continue
        
        l_no_space = l.replace(" ", "")
        
        # 꼬리에 붙은 성적표(Grade Table) 쓰레기 데이터 발견 시 해당 블록의 이후 텍스트 모두 버림
        truncate_markers = ["수(표준편차)", "<체육·예술>", "이수단위합계", "과목특기사항"]
        should_truncate = False
        for tm in truncate_markers:
            if tm in l_no_space:
                should_truncate = True
                break
        if should_truncate:
            return "\n".join(clean_lines)
            
        skip = False
        for kw in skip_keywords:
            if kw in l_no_space:
                skip = True
                break
        if skip: continue
        
        if re.search(grade_row_pattern, l):
            continue
            
        # Ignore meaningless short headers
        if l_no_space in ["교과", "과목", "단위", "비고", "수", "석차", "1학기", "2학기", "1학기2학기", "[1학년]", "[2학년]", "[3학년]", "학년", "성명"]:
            continue
            
        clean_lines.append(l)
        
    return "\n".join(clean_lines)

def slice_unstructured_blocks_with_context(text: str, delimiter_pattern: str, default_grade: int = 1) -> list[dict]:
    parts = re.split(delimiter_pattern, text)
    blocks = []
    
    current_grade = default_grade
    current_semester = 0
    current_block = ""
    has_seen_delimiter = False
    
    lines = text.split("\n")
    for line in lines:
        # 1. Update grade/semester context if header line is found
        # Usually headers are like "[1학년]", "[2학년]" or just "1학기", "2학기"
        grade_m = re.search(r"^\[?([1-3])학년\]?", line.strip())
        if grade_m:
            current_grade = int(grade_m.group(1))
            
        sem_m = re.search(r"^\s*([1-2])학기", line)
        if sem_m:
            current_semester = int(sem_m.group(1))
            
        if re.match(delimiter_pattern, line):
            if current_block.strip() and has_seen_delimiter:
                cleaned = _clean_unstructured_block(current_block)
                if len(cleaned.replace(" ", "")) > 10:
                    blocks.append({"grade": current_grade, "semester": current_semester, "text": cleaned})
            has_seen_delimiter = True
            current_block = line
        else:
            current_block += "\n" + line
            
    if current_block.strip() and has_seen_delimiter:
        cleaned = _clean_unstructured_block(current_block)
        if len(cleaned.replace(" ", "")) > 10:
            blocks.append({"grade": current_grade, "semester": current_semester, "text": cleaned})
            
    return blocks

def extract_rule_based(state: PipelineState) -> dict:
    start_time = time.time()
    sections = state.get("sections", {})
    
    # 1. 정형 데이터 파싱
    attendance = parse_attendance(sections.get("attendance", ""))
    academic_perf = parse_academic_performance(sections.get("academic_performance", ""))
    reading_activities = parse_reading(sections.get("reading_activities", ""))
    awards = parse_awards(sections.get("awards", ""))
    
    # 간소화를 위해 기타 정형(봉사 등)은 빈 배열로 둡니다 (필요시 추가)
    volunteer_records = parse_volunteer(sections.get("volunteer_records", ""))
    career_aspirations = []
    
    # 2. 비정형 데이터 정규식 네비게이션 (블록 쪼개기)
    
    # 세특 (과목명: 어쩌고 형태)
    subject_text = sections.get("subject_remarks", "")
    if not subject_text:
        subject_text = sections.get("academic_performance", "")
    subject_blocks = slice_unstructured_blocks_with_context(subject_text, r"(?m)^(\s*\[?[가-힣A-Za-z0-9]+\]?\s*:\s*)")
    if len(subject_blocks) <= 1:
        # Fallback for subject_remarks
        pass # Actually we expect subject_text to be parsed well, but if not we shouldn't just crash.
        
    # 창체 (자율활동, 동아리활동, 봉사활동, 진로활동)
    creative_text = sections.get("creative_activities", "")
    match = re.search(r"봉\s*사\s*활\s*동\s*실\s*적", creative_text)
    if match:
        creative_text = creative_text[:match.start()]
    creative_blocks = slice_unstructured_blocks_with_context(creative_text, r"(?m)^\s*(\[?[1-3]학년\]?|[1-3]\s+)")
    if not creative_blocks:
        creative_blocks = [{"grade": 1, "semester": 0, "text": b} for b in [_clean_unstructured_block(creative_text)] if len(b.replace(" ", "")) > 10]
        
    # 행특 (1학년, 2학년 등 패턴)
    behavioral_text = sections.get("behavioral_summary", "")
    behavioral_blocks = slice_unstructured_blocks_with_context(behavioral_text, r"(?m)^\s*(\[?[1-3]학년\]?|[1-3]\s+)")

    elapsed = time.time() - start_time
    time_log = f"[extract_rule_based] 완료 - 소요 시간: {elapsed:.2f}초 | 쪼개진 블록 수 - 세특: {len(subject_blocks)}, 창체: {len(creative_blocks)}, 행특: {len(behavioral_blocks)}"
    
    time_logs = list(state.get("time_logs", []))
    time_logs.append(time_log)
    print(time_log)

    return {
        "attendance": attendance,
        "academic_performance": academic_perf,
        "reading_activities": reading_activities,
        "awards": awards,
        "volunteer_records": volunteer_records,
        "career_aspirations": career_aspirations,
        "subject_remark_blocks": subject_blocks,
        "creative_activity_blocks": creative_blocks,
        "behavioral_blocks": behavioral_blocks,
        "time_logs": time_logs
    }
