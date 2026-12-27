"""Write report.html: each page image beside every tool's output."""
from html import escape
import re
from urllib.parse import quote

LABELS = {
    "pymupdf": "PyMuPDF (default)",
    "pymupdf_sort": "PyMuPDF (sort=True)",
    "pymupdf4llm": "PyMuPDF4LLM (Markdown)",
    "pypdf": "pypdf (default)",
    "pypdf_layout": "pypdf (layout mode)",
    "pdfplumber": "pdfplumber",
    "pdfminer_six": "pdfminer.six",
    "pypdfium2": "pypdfium2",
    "docling": "Docling (Markdown)",
    "ocr_pymupdf": "OCR of PyMuPDF image",
    "ocr_pypdfium2": "OCR of pypdfium2 image",
    "ocr_paddleocr_vl": "PaddleOCR-VL of pypdfium2 image",
    "tables_pymupdf": "Tables: PyMuPDF (default)",
    "tables_pdfplumber": "Tables: pdfplumber (default, uses ruled lines)",
    "tables_pdfplumber_text": "Tables: pdfplumber (text strategy, uses alignment)",
    "render_pymupdf": "Page image: PyMuPDF",
    "render_pypdfium2": "Page image: pypdfium2",
}
KEEP_COLUMNS = {"pymupdf_sort", "pypdf_layout"}
EXPLANATIONS = {
    "pymupdf_sort": "Reorders text by its position on the page, roughly top to bottom and left to right. This can fix text stored out of order, but may read across columns instead of down each one. Spaces may be added to reflect the layout.",
    "pypdf_layout": "Uses spaces and blank lines to approximate the page layout. Large or uneven gaps reflect estimated positions and font widths; text in separate columns may appear on the same line.",
    "tables_pymupdf": "Finds table boundaries using PyMuPDF's default settings, including a line-based strategy that examines drawn shapes and lines, with layout analysis enabled. It then groups text into detected cells. Results can miss tables or mistake other content for a table.",
    "tables_pdfplumber": "Uses drawn lines and rectangle edges as possible cell borders, then groups text inside the resulting cells. Tables without drawn borders can be missed.",
    "tables_pdfplumber_text": "Infers imaginary row and column boundaries from aligned words instead of drawn borders. This can find borderless tables, but aligned paragraphs or columns can be mistaken for tables.",
}

STYLE = """
:root { color-scheme: light dark; --line: light-dark(#ccc, #555); --soft: light-dark(#f4f4f4, #2a2a2a); }
body { font: 15px/1.45 system-ui, sans-serif; margin: 0; }
header { position: sticky; top: 0; z-index: 1; background: Canvas; border-bottom: 1px solid var(--line); padding: 10px 20px; display: flex; flex-wrap: wrap; gap: 8px 20px; align-items: center; }
h1 { font-size: 17px; margin: 0; overflow-wrap: anywhere; }
h2 { font-size: 14px; margin: 0; padding: 7px 10px; background: var(--soft); border-bottom: 1px solid var(--line); }
details { padding: 10px 20px; }
fieldset { border: 0; margin: 8px 0; padding: 0; display: flex; flex-wrap: wrap; gap: 4px 18px; }
.filters { position: relative; padding: 0; }
.filters summary { cursor: pointer; border: 1px solid var(--line); border-radius: 5px; padding: 4px 10px; background: var(--soft); white-space: nowrap; }
.filter-panel { position: absolute; right: 0; top: calc(100% + 8px); width: min(420px, calc(100vw - 40px)); max-height: min(65vh, 600px); overflow: auto; box-sizing: border-box; padding: 14px; border: 1px solid var(--line); border-radius: 8px; background: Canvas; box-shadow: 0 8px 24px #0003; }
.filters p { margin: 3px 0 10px; color: light-dark(#536071, #b4becb); font-size: 13px; }
.filters fieldset { gap: 8px; margin: 0; }
.chip { cursor: pointer; position: relative; }
.chip input { position: absolute; opacity: 0; }
.chip span { display: inline-block; border: 1px solid light-dark(#cbd2da, #69727e); border-radius: 999px; padding: 6px 12px; background: light-dark(#eef0f2, #30363d); color: light-dark(#58616d, #bec5ce); font-size: 13px; font-weight: 600; }
.chip input:checked + span { background: light-dark(#dceef0, #19474d); color: light-dark(#07535b, #c4f2f0); border-color: light-dark(#78b5b9, #438b91); }
.chip input:focus-visible + span { outline: 3px solid #d09124; outline-offset: 2px; }
.explanation { margin: 0; padding: 9px 10px; font-size: 13px; line-height: 1.45; background: light-dark(#f0f8f8, #203b3d); color: light-dark(#31595c, #c4dddd); border-bottom: 1px solid var(--line); }
.page { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 20px; padding: 10px 20px 30px; }
.page[hidden], [hidden] { display: none; }
.images { position: sticky; top: 64px; align-self: start; max-height: calc(100vh - 80px); overflow: auto; }
.images img { width: 100%; border: 1px solid var(--line); box-sizing: border-box; }
.outputs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 330px), 1fr)); gap: 14px; align-items: start; }
.card { border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
pre { margin: 0; padding: 10px; font: 13px/1.4 Consolas, monospace; white-space: pre-wrap; overflow-wrap: anywhere; max-height: 460px; overflow: auto; }
pre.columns { white-space: pre; overflow-wrap: normal; }
.scroll { padding: 10px; overflow: auto; max-height: 460px; }
.empty { padding: 10px; margin: 0; font-style: italic; color: light-dark(#a33, #f99); }
table { border-collapse: collapse; margin-bottom: 10px; }
td, th { border: 1px solid var(--line); padding: 3px 8px; text-align: left; vertical-align: top; }
@media (max-width: 800px) { .page { grid-template-columns: minmax(0, 1fr); } .images { position: static; max-height: none; } }
"""

SCRIPT = """
const pages = [...document.querySelectorAll('.page')];
const pick = document.getElementById('page');
function show(i) {
  if (!pages[i]) return;
  pages.forEach((p, n) => p.hidden = n !== i);
  pick.value = i;
  document.getElementById('prev').disabled = i === 0;
  document.getElementById('next').disabled = i === pages.length - 1;
  scrollTo(0, 0);
}
if (pages.length) {
  pick.onchange = () => show(+pick.value);
  document.getElementById('prev').onclick = () => show(+pick.value - 1);
  document.getElementById('next').onclick = () => show(+pick.value + 1);
  show(0);
}
const renderer = document.getElementById('renderer');
function showImages() { document.querySelectorAll('[data-renderer]').forEach(e => e.hidden = e.dataset.renderer !== renderer.value); }
if (renderer) { renderer.onchange = showImages; showImages(); }
document.querySelectorAll('[data-toggle]').forEach(box => {
  const apply = () => document.querySelectorAll(`[data-tool="${box.dataset.toggle}"]`).forEach(e => e.hidden = !box.checked);
  box.onchange = apply;
  apply();
});
"""


def visible(text):
    """Escape text, showing control characters that a browser would hide."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return escape(re.sub(r"[\x00-\x08\x0b-\x1f]", lambda match: chr(0x2400 + ord(match[0])), text))


def text_card(name, text):
    if not text.strip():
        return '<p class="empty">No text found on this page.</p>'
    return f'<pre{" class=columns" if name in KEEP_COLUMNS else ""}>{visible(text)}</pre>'


def table_card(tables):
    if not tables:
        return '<p class="empty">No tables found on this page.</p>'
    html = ""
    for rows in tables:
        html += "<table>" + "".join("<tr>" + "".join(f"<td>{visible(cell or '')}</td>" for cell in row) + "</tr>" for row in rows) + "</table>"
    return f'<div class="scroll">{html}</div>'


def write_report(output, title, results, texts, tables, renders):
    count = max((len(pages) for group in (texts, tables, renders) for pages in group.values()), default=0)
    tools = [*texts, *tables]
    sections = []
    for i in range(count):
        images = "".join(
            f'<img loading="lazy" data-renderer="{name}" src="{quote(files[i].relative_to(output).as_posix())}" alt="Page {i + 1} drawn by {name}">'
            for name, files in renders.items() if i < len(files))
        cards = [(name, text_card(name, pages[i])) for name, pages in texts.items() if i < len(pages)]
        cards += [(name, table_card(pages[i]["tables"])) for name, pages in tables.items() if i < len(pages)]
        body = "".join(f'<article class="card" data-tool="{name}"><h2>{LABELS[name]}</h2>'
                       + (f'<p class="explanation">{escape(EXPLANATIONS[name])}</p>' if name in EXPLANATIONS else "")
                       + f'{card}</article>' for name, card in cards)
        sections.append(f'<section class="page"{" hidden" if i else ""}><div class="images">{images}</div><div class="outputs">{body}</div></section>')
    rows = "".join(
        f"<tr><td>{LABELS[name]}</td><td>{result['status']}</td><td>{result.get('characters', '')}</td><td>{result.get('tables', '')}</td>"
        f"<td>{result.get('seconds', '')}</td><td>{escape(result.get('error', ''))}</td></tr>" for name, result in results.items())
    errors = sum(result["status"] != "ok" for result in results.values())
    options = "".join(f'<option value="{i}">Page {i + 1} of {count}</option>' for i in range(count))
    controls = f'<span><button id="prev">Previous</button> <select id="page" aria-label="Page">{options}</select> <button id="next">Next</button></span>' if count else ""
    if renders:
        controls += '<label>Page image: <select id="renderer">' + "".join(f'<option value="{name}">{name}</option>' for name in renders) + "</select></label>"
    toggles = "".join(f'<label class="chip"><input type="checkbox" checked data-toggle="{name}"><span>{LABELS[name]}</span></label>' for name in tools)
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} - PDF comparison</title><style>{STYLE}</style></head><body>
<header><h1>{escape(title)}</h1>{controls}{f'<details class="filters"><summary>Choose outputs</summary><div class="filter-panel"><p>Click an output to show or hide it. Colored means visible; gray means hidden.</p><fieldset aria-label="Choose outputs">{toggles}</fieldset></div></details>' if tools else ""}</header>
<details{" open" if errors else ""}><summary>Run summary ({errors} errors)</summary>
<p>"ok" means the tool ran, not that its output is right. Timings are rough and include first-use loading.</p>
<div style="overflow:auto"><table><tr><th>Tool</th><th>Status</th><th>Characters</th><th>Tables</th><th>Seconds</th><th>Error</th></tr>{rows}</table></div></details>
{"".join(sections)}
<script>{SCRIPT}</script></body></html>
"""
    target = output / "report.html"
    target.write_text(html, encoding="utf-8")
    return target
