import re
import pprint

text = """9. 독서활동상황
   (학기) 신문읽기의 혁명 1,2(손석춘)
   (학기) 현대 수학의 여행자(이바스 피터슨)
통합사회          (학기) 왜 세계의 절반은 굴주리는가(장지글러)
1 | 통합과학            (학기) BOYS 잘 모르는 재미있는 공학이야기(한화택)
gene           (23}7]) 그림으로 보는 시간의 역사(스티븐 호킹), 확장된 표현형(리처드 도킨스), 이기적
유전자(리처드 도킨스)
   (학기) 청소년을 위한 꿈꾸는 다락방(오정택)
ay                (23}7)) 돈으로 살 수 없는 것들(마이클 센델), 무한 공간의 왕(시오반 로버츠), 컴퓨터
°                  사고, 소프트웨어를 통한 FA] 8A (David 2. Riley), 17 천재들(이재구)
   (학기) 아름다움은 왜 진리인가(이언 스튜어트), 무한의 신비(애머 악첼)
8 | weary           (학기) 현대물리학, 시간과 우주의 비밀에 답하다(손 AS), 빛보다 느린세상-수식 없이
이해하는 상대성 이론(최강신)
                 (3학기) 뇌과학과 심리학이 알려주는 시간 AES 폴 조그비), 엔트로피(제레미 리프
°                  킨), 불량 유전자는 왜 살아남았을까(강신익), 오베라는 남자(프레드릭 배크만)
apa             (학기) 새빨간 거짓말, 통계(대럴 허프), 미적분으로 바라본 하루(오스카 페르난데스
지노              ),인공지능을 위한 이산수학(최종명)
(학기) 선생님도 모르는 과학자 이야기(사마키 다케오 외 11인), 페러데이와 멕스웰 공간
8 | 물리학1            에 펼쳐진 힙의무대(정동욱), 시간은 흐르지 않는다(카롤로 로밸리), 양자역학으로 본 우
주((사토 후미타카)
뼈                (1학기) 양자 컴퓨터 프로그래밍(블라디미르 실바), 정보 보안 개론(양대일), 0과 1의 끝
®                  없는 전쟁(손영동)"""

def parse_reading(section_text: str) -> list[dict]:
    results = []
    
    section_text = re.sub(r"\(23\}7\]\)", "(2학기)", section_text)
    section_text = re.sub(r"\(23\}7\)\)", "(2학기)", section_text)
    
    lines = [ln.strip() for ln in section_text.splitlines() if ln.strip()]
    
    merged = []
    for line in lines:
        if "독서활동상황" in line:
            continue
        if re.search(r"\([1-3]?학기\)", line):
            merged.append(line)
        else:
            if merged:
                merged[-1] += " " + line
            else:
                merged.append(line)
                
    current_grade = 1
    current_subject = "공통"
    
    for line in merged:
        # 1. 학년 찾기
        grade_m = re.match(r"^(\d)\s*\|", line)
        if grade_m:
            num = int(grade_m.group(1))
            if num in (1, 2, 3): current_grade = num
            elif num == 8: current_grade = min(current_grade + 1, 3)
                
        # 2. 과목 찾기
        subj_m = re.match(r"^(?:.*?\|\s*)?([가-힣a-zA-Z0-9]+(?:\s+[가-힣a-zA-Z0-9]+)*)\s*\([1-3]?학기\)", line)
        if subj_m:
            subj = subj_m.group(1).strip()
            if subj and not subj.isdigit() and len(subj) > 1:
                current_subject = subj
        elif line.startswith("("):
            current_subject = "공통"
            
        # 3. 앞부분(과목 및 학기) 제거
        line_clean = re.sub(r"^(?:.*?\|\s*)?[가-힣a-zA-Z0-9\s]*\([1-3]?학기\)", "", line)
        
        # 4. OCR 찌꺼기 제거 (중간에 낀 8 | 물리학1 같은 것)
        line_clean = re.sub(r"\d\s*\|\s*[가-힣a-zA-Z0-9]+\s*", "", line_clean)
        # 5. 과도한 띄어쓰기 및 노이즈 제거
        line_clean = re.sub(r"\s*°\s*", "", line_clean)
        line_clean = re.sub(r"\s*®\s*", "", line_clean)
        line_clean = re.sub(r"\s{2,}", " ", line_clean)
        
        books = re.findall(r"([가-힣A-Za-z0-9][^\(]*?)\s*\((.*?)\)", line_clean)
        
        for book_title, author in books:
            book_title = book_title.strip()
            author = author.strip()
            # 괄호 찌꺼기 (사토 후미타카 제거
            author = author.replace("(", "")
            
            if len(book_title) >= 1 and len(author) >= 1:
                results.append({
                    "grade": current_grade,
                    "subject": current_subject,
                    "title": book_title,
                    "author": author
                })
                
    return results

pprint.pprint(parse_reading(text))
