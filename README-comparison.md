# PDF comparison

## What is in this folder

- `Start PDF comparison.bat`: double-click this to start.
- `drop-pdfs`: put the PDFs you want to compare here.
- `output`: results, grouped by date and then by batch.
- `samples`: small PDFs that each show one common extraction problem.
- `libraries`: the installed PDF libraries. You never need to open it.
- `models`: the AI models Docling and PaddleOCR-VL use. Both run on this PC; your PDFs are not uploaded.
- `scripts`: the Python code for this tool.

## Drop in PDFs

1. Double-click `Start PDF comparison.bat`. It opens the `drop-pdfs` folder and a watcher window.
2. Copy PDFs into `drop-pdfs`, for example from `samples`. Leave the watcher window open while they process.
3. Open `output`, then today's date, then the newest batch. Each PDF has its own folder; double-click `report.html` inside it. Close the watcher window to stop it.

Each time you start the watcher, it makes a new batch when it processes its first PDF:

```
output/2026-12-26/Batch 1 - 2026-12-26/invoice/report.html
output/2026-12-26/Batch 2 - 2026-12-26/invoice/report.html
```

A new session processes everything in `drop-pdfs` again, so remove PDFs you have finished with. To repeat one within a session, take it out of the folder, wait a few seconds, and put it back. The watcher waits for each file to stop changing before processing. Leave only one watcher running at a time. If the window reports an error, open that PDF's report.

## Samples

| File | What it shows |
|---|---|
| `01_simple` | Plain text that every library reads well |
| `02_columns` | Two columns that many libraries mix together |
| `03_table_ruled` | A table with lines |
| `04_table_borderless` | The same table without lines |
| `05_scanned` | A picture of a page, so only OCR finds text |
| `06_reverse_order` | Steps stored in the file from last to first |
| `07_no_unicode_map` | Broken font data that turns text into gibberish |
| `08_hidden_rotated` | Hidden text, sideways text, and accents |
| `09_form_annot` | A filled-in form field and notes |
| `10_password` | A locked file, so every tool reports an error |
| `11_multi_page` | Samples 01, 02, 04, and 05 in one file |

## Run one PDF

You can also run a single PDF from PowerShell:

```powershell
python scripts\compare_pdf.py "C:\path\to\your document.pdf"
```

This makes its own batch in `output`. Use `--output "C:\path\to\results"` to choose a different place.

## What each result folder contains


- `report.html`: each page image beside every text, OCR, and table result. Keep it in its folder, because it loads the images from `renders`.
- Five page-labelled text files: PyMuPDF, pypdf, pdfplumber, pdfminer.six, and pypdfium2.
- `pymupdf4llm.md`: PyMuPDF4LLM's output, which is Markdown. Open it in a Markdown viewer to see the formatting.
- `docling.md`: Docling's output, also Markdown. It works out the page layout and tables, and uses OCR on scanned pages.
- `pymupdf_sort.txt` and `pypdf_layout.txt`: the same libraries with a different setting. PyMuPDF's `sort=True` orders text by position instead of the file's drawing order; pypdf's layout mode uses spaces to imitate the page layout.
- `renders/pymupdf` and `renders/pypdfium2`: PNG images of every page, rendered at 144 DPI for visual comparison.
- `ocr_pymupdf.txt` and `ocr_pypdfium2.txt`: text recognized by RapidOCR from each renderer's images, including image-only scanned pages. These two use the same OCR engine, so this compares inputs to that engine, not different OCR engines. The bundled model is intended primarily for Chinese and English.
- `ocr_paddleocr_vl.txt`: text read by PaddleOCR-VL 1.6 from the pypdfium2 images. This is the slowest step, from about 20 seconds to over 90 seconds a page on this PC. It uses a reduced image size for speed, so small text can be misread or skipped.
- `tables_pymupdf.json` and `tables_pdfplumber.json`: detected tables, grouped by page, as arrays of rows and cells. These use each library's default detection settings.
- `tables_pdfplumber_text.json`: pdfplumber looking for aligned text instead of ruled lines. It can find borderless tables, but it also reports false tables in ordinary paragraphs.
- `summary.json`: versions, counts, rough timings, output locations, and errors for each operation.

PyMuPDF4LLM uses PyMuPDF, and pdfplumber uses pdfminer.six. The other text libraries do not provide a comparable built-in table detector or page renderer. Table detection operates on the PDF's native content; scanned tables are not converted into structured tables by OCR here. Results depend on the document and library settings; timings are not controlled benchmarks. Password-protected PDFs are not supported by the runner. OCR and page images can take considerable time and disk space.

A failure is recorded without stopping other operations; the command returns a nonzero exit code if any operation fails. Libraries are installed locally for this Windows Python 3.14 environment. To recreate the installation, run `python -m pip install --target libraries` from this folder, followed by `pymupdf`, `pypdf`, `pdfplumber`, `pypdfium2`, `rapidocr-onnxruntime`, and `docling`. PaddleOCR-VL runs through `transformers`, which Docling installs. The models are separate: `models/PaddleOCR-VL-1.6` holds the files from `PaddlePaddle/PaddleOCR-VL-1.6` on Hugging Face, and `models/docling` holds Docling's layout, table, and RapidOCR models, downloaded with its `download_models` function.
