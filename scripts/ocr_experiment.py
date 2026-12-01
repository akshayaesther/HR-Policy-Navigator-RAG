"""Measure whether higher OCR render resolution or light cleanup helps the scanned notice.

For each (dpi, preprocessing) variant the scanned PDF is OCR'd, then every page's text
is scored against the scanned-notice evaluation question with the production
cross-encoder. Only measures; it changes no pipeline code and no threshold.
Writes ``results/ocr_experiment.json``.

Run: python -m scripts.ocr_experiment
"""

import io
import json
import statistics
from pathlib import Path
from typing import Dict, List

import fitz
from PIL import Image, ImageOps
from rapidocr_onnxruntime import RapidOCR
from sentence_transformers import CrossEncoder

from backend.config import Settings

ROOT = Path(__file__).resolve().parents[1]
PDF_PATH = ROOT / "backend" / "data" / "documents" / "Scanned_Notice.pdf"
OUTPUT_PATH = ROOT / "results" / "ocr_experiment.json"
QUESTION = "What notice is visible in the scanned employee notice?"
DPIS = (150, 200, 300, 400, 600)


def ocr_pages(doc: fitz.Document, engine: RapidOCR, dpi: int, preprocess: bool) -> List[str]:
    """OCR every page, optionally converting to grayscale with auto-contrast first."""
    texts = []
    for page in doc:
        image = Image.open(io.BytesIO(page.get_pixmap(dpi=dpi).tobytes("png")))
        if preprocess:
            image = ImageOps.autocontrast(ImageOps.grayscale(image), cutoff=1)
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        result, _ = engine(buffer.getvalue())
        texts.append("\n".join(line[1] for line in (result or [])))
    return texts


def respace_line(line: list, ratio: float) -> str:
    """Rebuild a line's text from per-character boxes, inserting a space at wide gaps."""
    chars, boxes = line[4], line[3]
    spans = [(box[0][0], box[1][0]) for box in boxes]
    median_width = statistics.median(x1 - x0 for x0, x1 in spans)
    text = chars[0]
    for i in range(1, len(chars)):
        text += (" " if spans[i][0] - spans[i - 1][1] > ratio * median_width else "") + chars[i]
    return text


def ocr_pages_char_gap(doc: fitz.Document, engine: RapidOCR, dpi: int, ratio: float) -> List[str]:
    """OCR with RapidOCR's return_word_box option and respace from character-box gaps."""
    texts = []
    for page in doc:
        result, _ = engine(page.get_pixmap(dpi=dpi).tobytes("png"), return_word_box=True)
        texts.append("\n".join(respace_line(line, ratio) for line in (result or [])))
    return texts


def main() -> None:
    reranker = CrossEncoder(Settings(_env_file=None).reranker_model_name)
    engine = RapidOCR()
    doc = fitz.open(PDF_PATH)
    rows: List[Dict] = []
    for dpi in DPIS:
        for preprocess in (False, True):
            texts = ocr_pages(doc, engine, dpi, preprocess)
            words = "\n".join(texts).split()
            scores = [float(s) for s in reranker.predict([[QUESTION, t] for t in texts])]
            rows.append({
                "dpi": dpi,
                "preprocess": preprocess,
                "characters": sum(len(t) for t in texts),
                "words": len(words),
                "avg_word_length": round(sum(len(w) for w in words) / max(1, len(words)), 1),
                "words_over_18_chars": sum(len(w) > 18 for w in words),
                "page_scores": [round(s, 4) for s in scores],
                "best_page_score": round(max(scores), 4),
                "page1_score": round(scores[0], 4),
            })
            print(rows[-1], flush=True)
    for ratio in (0.15, 0.3):
        texts = ocr_pages_char_gap(doc, engine, 300, ratio)
        words = "\n".join(texts).split()
        scores = [float(s) for s in reranker.predict([[QUESTION, t] for t in texts])]
        rows.append({
            "dpi": 300, "preprocess": f"return_word_box + char-gap spacing (gap > {ratio} x median char width)",
            "characters": sum(len(t) for t in texts), "words": len(words),
            "avg_word_length": round(sum(len(w) for w in words) / max(1, len(words)), 1),
            "words_over_18_chars": sum(len(w) > 18 for w in words),
            "page_scores": [round(s, 4) for s in scores],
            "best_page_score": round(max(scores), 4), "page1_score": round(scores[0], 4),
        })
        print(rows[-1], flush=True)
    OUTPUT_PATH.write_text(json.dumps({"question": QUESTION, "variants": rows}, indent=2), encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
