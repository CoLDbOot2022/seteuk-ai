import os
import shutil
import json
import uuid
import asyncio
from typing import Dict, Any
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv

# .env 로드
load_dotenv()

# DEEPSEEK_API_KEY 검증
if not os.environ.get("DEEPSEEK_API_KEY"):
    raise RuntimeError("DEEPSEEK_API_KEY가 설정되어 있지 않습니다. 프로젝트 루트의 '.env' 파일에 추가하세요.")

# FastAPI 앱 생성
app = FastAPI(
    title="Seteuk AI Backend",
    description="생기부 PDF 파일을 비동기로 분석하여 정형화된 JSON 데이터로 반환하는 API",
    version="1.1.0"
)

# 메모리 기반 상태 관리 딕셔너리
# 구조: TASKS[task_id] = {"status": "pending"|"processing"|"completed"|"failed", "result": dict, "error": str}
TASKS: Dict[str, Dict[str, Any]] = {}

# 디렉토리 설정 (절대 경로 사용 - Render 환경에서 cwd 불일치 방지)
BASE_DIR = Path(__file__).parent
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"
TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# 그래프는 첫 요청 시점에 한 번만 초기화 (메모리 절약을 위한 Lazy Loading)
_pipeline_graph = None

def get_pipeline_graph():
    global _pipeline_graph
    if _pipeline_graph is None:
        from pipeline.graph import build_graph
        _pipeline_graph = build_graph()
    return _pipeline_graph

def run_pipeline_sync(input_path: Path, output_path: Path) -> dict:
    """별도 스레드에서 실행할 동기 파이프라인 함수"""
    # asyncio.to_thread로 실행되는 스레드에는 이벤트 루프가 없으므로 직접 생성
    import asyncio
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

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

    try:
        return get_pipeline_graph().invoke(initial_state)
    finally:
        loop.close()


async def process_pdf_task(task_id: str, input_path: Path, output_path: Path):
    """백그라운드에서 실행될 작업"""
    TASKS[task_id]["status"] = "processing"
    try:
        # LangGraph 실행을 별도 스레드에서 비동기로 대기
        result_state = await asyncio.to_thread(run_pipeline_sync, input_path, output_path)
        
        # 파이프라인 내부 오류 확인
        pipeline_errors = result_state.get("errors", [])
        if pipeline_errors:
            print(f"[task {task_id}] 파이프라인 오류: {pipeline_errors}")
        
        json_output_path = output_path.with_suffix(".json")
        if not json_output_path.exists():
            raise FileNotFoundError(f"결과 JSON 파일이 생성되지 않았습니다. doc_type={result_state.get('doc_type')}, errors={pipeline_errors}")
            
        with json_output_path.open("r", encoding="utf-8") as f:
            final_data = json.load(f)
            
        final_data["errors"] = pipeline_errors
        final_data["time_logs"] = result_state.get("time_logs", [])
        
        # 상태 업데이트
        TASKS[task_id]["status"] = "completed"
        TASKS[task_id]["result"] = final_data

    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        print(f"[task {task_id}] EXCEPTION:\n{tb}")
        TASKS[task_id]["status"] = "failed"
        TASKS[task_id]["error"] = str(e)
    finally:
        if input_path.exists():
            input_path.unlink()

@app.post("/analyze")
async def analyze_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="PDF 파일만 업로드 가능합니다.")
    
    task_id = str(uuid.uuid4())
    input_path = TEMP_DIR / f"{task_id}.pdf"
    output_path = OUTPUT_DIR / f"{task_id}.md"
    
    try:
        # 파일 저장
        with input_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # 초기 상태 저장
        TASKS[task_id] = {
            "status": "pending",
            "result": None,
            "error": None
        }
        
        # 백그라운드 작업 등록
        background_tasks.add_task(process_pdf_task, task_id, input_path, output_path)
        
        # 클라이언트에게는 즉시 task_id 반환
        return JSONResponse(status_code=202, content={
            "task_id": task_id,
            "status": "pending",
            "message": "분석 작업이 예약되었습니다. GET /status/{task_id} 를 통해 상태를 확인하세요."
        })
        
    except Exception as e:
        if input_path.exists():
            input_path.unlink()
        raise HTTPException(status_code=500, detail=f"파일 업로드 및 작업 예약 중 오류 발생: {str(e)}")

@app.get("/status/{task_id}")
async def get_status(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="해당 작업 ID를 찾을 수 없습니다.")
        
    return JSONResponse(content=task)

@app.get("/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
