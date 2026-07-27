import os
from pdf2image import convert_from_path
import pytesseract

def main():
    input_path = "input_files/a.pdf"
    output_path = "debug/raw_ocr.txt"
    
    print(f"OCR 추출 시작: {input_path}")
    images = convert_from_path(input_path, dpi=300)
    text_parts = []
    
    for i, img in enumerate(images):
        page_text = pytesseract.image_to_string(img, lang="kor+eng", config="--psm 6")
        text_parts.append(f"--- [PAGE {i+1}] ---\n{page_text}\n")
        print(f"Page {i+1}/{len(images)} done.")
        
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(text_parts))
    print(f"저장 완료: {output_path}")

if __name__ == "__main__":
    main()
