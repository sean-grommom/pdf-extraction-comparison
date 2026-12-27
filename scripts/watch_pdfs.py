"""Watch drop-pdfs and run the comparison, with one output batch per session."""
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import time

from compare_pdf import OUTPUT, ROOT, TOOLS, new_batch, selected_tools

INBOX = ROOT / "drop-pdfs"
GREEN, YELLOW, RED, CYAN, DIM, BOLD = "32", "33", "31", "36", "90", "1"
# What compare_pdf.py prints when each step ends, what to call the step, and its share of the time.
STEPS = [(f"{name}: ", "Extracting text", 12 if name == "docling" else 1) for name in TOOLS]
STEPS += [(f"render {name}: ", "Drawing page images", 1) for name in ("pymupdf", "pypdfium2")]
STEPS += [(f"tables {name}: ", "Looking for tables", 1) for name in ("pymupdf", "pdfplumber", "pdfplumber_text")]
STEPS += [(f"OCR {name}: ", "Reading the page images (OCR)", 12) for name in ("pymupdf", "pypdfium2")]
STEPS += [("OCR paddleocr_vl: ", "Reading the page images (PaddleOCR-VL, slow)", 40)]


def steps_for(enabled):
    """Leave out the steps for tools that are off, so the progress bar matches what runs."""
    def runs(prefix):
        name = prefix.removesuffix(": ").replace("OCR ", "ocr_").replace("tables ", "tables_")
        return prefix.startswith("render ") or name in enabled
    return [step for step in STEPS if runs(step[0])]


def color(code, text):
    return f"\x1b[{code}m{text}\x1b[0m"


def shorten(text, width):
    return text if len(text) <= width else text[:width - 3] + "..."


def file_line(mark, name, seconds, note=""):
    return f"  {mark}  {shorten(name, 34):<34}  {int(seconds):>4}s  {note}"


def show_live(share, name, seconds, detail):
    """Draw the bar and a detail line, leaving the cursor where it started."""
    if sys.stdout.isatty():
        filled = int(share * 20)
        bar = color(CYAN, "█" * filled) + color(DIM, "░" * (20 - filled))
        detail = shorten(detail, shutil.get_terminal_size().columns - 6)
        print(f"\r\x1b[J{file_line(f'{bar} {share:4.0%}', name, seconds)}\n     {color(DIM, detail)}\x1b[1A\r", end="", flush=True)


def clear_live():
    if sys.stdout.isatty():
        print("\r\x1b[J", end="", flush=True)


def read_lines(stream, lines):
    for line in stream:
        lines.put(line.rstrip())
    lines.put(None)


def compare(pdf, batch, waiting):
    """Run compare_pdf.py on one PDF with a live progress bar. Return True if it could be read."""
    start = time.monotonic()
    try:
        steps = steps_for(selected_tools())
    except ValueError:
        steps = STEPS  # compare_pdf.py reports the problem
    total = sum(weight for _, _, weight in steps)
    command = [sys.executable, "-u", str(Path(__file__).with_name("compare_pdf.py")), str(pdf), "--output", str(batch)]
    process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    lines = queue.Queue()
    threading.Thread(target=read_lines, args=(process.stdout, lines), daemon=True).start()
    up_next = f"   Up next: {waiting[0]}" + (f" (+{len(waiting) - 1} more)" if len(waiting) > 1 else "") if waiting else ""
    step, done, part, page, report, last = 0, 0, 0, "", None, ""
    while True:
        label = steps[step][1] if step < len(steps) else "Writing the report"
        show_live((done + part) / total, pdf.name, time.monotonic() - start, label + page + up_next)
        try:
            line = lines.get(timeout=1)
        except queue.Empty:
            continue
        if line is None:
            break
        last = line or last
        if line.startswith("Report: "):
            report = Path(line.removeprefix("Report: "))
        for i, (prefix, _, weight) in enumerate(steps):
            if line.startswith(prefix + "page "):
                number, count = map(int, line.removeprefix(prefix + "page ").split(" of "))
                part, page = weight * (number - 1) / count, f", page {number} of {count}"
            elif line.startswith(prefix):
                step, part, page = i + 1, 0, ""
                done = sum(weight for _, _, weight in steps[:step])
    process.wait()
    clear_live()
    seconds = time.monotonic() - start
    if report is None:
        print(file_line(color(RED, "× Failed "), pdf.name, seconds, f"The tool stopped early: {last}"), flush=True)
        return False
    results = json.loads(report.with_name("summary.json").read_text(encoding="utf-8"))["results"].values()
    errors = [result["error"] for result in results if result["status"] != "ok"]
    if len(errors) == len(results):
        locked = any("password" in error.lower() for error in errors)
        print(file_line(color(RED, "× Failed "), pdf.name, seconds, "Password-protected" if locked else "No tool could open it"), flush=True)
        return False
    if errors:
        print(file_line(color(YELLOW, "! Done   "), pdf.name, seconds, f"{len(errors)} of {len(results)} checks failed, see the report"), flush=True)
    else:
        print(file_line(color(GREEN, "√ Done   "), pdf.name, seconds), flush=True)
    return True


def show_finished(outcomes, batch):
    failed = outcomes.count(False)
    count = f"{len(outcomes)} PDF{'s' if len(outcomes) != 1 else ''}"
    print("\n  " + color(YELLOW if failed else GREEN, f"All finished: {count} processed" + (f", {failed} failed" if failed else "")))
    print(f"""
  {color(BOLD, "What to do next")}
    1. Open this folder:  {batch}
    2. Open the folder named after your PDF.
    3. Double-click report.html to compare the results.

  Drop in more PDFs any time, or close this window to stop.
""", flush=True)


def signature(path):
    stat = path.stat()
    return [stat.st_size, stat.st_mtime_ns]


def main():
    os.system("")  # turns on colors in older Windows consoles
    sys.stdout.reconfigure(encoding="utf-8")
    INBOX.mkdir(exist_ok=True)
    OUTPUT.mkdir(exist_ok=True)
    batch = None  # created with the first PDF, so an unused session leaves no folder
    processed = {}
    previous = {}
    outcomes = []
    print(f"\n  {color(BOLD, 'PDF comparison')}\n\n  Ready. Drop PDFs into the drop-pdfs folder.\n  Keep this window open while they process.\n", flush=True)
    while True:
        current = {}
        for pdf in sorted(INBOX.iterdir()):
            if not pdf.is_file() or pdf.suffix.lower() != ".pdf":
                continue
            try:
                current[pdf.name] = signature(pdf)
            except OSError:
                continue
        waiting = [name for name, stamp in current.items() if processed.get(name) != stamp]
        ready = [name for name in waiting if previous.get(name) == current[name]]
        for i, name in enumerate(ready):
            batch = batch or new_batch(OUTPUT)
            outcomes.append(compare(INBOX / name, batch, ready[i + 1:]))
            processed[name] = current[name]
        if outcomes and not waiting:
            show_finished(outcomes, batch)
            outcomes = []
        processed = {name: stamp for name, stamp in processed.items() if name in current}
        previous = current
        time.sleep(3)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
