"""
extract_with_llm.py
정규식으로 쪼개진 단위 텍스트 블록들을 순회하며 LLM에 개별적으로 질문하여 AI 분석 결과를 취합합니다.
"""
import os
import time
import asyncio
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from pipeline.state import PipelineState

# --- LLM 프롬프트 정의 ---

# 1. 세특 (교과세부특기사항) 프롬프트
SUBJECT_PROMPT = PromptTemplate.from_template(
    """당신은 대한민국 고등학교 생활기록부(생기부) 텍스트를 분석하는 입시 전문가이자 데이터 추출 AI입니다.
주어진 텍스트는 학생의 {grade}학년 {semester}학기 '세부능력 및 특기사항(세특)' 영역의 특정 과목 블록입니다. 
당신의 목표는 주어진 비정형 텍스트를 읽고, 아래의 구조화된 JSON 배열(Array) 포맷으로 데이터를 추출하여 '활동(Activity)' 타임라인으로 구성하는 것입니다.

[추출 규칙]
1. 텍스트 내에서 '교과 역량 평가(core_competency)'와 구체적인 '탐구 활동/프로젝트/발표(research_topic)'를 각각 별개의 활동 객체로 분리하여 추출하세요.
2. 학년과 학기는 제공된 Context ({grade}학년 {semester}학기)를 기본으로 사용하되, 텍스트 내에 다른 학기 정보가 있다면 텍스트의 정보를 우선합니다.
3. 부정적인 평가나 단순한 나열식 문장은 제외하고, 학생의 특장점이 잘 드러나는 핵심 내용만 추출하세요.
4. 반드시 유효한 JSON 형식(배열)으로만 응답하세요. Markdown이나 추가적인 설명은 포함하지 마세요.

[JSON 출력 포맷]
[
  {{
    "grade": 1,
    "semester": 1,
    "activity_category": "과목세부특기사항",
    "subject": "국어", // 텍스트에서 파악한 과목명
    "activity_name": "교과 역량 평가", // 또는 탐구 주제명 (예: "주령구 확률 실험")
    "description": "국어 시간에 ~한 역량을 보임. ...", // 1-2문장 요약
    "keywords": ["핵심키워드1", "핵심키워드2"]
  }}
]

---
[Context]
- 학년: {grade}학년
- 학기: {semester}학기 (0인 경우 학기 미상)

[입력 텍스트]
{text_block}
---"""
)

# 2. 창체 (창의적체험활동상황) 프롬프트
CREATIVE_PROMPT = PromptTemplate.from_template(
    """당신은 대한민국 고등학교 생활기록부(생기부) 텍스트를 분석하는 입시 전문가이자 데이터 추출 AI입니다.
주어진 텍스트는 학생의 '창의적 체험활동상황(자율활동, 동아리활동, 봉사활동, 진로활동)' 영역 전체 텍스트입니다. 
당신의 목표는 텍스트를 분석하여 모든 구체적인 활동 내역(리더십 경험, 전공 탐구, 행사 기획 등)을 각각 독립된 Activity 객체로 분리하여 구조화된 JSON 배열(Array)로 추출하는 것입니다.

[추출 규칙]
1. 텍스트 내의 기간(날짜, 1학기/2학기 등)과 활동 내역을 바탕으로 학년/학기를 추출하세요. (불분명하면 null 또는 0)
2. 단순한 행사 참여보다는 학생이 주도적으로 기획, 리드, 탐구한 활동을 중점적으로 추출하세요. (의미 없는 단순 봉사는 제외)
3. activity_category는 "자율활동", "동아리활동", "진로활동", "봉사활동" 중 하나로 분류하세요.
4. 반드시 유효한 JSON 형식(배열)으로만 응답하세요.

[JSON 출력 포맷]
[
  {{
    "grade": 2, // 유추된 학년
    "semester": 1, // 유추된 학기 (모르면 0)
    "activity_category": "동아리활동",
    "subject": "", // 창체에서는 항상 빈 문자열
    "activity_name": "멘토-멘티 제도 기획 및 챗봇 개발",
    "description": "동아리 기장으로서 멘토-멘티 제도를 기획하고, 파이썬 기반 챗봇 프로젝트를 배포하며 뛰어난 개발 역량을 보임.",
    "keywords": ["리더십", "프로젝트 주도", "문제해결"]
  }}
]

---
[Context]
- 기본 학년: {grade}학년 (참고용, 텍스트 내용 우선)

[입력 텍스트]
{text_block}
---"""
)

# 3. 행특 (행동특성 및 종합의견) 프롬프트
BEHAVIORAL_PROMPT = PromptTemplate.from_template(
    """당신은 대한민국 고등학교 생활기록부(생기부) 텍스트를 분석하는 입시 전문가이자 데이터 추출 AI입니다.
주어진 텍스트는 {grade}학년 학생의 '행동특성 및 종합의견' 영역입니다. 담임 교사가 1년간 관찰한 종합적인 평가입니다.
당신의 목표는 이 텍스트를 분석하여 긍정적인 역량들을 각각 독립된 Activity 객체로 구조화된 JSON 배열(Array) 포맷으로 추출하는 것입니다.

[추출 규칙]
1. 인성/공동체 의식, 학업 태도, 교사 추천 총평을 각각 별개의 활동 객체로 분리하세요.
2. 학기는 보통 1년간의 종합 평가이므로 0으로 설정합니다. 학년은 제공된 Context를 사용하세요.
3. 부정적인 뉘앙스의 문장은 제외하고 긍정적 역량 위주로 정리하세요.
4. 반드시 유효한 JSON 형식(배열)으로만 응답하세요.

[JSON 출력 포맷]
[
  {{
    "grade": 1,
    "semester": 0,
    "activity_category": "행동특성및종합의견",
    "subject": "", // 항상 빈 문자열
    "activity_name": "학업 태도 및 자기주도성", // "인성 및 공동체 의식", "교사 종합 평가" 등
    "description": "진로 목표가 뚜렷하며 자기주도적 학습 능력이 뛰어남.",
    "keywords": ["성실함", "자기주도학습"]
  }}
]

---
[Context]
- 학년: {grade}학년

[입력 텍스트]
{text_block}
---"""
)

async def _process_block_async(llm, prompt, block_dict: dict, section_name: str) -> list[dict]:
    block_text = block_dict.get("text", "")
    grade = block_dict.get("grade", 1)
    semester = block_dict.get("semester", 0)
    
    if not block_text.strip():
        return []
        
    try:
        parser = JsonOutputParser()
        chain = prompt | llm | parser
        items = await chain.ainvoke({"text_block": block_text, "grade": grade, "semester": semester})
        
        if not isinstance(items, list):
            items = [items] if items else []
            
        # Post-process to ensure formatting and source block linking
        valid_items = []
        for item in items:
            if isinstance(item, dict):
                item["_source_block"] = block_text[:50] + "..."
                # Ensure fields exist
                item.setdefault("grade", grade)
                item.setdefault("semester", semester)
                valid_items.append(item)
        return valid_items
    except Exception as e:
        print(f"[LLM Error] {section_name} 블록 처리 중 오류: {e}")
        return []

# Render 무료 플랜(512MB RAM) OOM 방지를 위해 전역 동시성 제한 (최대 3개 동시 호출)
GLOBAL_SEMAPHORE = asyncio.Semaphore(3)

async def _process_all_blocks(llm, prompt, blocks: list[dict], section_name: str) -> list[dict]:
    async def _sem_task(block_dict):
        async with GLOBAL_SEMAPHORE:
            return await _process_block_async(llm, prompt, block_dict, section_name)

    tasks = [_sem_task(block) for block in blocks]
    results = await asyncio.gather(*tasks)
    
    combined = []
    for res_list in results:
        combined.extend(res_list)
    return combined


def extract_with_llm(state: PipelineState) -> dict:
    start_time = time.time()
    
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    llm = ChatOpenAI(
        model="deepseek-v4-flash", 
        api_key=api_key, 
        base_url="https://api.deepseek.com",
        temperature=0.1,
        model_kwargs={"response_format": {"type": "json_object"}}
    )
    
    subject_blocks = state.get("subject_remark_blocks", [])
    creative_blocks = state.get("creative_activity_blocks", [])
    behavioral_blocks = state.get("behavioral_blocks", [])
    
    print(f"[extract_with_llm] LLM 호출 시작 (세특: {len(subject_blocks)}블록, 창체: {len(creative_blocks)}블록, 행특: {len(behavioral_blocks)}블록)")
    
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        t0 = time.time()
        
        # 병렬로 세특, 창체, 행특 실행
        subject_task = _process_all_blocks(llm, SUBJECT_PROMPT, subject_blocks, "교과 세부능력및특기사항")
        creative_task = _process_all_blocks(llm, CREATIVE_PROMPT, creative_blocks, "창의적 체험활동상황")
        behavioral_task = _process_all_blocks(llm, BEHAVIORAL_PROMPT, behavioral_blocks, "행동특성 및 종합의견")
        
        subject_results, creative_results, behavioral_results = loop.run_until_complete(
            asyncio.gather(subject_task, creative_task, behavioral_task)
        )
        t_end = time.time()
    finally:
        loop.close()

    
    elapsed = time.time() - start_time
    
    time_logs = list(state.get("time_logs", []))
    time_log = (
        f"[extract_with_llm] 전체 완료 - 총 {elapsed:.2f}초\n"
        f"  - 세특 ({len(subject_blocks)}개), 창체 ({len(creative_blocks)}개), 행특 ({len(behavioral_blocks)}개) 동시 병렬 처리 완료"
    )
    time_logs.append(time_log)
    print(time_log)
    
    return {
        "subject_remarks": subject_results,
        "creative_activities": creative_results,
        "behavioral_summary": behavioral_results,
        "time_logs": time_logs
    }
