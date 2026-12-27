"""Rendering, OCR, and table extraction for compare_pdf.py."""
import importlib.metadata
import json
from pathlib import Path
import time

PADDLE_MODEL = Path(__file__).resolve().parent.parent / "models" / "PaddleOCR-VL-1.8"


def render_mupdf(path, directory):
    import pymupdf
    files = []
    with pymupdf.open(path) as doc:
        for i, page in enumerate(doc, 1):
            target = directory / f"page-{i:04}.png"
            page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False).save(target)
            files.append(target)
    return files


def render_pdfium(path, directory):
    import pypdfium2
    files = []
    doc = pypdfium2.PdfDocument(path)
    try:
        doc.init_forms()  # without this, filled-in form values are not drawn
        for i, page in enumerate(doc, 1):
            try:
                bitmap = page.render(scale=2)
                try:
                    target = directory / f"page-{i:04}.png"
                    bitmap.to_pil().save(target)
                    files.append(target)
                finally:
                    bitmap.close()
            finally:
                page.close()
    finally:
        doc.close()
    return files


def tables_mupdf(path):
    import pymupdf
    with pymupdf.open(path) as doc:
        return [{"page": i, "tables": [table.extract() for table in page.find_tables().tables]} for i, page in enumerate(doc, 1)]


def tables_plumber(path):
    import pdfplumber
    with pdfplumber.open(path) as doc:
        return [{"page": i, "tables": page.extract_tables()} for i, page in enumerate(doc.pages, 1)]


def tables_plumber_text(path):
    import pdfplumber
    settings = {"vertical_strategy": "text", "horizontal_strategy": "text"}
    with pdfplumber.open(path) as doc:
        return [{"page": i, "tables": page.extract_tables(settings)} for i, page in enumerate(doc.pages, 1)]


def ocr_paddle(files):
    """Read page images with PaddleOCR-VL, on an NVIDIA or Intel graphics card if PyTorch can use one."""
    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor
    if torch.cuda.is_available():
        device, dtype, pixels = "cuda", torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32, 1003520
    elif torch.xpu.is_available():
        device, dtype, pixels = "xpu", torch.bfloat16, 1003520  # the model's own settings
    else:
        # On this processor float32 is about five times faster than bfloat16, and smaller images are much faster.
        device, dtype, pixels = "cpu", torch.float32, 500000
        torch.set_num_threads(6)  # faster than using every core on this PC
    model = AutoModelForImageTextToText.from_pretrained(PADDLE_MODEL, dtype=dtype, local_files_only=True).eval().to(device)
    processor = AutoProcessor.from_pretrained(PADDLE_MODEL, local_files_only=True)
    limit = 2048
    pages = []
    for i, file in enumerate(files, 1):
        print(f"OCR paddleocr_vl: page {i} of {len(files)}")
        content = [{"type": "image", "image": Image.open(file).convert("RGB")}, {"type": "text", "text": "OCR:"}]
        inputs = processor.apply_chat_template(
            [{"role": "user", "content": content}], add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt",
            images_kwargs={"size": {"shortest_edge": 112896, "longest_edge": pixels}}).to(device)
        with torch.inference_mode():
            tokens = model.generate(**inputs, max_new_tokens=limit, do_sample=False, use_cache=True)[0][inputs["input_ids"].shape[1]:]
        text = processor.decode(tokens, skip_special_tokens=True)
        pages.append(text + ("\n[Stopped early: this page reached the length limit]" if len(tokens) == limit else ""))
    return pages


TABLE_TOOLS = [("pymupdf", "pymupdf", tables_mupdf), ("pdfplumber", "pdfplumber", tables_plumber), ("pdfplumber_text", "pdfplumber", tables_plumber_text)]
OCR_NAMES = ["ocr_pymupdf", "ocr_pypdfium2", "ocr_paddleocr_vl"]


def run_extras(path, output, enabled):
    results = {}
    rendered = {}
    texts = {}
    tables = {}
    for name, package, render in [("pymupdf", "pymupdf", render_mupdf), ("pypdfium2", "pypdfium2", render_pdfium)]:
        start = time.perf_counter()
        try:
            directory = output / "renders" / name
            directory.mkdir(parents=True)
            files = render(path, directory)
            rendered[name] = files
            results["render_" + name] = {"status": "ok", "version": importlib.metadata.version(package), "pages": len(files), "directory": str(directory.relative_to(output)), "seconds": round(time.perf_counter() - start, 3)}
            print(f"render {name}: {len(files)} pages -> {directory}")
        except Exception as exc:
            results["render_" + name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
            print(f"render {name}: ERROR: {exc}")
    for name, package, extract in TABLE_TOOLS:
        if "tables_" + name not in enabled:
            continue
        start = time.perf_counter()
        try:
            pages = extract(path)
            tables["tables_" + name] = pages
            target = output / f"tables_{name}.json"
            target.write_text(json.dumps(pages, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            results["tables_" + name] = {"status": "ok", "version": importlib.metadata.version(package), "pages": len(pages), "tables": sum(len(page["tables"]) for page in pages), "output": target.name, "seconds": round(time.perf_counter() - start, 3)}
            print(f"tables {name}: -> {target}")
        except Exception as exc:
            results["tables_" + name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
            print(f"tables {name}: ERROR: {exc}")
    for name, files in rendered.items():
        if "ocr_" + name not in enabled:
            continue
        start = time.perf_counter()
        try:
            from rapidocr_onnxruntime import RapidOCR
            ocr = RapidOCR()
            pages = []
            for i, image in enumerate(files, 1):
                print(f"OCR {name}: page {i} of {len(files)}")
                lines, _ = ocr(str(image))
                pages.append("\n".join(line[1] for line in (lines or [])))
            texts["ocr_" + name] = pages
            target = output / f"ocr_{name}.txt"
            target.write_text("\n\n".join(f"--- Page {i} ---\n{text}" for i, text in enumerate(pages, 1)), encoding="utf-8")
            results["ocr_" + name] = {"status": "ok", "engine": "RapidOCR", "version": importlib.metadata.version("rapidocr-onnxruntime"), "pages": len(pages), "characters": sum(map(len, pages)), "output": target.name, "seconds": round(time.perf_counter() - start, 3)}
            print(f"OCR {name}: -> {target}")
        except Exception as exc:
            results["ocr_" + name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
            print(f"OCR {name}: ERROR: {exc}")
    if "ocr_paddleocr_vl" in enabled and "pypdfium2" in rendered:
        start = time.perf_counter()
        try:
            pages = ocr_paddle(rendered["pypdfium2"])
            texts["ocr_paddleocr_vl"] = pages
            target = output / "ocr_paddleocr_vl.txt"
            target.write_text("\n\n".join(f"--- Page {i} ---\n{text}" for i, text in enumerate(pages, 1)), encoding="utf-8")
            results["ocr_paddleocr_vl"] = {"status": "ok", "engine": PADDLE_MODEL.name, "version": importlib.metadata.version("transformers"), "pages": len(pages), "characters": sum(map(len, pages)), "output": target.name, "seconds": round(time.perf_counter() - start, 3)}
            print(f"OCR paddleocr_vl: -> {target}")
        except Exception as exc:
            results["ocr_paddleocr_vl"] = {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
            print(f"OCR paddleocr_vl: ERROR: {exc}")
    return results, texts, tables, rendered
