"""Extract text from a PDF with several libraries for side-by-side comparison."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
sys.path.insert(0, str(ROOT / "libraries"))


def new_batch(output):
    """Create output/<date>/Batch <n> - <date>, one higher than that day's last batch."""
    date = time.strftime("%Y-%m-%d")
    numbers = [int(path.name.split()[1]) for path in (output / date).glob(f"Batch [0-9]* - {date}")]
    batch = output / date / f"Batch {max(numbers, default=0) + 1} - {date}"
    batch.mkdir(parents=True)
    return batch


def extract_pymupdf(path):
    import pymupdf
    with pymupdf.open(path) as doc:
        return [page.get_text() for page in doc]


def extract_pymupdf_sort(path):
    import pymupdf
    with pymupdf.open(path) as doc:
        return [page.get_text(sort=True) for page in doc]


def extract_pymupdf4llm(path):
    import pymupdf4llm
    pages = pymupdf4llm.to_markdown(str(path), page_chunks=True, show_progress=False, use_ocr=False)
    return [page["text"] for page in pages]


def extract_pypdf(path):
    from pypdf import PdfReader
    return [page.extract_text() or "" for page in PdfReader(path).pages]


def extract_pypdf_layout(path):
    from pypdf import PdfReader
    return [page.extract_text(extraction_mode="layout") or "" for page in PdfReader(path).pages]


def extract_pdfplumber(path):
    import pdfplumber
    with pdfplumber.open(path) as doc:
        return [page.extract_text() or "" for page in doc.pages]


def extract_pdfminer(path):
    from pdfminer.high_level import extract_text
    from pdfminer.pdfpage import PDFPage
    with open(path, "rb") as source:
        count = sum(1 for _ in PDFPage.get_pages(source))
    return [extract_text(path, page_numbers=[index]).rstrip("\f") for index in range(count)]


def extract_pdfium(path):
    import pypdfium2
    doc = pypdfium2.PdfDocument(path)
    try:
        result = []
        for page in doc:
            try:
                text_page = page.get_textpage()
                try:
                    result.append(text_page.get_text_range())
                finally:
                    text_page.close()
            finally:
                page.close()
        return result
    finally:
        doc.close()


def extract_docling(path):
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    options = PdfPipelineOptions(artifacts_path=ROOT / "models" / "docling")
    converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
    doc = converter.convert(path).document
    return [doc.export_to_markdown(page_no=number) for number in sorted(doc.pages)]


TOOLS = {
    "pymupdf": ("pymupdf", extract_pymupdf),
    "pymupdf_sort": ("pymupdf", extract_pymupdf_sort),
    "pymupdf4llm": ("pymupdf4llm", extract_pymupdf4llm),
    "pypdf": ("pypdf", extract_pypdf),
    "pypdf_layout": ("pypdf", extract_pypdf_layout),
    "pdfplumber": ("pdfplumber", extract_pdfplumber),
    "pdfminer_six": ("pdfminer.six", extract_pdfminer),
    "pypdfium2": ("pypdfium2", extract_pdfium),
    "docling": ("docling", extract_docling),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="PDF to extract")
    parser.add_argument("--output", type=Path, help="Folder for results (default: a new batch in output)")
    args = parser.parse_args()
    if not args.pdf.is_file():
        parser.error(f"PDF file not found: {args.pdf}")
    parent = args.output or new_batch(OUTPUT)
    output = parent / args.pdf.stem
    run = 1
    while output.exists():
        run += 1
        output = parent / f"{args.pdf.stem} ({run})"
    output.mkdir(parents=True)
    summary = {"input": str(args.pdf.resolve()), "results": {}}
    texts = {}
    for name, (package, extract) in TOOLS.items():
        start = time.perf_counter()
        try:
            version = importlib.metadata.version(package)
            pages = extract(args.pdf)
            texts[name] = pages
            target = output / f"{name}{'.md' if name in ('pymupdf4llm', 'docling') else '.txt'}"
            target.write_text("\n\n".join(f"--- Page {i} ---\n{text}" for i, text in enumerate(pages, 1)), encoding="utf-8")
            summary["results"][name] = {"status": "ok", "version": version, "pages": len(pages), "characters": sum(len(text) for text in pages), "seconds": round(time.perf_counter() - start, 3), "output": target.name}
            print(f"{name}: {len(pages)} pages -> {target}")
        except Exception as exc:
            summary["results"][name] = {"status": "error", "error": f"{type(exc).__name__}: {exc}", "seconds": round(time.perf_counter() - start, 3)}
            print(f"{name}: ERROR: {exc}")
    from compare_extras import run_extras
    results, ocr_texts, tables, renders = run_extras(args.pdf, output)
    summary["results"].update(results)
    (output / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Summary: {output / 'summary.json'}")
    from compare_report import write_report
    print(f"Report: {write_report(output, args.pdf.name, summary['results'], {**texts, **ocr_texts}, tables, renders)}")
    return int(any(result["status"] != "ok" for result in summary["results"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
