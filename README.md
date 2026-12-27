# PDF extraction comparison

Drop in a PDF and see what different Python libraries get out of it, side by side, in one HTML report.

![Report for a two-column sample page, with the page image on the left and each library's output on the right](docs/report.png)

## Why I made this

PDF libraries often disagree about the same page. One mixes two columns together, another misses a table, and another hands you gibberish without raising any error. A character count won't tell you that, so I wanted to see each tool's output right next to an image of the page and judge for myself.

Everything runs on your own computer. Your PDFs aren't uploaded anywhere.

## How to use it

I run this on Windows with Python 3.14, and haven't tried anything else. You'll want about 8 GB of free disk space.

From the project folder, install the libraries and download the models (about 2.6 GB). You only do this once:

```powershell
python -m pip install --target libraries -r requirements.txt
```

```powershell
python scripts\download_models.py
```

Then double-click `Start PDF comparison.bat`. It opens the `drop-pdfs` folder and a watcher window. Copy your PDFs in, leave the window open, and open `report.html` from the `output` folder when each one is done.

If you'd rather run a single file:

```powershell
python scripts\compare_pdf.py "C:\path\to\your document.pdf"
```

The last line it prints tells you where the report is.

**Don't need every tool?** Open `tools.ini`, change `on` to `off`, and save. The next PDF picks it up.

A few things worth knowing:

- If one tool fails, the report records the error and the others carry on.
- Password-protected PDFs don't work.
- The watcher processes everything in `drop-pdfs` again each time you start it, so clear out PDFs you're done with.

## Folder structure

This is how it looks once you've set it up and run it. Keep the layout as it is, because the scripts look for these folders.

```
pdf-extraction-comparison/
├── Start PDF comparison.bat   double-click to start
├── tools.ini                  turn tools on or off
├── requirements*.txt          what to install
├── scripts/                   the code
├── docs/                      the screenshot above
├── drop-pdfs/                 your PDFs go here
├── output/                    results, by date and batch
│   └── 2026-12-26/
│       └── Batch 1 - 2026-12-26/
│           └── invoice/
│               └── report.html
├── libraries/                 installed libraries
└── models/                    Docling and PaddleOCR-VL models
```

`drop-pdfs`, `output`, `libraries` and `models` are created on your computer and never uploaded to GitHub.

Next to each `report.html` you also get the raw results:

| Files | What's in them |
|---|---|
| `.txt` | Plain text from each library, including the OCR results |
| `pymupdf4llm.md`, `docling.md` | Markdown versions |
| `tables_*.json` | Detected tables as rows and cells |
| `renders/` | An image of every page |
| `summary.json` | Versions, rough timings and any errors |

## FYI: if you have a graphics card

You don't need one. Everything works on the processor.

Only **PaddleOCR-VL** uses a graphics card here, through **PyTorch**. It's also the slowest step, so that's where a card helps. Docling uses PyTorch too, but I've kept it on the processor, and the other libraries don't use the graphics card at all.

I use PyTorch for Intel Arc graphics, where a full page takes about a minute. To get the right PyTorch build, use one of these **instead of** the install command above:

Intel Arc:

```powershell
python -m pip install --target libraries -r requirements.txt -r requirements-intel-gpu.txt
```

NVIDIA (CUDA 13.2; I haven't been able to test this one):

```powershell
python -m pip install --target libraries -r requirements.txt -r requirements-nvidia-gpu.txt
```

- Keep your graphics driver up to date.
- There's nothing to switch on. If PyTorch can see the card, it gets used. If it can't, you quietly get the processor, with smaller page images that can lose small text.
- AMD cards aren't supported here, so stick with the normal install.
- Already installed the other version? Delete `libraries` first.

## What I found

I tried these:

| Task | Tools |
|---|---|
| Text | PyMuPDF, pypdf, pdfplumber, pdfminer.six, pypdfium2 |
| Markdown | PyMuPDF4LLM, Docling |
| OCR | RapidOCR, PaddleOCR-VL 1.8 |
| Tables | PyMuPDF, pdfplumber (ruled lines and text alignment) |
| Page images | PyMuPDF, pypdfium2 |

I tested them on small PDFs that each had one common problem:

| Problem | What happened |
|---|---|
| Two columns | pdfminer.six, PyMuPDF4LLM and Docling kept the columns apart. PyMuPDF, pypdf, pdfplumber and pypdfium2 mixed them line by line. |
| Table without lines | PyMuPDF's table finder and PyMuPDF4LLM found it. Docling ran the cells together. pdfplumber only found it with its text strategy, which also saw "tables" in ordinary paragraphs. |
| Text stored in reverse order | PyMuPDF, pypdf, pypdfium2 and Docling returned the steps last to first. PyMuPDF's `sort=True` and pypdf's layout mode fixed it. |
| Broken font mapping | pdfplumber and pdfminer.six recovered the text. The other text extractors, Docling included, returned gibberish with no error. |
| Scanned page with a table | The text libraries found nothing. Docling rebuilt the table correctly. RapidOCR lost the rows and missed a digit. PaddleOCR-VL kept the rows but dropped the empty cells, so a lone price no longer showed its column. |
| Filled-in form field | PyMuPDF, PyMuPDF4LLM and Docling returned the value. pypdf, pdfplumber, pdfminer.six and pypdfium2 returned only the label. |

No library won everywhere. These were small tests with specific versions and settings, so take them as examples rather than a benchmark.

## License

[AGPL-3.0](LICENSE), because PyMuPDF is AGPL-3.0 or commercially licensed. The other libraries and models have their own licenses.
