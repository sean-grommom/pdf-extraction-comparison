# PDF extraction comparison

Drop in a PDF and see what different Python libraries get out of it, side by side, in one HTML report.

I built this because PDF libraries often disagree about the same page. One mixes two columns together, another misses a table, and another returns gibberish without raising an error. A character count doesn't show that, so the report puts each tool's output next to an image of the page.

![Report for a two-column sample page, with the page image on the left and each library's output on the right](docs/report.png)

## What it compares

| Task | Tools |
|---|---|
| Text | PyMuPDF, pypdf, pdfplumber, pdfminer.six, pypdfium2 |
| Markdown | PyMuPDF4LLM, Docling |
| OCR | RapidOCR, PaddleOCR-VL 1.6 |
| Tables | PyMuPDF, pdfplumber (ruled-line and text-alignment strategies) |
| Page images | PyMuPDF, pypdfium2 |

PyMuPDF and pypdf each run with two text settings, because the setting can matter as much as the library. Everything runs locally, so your PDFs are not uploaded.

## What I found

Each PDF in [`samples`](samples) isolates one common problem.

| Problem | Result |
|---|---|
| Two columns | pdfminer.six, PyMuPDF4LLM, and Docling kept the columns separate. PyMuPDF, pypdf, pdfplumber, and pypdfium2 mixed them line by line. |
| Table without lines | PyMuPDF's table finder and PyMuPDF4LLM found it. Docling ran the cells together. pdfplumber's default settings did not, but its text strategy did. That strategy also reported "tables" in ordinary paragraphs. |
| Text stored in reverse order | PyMuPDF, pypdf, pypdfium2, and Docling returned the steps from last to first. PyMuPDF's `sort=True` and pypdf's layout mode fixed the order. |
| Broken font mapping | pdfplumber and pdfminer.six recovered the text. Every other text extractor, including Docling, returned gibberish with no error. |
| Scanned page with a table | The text libraries found nothing. Docling rebuilt the table correctly. RapidOCR read most of the words but lost the rows and missed a digit. PaddleOCR-VL kept the rows but shifted one price into the wrong column. |
| Filled-in form field | PyMuPDF, PyMuPDF4LLM, and Docling returned the value. pypdf, pdfplumber, pdfminer.six, and pypdfium2 returned only the label. |

No library did best on every sample. These are small test files run with specific versions and settings, so treat the results as examples, not a benchmark.

## Run it

You need Windows, Python 3.14, and about 5 GB of free disk space. The versions in `requirements.txt` are the ones I used; I haven't tested other Python versions or operating systems.

Run these from the project folder:

```powershell
python -m pip install --target libraries -r requirements.txt
```

```powershell
python scripts\download_models.py
```

The second command downloads about 2.6 GB of models for Docling and PaddleOCR-VL. If you skip it, those two show as errors in the report and the other tools still run.

Then compare one PDF:

```powershell
python scripts\compare_pdf.py samples\02_columns.pdf
```

The last line it prints is the path to `report.html`. Open that file in a browser.

To process several PDFs, double-click `Start PDF comparison.bat` and copy them into the `drop-pdfs` folder it opens.

PaddleOCR-VL is the slow step. On my laptop's CPU it takes from about 20 seconds to over 90 seconds a page.

## How it works

| File | Purpose |
|---|---|
| `scripts/compare_pdf.py` | Runs each text extractor and saves its output, timing, and any error |
| `scripts/compare_extras.py` | Draws page images, runs OCR, and finds tables |
| `scripts/compare_report.py` | Builds the HTML report with no web framework or external assets |
| `scripts/watch_pdfs.py` | Watches `drop-pdfs` and shows live progress |
| `scripts/download_models.py` | Downloads the models |

Each tool runs in its own error handler, so one failure is recorded in the report without stopping the others.

The [`docs`](docs) folder has two finished example reports. Download the repository and open `docs/02_columns/report.html` or `docs/05_scanned/report.html` to try one without installing anything.

[README-comparison.md](README-comparison.md) describes every output file and sample.

## Limitations

- Password-protected PDFs are not supported.
- Tables in scanned pages are not turned into rows and columns, except where Docling does so in its Markdown.
- Timings include first-use loading, so they are only a rough guide.

## License

[AGPL-3.0](LICENSE), because the project uses PyMuPDF, which is licensed under AGPL-3.0 or a commercial license. The other libraries and the models have their own licenses.
