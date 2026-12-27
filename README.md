# PDF extraction comparison

Drop in a PDF and see what different Python libraries get out of it, side by side, in one HTML report.

I built this because PDF libraries often disagree about the same page. One mixes two columns together, another misses a table, and another returns gibberish without raising an error. A character count doesn't show that, so the report puts each tool's output next to an image of the page.

![Report for a two-column sample page, with the page image on the left and each library's output on the right](docs/report.png)

## What it compares

| Task | Tools |
|---|---|
| Text | PyMuPDF, pypdf, pdfplumber, pdfminer.six, pypdfium2 |
| Markdown | PyMuPDF4LLM, Docling |
| OCR | RapidOCR, PaddleOCR-VL 1.8 |
| Tables | PyMuPDF, pdfplumber (ruled-line and text-alignment strategies) |
| Page images | PyMuPDF, pypdfium2 |

PyMuPDF and pypdf each run with two text settings, because the setting can matter as much as the library. Everything runs locally, so your PDFs are not uploaded.

## What I found

I tested with small PDFs that each isolate one common problem.

| Problem | Result |
|---|---|
| Two columns | pdfminer.six, PyMuPDF4LLM, and Docling kept the columns separate. PyMuPDF, pypdf, pdfplumber, and pypdfium2 mixed them line by line. |
| Table without lines | PyMuPDF's table finder and PyMuPDF4LLM found it. Docling ran the cells together. pdfplumber's default settings did not, but its text strategy did. That strategy also reported "tables" in ordinary paragraphs. |
| Text stored in reverse order | PyMuPDF, pypdf, pypdfium2, and Docling returned the steps from last to first. PyMuPDF's `sort=True` and pypdf's layout mode fixed the order. |
| Broken font mapping | pdfplumber and pdfminer.six recovered the text. Every other text extractor, including Docling, returned gibberish with no error. |
| Scanned page with a table | The text libraries found nothing. Docling rebuilt the table correctly. RapidOCR read most of the words but lost the rows and missed a digit. PaddleOCR-VL 1.8 kept the rows but dropped the empty cells, so a lone price no longer shows its column. |
| Filled-in form field | PyMuPDF, PyMuPDF4LLM, and Docling returned the value. pypdf, pdfplumber, pdfminer.six, and pypdfium2 returned only the label. |

No library did best on every sample. These are small test files run with specific versions and settings, so treat the results as examples, not a benchmark.

## Set it up

You need:

- Windows
- [Python 3.14](https://www.python.org/downloads/), with **Add python.exe to PATH** ticked in the installer
- About 8 GB of free disk space
- An internet connection for the setup

I haven't tested other Python versions or operating systems.

Unzip the download (or `git clone` the repository), open the project folder in File Explorer, type `powershell` in the address bar, and press Enter. Run the commands below in that window.

**1. Install the libraries.** Every tool runs on the processor (CPU), so no graphics card is needed. This is the base setup:

```powershell
python -m pip install --target libraries -r requirements.txt
```

If you have a supported graphics card, use the matching command below **instead**. See [Graphics cards](#graphics-cards) first.

**2. Download the models** (about 2.6 GB) for Docling and PaddleOCR-VL:

```powershell
python scripts\download_models.py
```

If you skip this, those two show as errors in the report and the other tools still run.

**3. Try it on a PDF** (replace the path with your own):

```powershell
python scripts\compare_pdf.py "C:\path\to\your document.pdf"
```

The last line it prints is the path to `report.html`. Open that file in a browser.

## Graphics cards

A graphics card only speeds up PaddleOCR-VL, the slowest step. Every other tool runs on the processor, including Docling and RapidOCR.

| Your hardware | Install with | Status |
|---|---|---|
| No graphics card, or not sure | `-r requirements.txt` | Base setup |
| Intel Arc | `-r requirements.txt -r requirements-intel-gpu.txt` | Tested. This is what I use. |
| NVIDIA | `-r requirements.txt -r requirements-nvidia-gpu.txt` | Not tested; I don't have one |
| AMD | `-r requirements.txt` | Runs on the processor |

For Intel Arc:

```powershell
python -m pip install --target libraries -r requirements.txt -r requirements-intel-gpu.txt
```

For NVIDIA:

```powershell
python -m pip install --target libraries -r requirements.txt -r requirements-nvidia-gpu.txt
```

Things to know:

- **Update your graphics driver first.** Get it from Intel or NVIDIA.
- **There is no setting to switch on.** The script uses the card if PyTorch can see it, and the processor if it can't. It falls back without a warning.
- **Check that PyTorch sees your card** by running this from the project folder. It should print `True`. For Intel, replace `cuda` with `xpu`.

```powershell
python -c "import sys, os; sys.path.insert(0, 'scripts'); import compare_pdf, torch; print(torch.cuda.is_available())"
```

- **NVIDIA:** the file installs the CUDA 13.2 build. Older cards and drivers may not support it; [pytorch.org](https://pytorch.org/get-started/locally/) lists what does.
- **AMD:** AMD's Windows build of PyTorch that I found needs Python 3.12, so it doesn't fit this setup.
- **Switching builds:** delete the `libraries` folder first, then install again.

## Compare your own PDFs

Double-click `Start PDF comparison.bat`. It opens the `drop-pdfs` folder. Copy PDFs into it, and each report is made while the window stays open.

PaddleOCR-VL is the slow step. I use PyTorch for Intel Arc graphics, and on my laptop it takes about a minute for a full page. On the processor it is slower and uses a smaller image, so it can misread or skip small text.

## Choose which tools run

Open `tools.ini` in a text editor, change `on` to `off` for any tool you want to skip, and save. It applies to drag-and-drop and to the command line, starting with the next PDF. Page images are always drawn.

## How it works

| File | Purpose |
|---|---|
| `scripts/compare_pdf.py` | Runs each text extractor and saves its output, timing, and any error |
| `scripts/compare_extras.py` | Draws page images, runs OCR, and finds tables |
| `scripts/compare_report.py` | Builds the HTML report with no web framework or external assets |
| `scripts/watch_pdfs.py` | Watches `drop-pdfs` and shows live progress |
| `scripts/download_models.py` | Downloads the models |

Each tool runs in its own error handler, so one failure is recorded in the report without stopping the others.

[README-comparison.md](README-comparison.md) describes every output file.

## Limitations

- Password-protected PDFs are not supported.
- Tables in scanned pages are not turned into rows and columns, except where Docling does so in its Markdown.
- Timings include first-use loading, so they are only a rough guide.

## License

[AGPL-3.0](LICENSE), because the project uses PyMuPDF, which is licensed under AGPL-3.0 or a commercial license. The other libraries and the models have their own licenses.
