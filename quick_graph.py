import sys
from pathlib import Path
from dotenv import load_dotenv

sys.path.append(".")
from pipeline.graph import build_graph

def main():
    debug_dir = Path("debug")
    debug_dir.mkdir(exist_ok=True)
    
    graph = build_graph()
    try:
        png_data = graph.get_graph().draw_mermaid_png()
        png_path = debug_dir / "graph_structure.png"
        with open(png_path, "wb") as f:
            f.write(png_data)
        print(f"✅ 그래프 이미지 생성 완료: {png_path}")
    except Exception as e:
        print(f"❌ 오류 발생: {e}")

if __name__ == "__main__":
    main()
