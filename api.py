import os
import shutil
import json
import asyncio
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

# .env 로드
load_dotenv()

# DEEPSEEK_API_KEY 검증
if not os.environ.get("DEEPSEEK_API_KEY"):
    raise RuntimeError("DEEPSEEK_API_KEY가 설정되어 있지 않습니다. 프로젝트 루트의 '.env' 파일에 추가하세요.")

# FastAPI 앱 생성
app = FastAPI(
    title="Seteuk AI Backend",
    description="생기부 PDF 파일을 분석하여 정형화된 JSON 데이터로 반환하는 API",
    version="1.0.0"
)

# 디렉토리 설정
TEMP_DIR = Path("temp")
OUTPUT_DIR = Path("output")
TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# 그래프 빌드는 앱 시작 시 한 번만 수행해도 됩니다.
from pipeline.graph import build_graph
pipeline_graph = build_graph()

def run_pipeline_sync(input_path: Path, output_path: Path) -> dict:
    """별도 스레드에서 실행할 동기 파이프라인 함수"""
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
    
    # LangGraph 실행
    result_state = pipeline_graph.invoke(initial_state)
    return result_state

@app.post("/analyze")
async def analyze_document(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="PDF 파일만 업로드 가능합니다.")
    
    # 고유 파일명 생성 (충돌 방지)
    import uuid
    file_id = str(uuid.uuid4())
    input_path = TEMP_DIR / f"{file_id}.pdf"
    output_path = OUTPUT_DIR / f"{file_id}.md"
    
    try:
        # 파일 저장
        with input_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # 파이프라인을 별도 스레드에서 실행 (event loop 충돌 회피)
        result_state = await asyncio.to_thread(run_pipeline_sync, input_path, output_path)
        
        if result_state.get("errors"):
            # 에러가 발생한 경우 로깅하거나 함께 반환
            pass
            
        # generate_output.py 에서 생성한 JSON 파일 경로
        json_output_path = output_path.with_suffix(".json")
        
        if not json_output_path.exists():
            raise HTTPException(status_code=500, detail="결과 JSON 파일이 생성되지 않았습니다.")
            
        # JSON 결과 읽어서 반환
        with json_output_path.open("r", encoding="utf-8") as f:
            final_data = json.load(f)
            
        # 에러와 타임 로그도 포함
        final_data["errors"] = result_state.get("errors", [])
        final_data["time_logs"] = result_state.get("time_logs", [])
        
        return JSONResponse(content=final_data)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"분석 중 오류 발생: {str(e)}")
        
    finally:
        # 임시 파일 정리 (원할 경우 output 파일도 정리 가능)
        if input_path.exists():
            input_path.unlink()

@app.get("/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=True)
