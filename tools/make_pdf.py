"""
Build the submission PDF:  docs/ParcelPilot_Capstone_Report.pdf

    python tools/make_pdf.py

Contents: cover page -> Phase 1 design -> final report (Phases 2-5) ->
Appendix A charts -> Appendix B dashboard screenshots -> Appendix C demo trace.

Markdown is converted with the `markdown` package and printed to PDF with
headless Chrome / Edge (already installed on most Windows machines).
"""

from __future__ import annotations

import base64
import html
import io
import re
import shutil
import subprocess
import sys
from pathlib import Path

import markdown
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SHOTS = DOCS / "screenshots"
OUT_HTML = ROOT / "outputs" / "report_print.html"
OUT_PDF = DOCS / "ParcelPilot_Report_Nitin_Kumar_Gahlot_2501060047.pdf"

STUDENT = {
    "name": "Nitin Kumar Gahlot",
    "roll": "2501060047",
    "course": "BCA (AI & DS)",
    "subject": "Analysis and Design of Algorithms (ADA)",
}

# Contents page: (label, text searched in the rendered PDF to find its page, indent level)
TOC = [
    ("Declaration", "DECLARATION_MARK", 0),
    ("Part 1 · Phase 1 — Courier Problem Design and Planning", "Phase 1 — Courier Problem Design and Planning", 0),
    ("Part 2 · Final Report", "ParcelPilot — Final Report", 0),
    ("1. What the system does", "1. What the system does", 1),
    ("2. Phase 2 — Package prioritisation and box filling", "2. Phase 2 — Package prioritisation", 1),
    ("3. Phase 3 — Route maker and graph processing", "3. Phase 3 — Route maker", 1),
    ("4. Phase 4 — Performance testing and optimisation", "4. Phase 4 — Performance testing", 1),
    ("5. Phase 5 — Demonstration", "5. Phase 5 — Demonstration", 1),
    ("Appendix A · Benchmark charts", "Benchmark charts (Phase 4)", 0),
    ("Appendix B · Dashboard screenshots", "Dashboard screenshots (Phase 5)", 0),
    ("Appendix C · Demo output trace", "Demo output trace", 0),
    ("Appendix D · How to run", "How to run", 0),
]

BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "msedge",
]

CSS = """
@page { size: A4; margin: 16mm 15mm 18mm 15mm;
  @bottom-left  { content: "ParcelPilot · Nitin Kumar Gahlot · Roll No. 2501060047"; font: 7.5pt "Segoe UI", Arial, sans-serif; color: #8a8a85; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 7.5pt "Segoe UI", Arial, sans-serif; color: #8a8a85; }
}
@page :first { @bottom-left { content: none; } @bottom-right { content: none; } }
.front h1.center { text-align: center; margin-top: 6mm; }
.decl p { text-align: justify; font-size: 11pt; line-height: 1.7; }
.sign { margin-top: 26mm; display: flex; justify-content: space-between; font-size: 10.5pt; }
.sign div { width: 45%; }
.sign .line { border-top: 1px solid #555; margin-bottom: 4px; }
.toc-list { margin-top: 8mm; font-size: 11pt; }
.toc-row { display: flex; align-items: baseline; gap: 6px; margin: 7px 0; }
.toc-row.l1 { padding-left: 9mm; font-size: 10pt; color: #3a3a38; margin: 4px 0; }
.toc-row .dots { flex: 1; border-bottom: 1px dotted #9a9a95; transform: translateY(-3px); }
.toc-row .pg { min-width: 18px; text-align: right; font-variant-numeric: tabular-nums; }
.toc-row.l0 .lbl { font-weight: 600; color: #123e74; }
.mark { font-size: 1px; color: #fff; }
* { box-sizing: border-box; }
body { font: 10.5pt/1.5 "Segoe UI", system-ui, Arial, sans-serif; color: #1b1b1a; margin: 0; }
h1 { font-size: 20pt; margin: 0 0 10px; color: #123e74; letter-spacing: -.01em; }
h2 { font-size: 14pt; margin: 22px 0 8px; color: #123e74; border-bottom: 2px solid #b9d3f3; padding-bottom: 3px; }
h3 { font-size: 11.5pt; margin: 16px 0 6px; color: #1d5fae; }
h2, h3 { break-after: avoid; }
p, li { orphans: 3; widows: 3; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 9pt; break-inside: avoid; }
th { background: #eaf2fc; color: #123e74; text-align: left; font-weight: 600; }
th, td { border: 1px solid #d5dbe5; padding: 4px 6px; vertical-align: top; }
tr:nth-child(even) td { background: #fafbfd; }
code { font-family: Consolas, "Cascadia Mono", monospace; font-size: 8.8pt; background: #f1f3f6; padding: 1px 4px; border-radius: 3px; }
pre { background: #f6f8fb; border: 1px solid #dde3ec; border-left: 4px solid #2a78d6; border-radius: 6px;
      padding: 8px 10px; font-size: 7.6pt; line-height: 1.35; white-space: pre; overflow: hidden; break-inside: avoid; }
pre code { background: none; padding: 0; font-size: inherit; }
blockquote { margin: 8px 0; padding: 6px 12px; background: #f4f8fe; border-left: 4px solid #7fb0ea; color: #3a3a38; }
a { color: #1d5fae; text-decoration: none; }
hr { border: 0; border-top: 1px solid #dde3ec; margin: 18px 0; }
.part { break-before: page; }
.part-title { font-size: 9pt; font-weight: 700; color: #fff; background: #2a78d6; display: inline-block;
              padding: 3px 10px; border-radius: 4px; letter-spacing: .08em; text-transform: uppercase; margin-bottom: 8px; }

/* cover */
.cover { height: 263mm; display: flex; flex-direction: column; justify-content: space-between; }
.cover .band { background: linear-gradient(135deg, #123e74, #2a78d6); color: #fff; border-radius: 14px; padding: 34px 32px; }
.cover .band h1 { color: #fff; font-size: 34pt; margin: 0; }
.cover .band .tag { font-size: 13pt; opacity: .92; margin-top: 6px; }
.cover .band .pipe { margin-top: 22px; font-size: 10pt; display: flex; flex-wrap: wrap; gap: 6px; }
.cover .band .pipe span { background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.35); border-radius: 999px; padding: 3px 10px; }
.cover .hero { width: 100%; border: 1px solid #dde3ec; border-radius: 10px; }
.cover .meta td { border: none; padding: 3px 8px 3px 0; font-size: 10.5pt; background: none !important; }
.cover .meta td:first-child { color: #6b6a64; width: 34%; }
.toc { columns: 2; font-size: 10pt; }
.toc div { break-inside: avoid; margin: 2px 0; }

figure { margin: 10px 0 14px; break-inside: avoid; text-align: center; }
figure img { max-width: 100%; border: 1px solid #e3e7ee; border-radius: 6px; }
figcaption { font-size: 8.8pt; color: #5a5955; margin-top: 4px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.trace { font-size: 6.6pt; line-height: 1.28; border-left-color: #6250d6; }
"""


def b64_image(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def b64_pil(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def md_to_html(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    # local .md links are meaningless inside the PDF - keep the text only
    text = re.sub(r"\[([^\]]+)\]\((?!http)[^)]+\)", r"\1", text)
    return markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])


def dashboard_slices(path: Path, slice_px: int = 1450):
    """Cut the tall dashboard screenshot into page-sized pieces, trimming the empty tail."""
    img = Image.open(path).convert("RGB")
    w, h = img.size
    # trim the empty background at the bottom
    bg = img.getpixel((5, h - 5))
    bottom = h
    for y in range(h - 1, 0, -8):
        row = img.crop((0, y, w, y + 1)).getcolors(4096) or []
        if any(col != bg for _, col in row):
            bottom = min(h, y + 40)
            break
    img = img.crop((0, 0, w, bottom))
    # even slices; never leave a tiny leftover slice on its own page
    total = img.size[1]
    n = max(1, round(total / slice_px))
    step = -(-total // n)
    return [img.crop((0, y, w, min(total, y + step))) for y in range(0, total, step)]


def build_html(pages: dict | None = None) -> str:
    pages = pages or {}
    S = {k: html.escape(v) for k, v in STUDENT.items()}
    hero = SHOTS / "demo_small_dashboard.png"
    hero_img = Image.open(hero).convert("RGB")
    hero_crop = hero_img.crop((0, 0, hero_img.size[0], min(780, hero_img.size[1])))

    cover = f"""
<section class="cover">
  <div class="band">
    <div style="font-size:10pt;letter-spacing:.12em;text-transform:uppercase;opacity:.85">ADA Capstone Project · Final Report</div>
    <h1>ParcelPilot</h1>
    <div class="tag">An Intelligent Courier Planning System</div>
    <div class="pipe"><span>1 · Merge Sort</span><span>2 · 0/1 Knapsack DP</span><span>3 · Dijkstra</span><span>4 · Nearest-Neighbour TSP + 2-opt</span></div>
  </div>
  <img class="hero" src="{b64_pil(hero_crop)}" alt="dashboard">
  <div>
    <div style="font-size:9pt;letter-spacing:.1em;text-transform:uppercase;color:#6b6a64;margin-bottom:6px">Submitted by</div>
    <table class="meta">
      <tr><td>Name</td><td><b>{S['name']}</b></td></tr>
      <tr><td>Roll No.</td><td><b>{S['roll']}</b></td></tr>
      <tr><td>Course</td><td><b>{S['course']}</b></td></tr>
      <tr><td>Subject</td><td>{S['subject']}</td></tr>
      <tr><td>Project</td><td>Capstone Project: ParcelPilot, an intelligent courier planning system</td></tr>
      <tr><td>Language</td><td>Python 3</td></tr>
    </table>
  </div>
</section>"""

    def pg(key):
        return pages.get(key, "")

    toc_rows = "".join(
        f'<div class="toc-row l{lvl}"><span class="lbl">{html.escape(label)}</span>'
        f'<span class="dots"></span><span class="pg">{pg(key)}</span></div>'
        for label, key, lvl in TOC)
    contents = f"""
<section class="part front"><h1 class="center">Contents</h1><div class="toc-list">{toc_rows}</div></section>"""

    declaration = f"""
<section class="part front decl"><span class="mark">DECLARATION_MARK</span><h1 class="center">Declaration</h1>
<p style="margin-top:10mm">I, <b>{S['name']}</b>, Roll No. <b>{S['roll']}</b>, a student of <b>{S['course']}</b>,
declare that the capstone project titled <b>“ParcelPilot: An Intelligent Courier Planning System”</b>, submitted for the
subject <b>{S['subject']}</b>, is my own work. It was carried out individually, as the assessment requires.</p>
<p>The project implements and evaluates the algorithms covered in the first four lab assessments: sorting,
dynamic programming (0/1 knapsack), graph algorithms (Dijkstra's shortest path) and approximation techniques
(nearest-neighbour TSP with 2-opt improvement). All of them are written in Python and tested on datasets of
several sizes.</p>
<div class="sign">
  <div><div style="height:14mm"></div><div class="line"></div>Date</div>
  <div><div style="height:14mm"></div><div class="line"></div>{S['name']}<br><span style="color:#6b6a64">Roll No. {S['roll']}</span></div>
</div>
</section>"""
    cover = cover + declaration + contents

    part1 = f'<section class="part"><div class="part-title">Part 1</div>{md_to_html(DOCS / "PHASE1_DESIGN.md")}</section>'
    part2 = f'<section class="part"><div class="part-title">Part 2</div>{md_to_html(DOCS / "FINAL_REPORT.md")}</section>'

    charts = [
        ("e1_sorting.png", "E1 · Sorting time vs number of parcels (log scale)"),
        ("e2_knapsack.png", "E2 · Knapsack DP (2-D, 1-D) vs greedy"),
        ("e3_dijkstra.png", "E3 · Single-source Dijkstra vs graph size"),
        ("e4_tsp.png", "E4 · Nearest neighbour, 2-opt and Held–Karp time"),
        ("e5_pipeline.png", "E5 · End-to-end pipeline runtime by step"),
        ("e6_optimisation.png", "E6 · Effect of the optimisations"),
    ]
    figs = "".join(f'<figure><img src="{b64_image(SHOTS / f)}"><figcaption>Figure A{i + 1}. {cap}</figcaption></figure>'
                   for i, (f, cap) in enumerate(charts) if (SHOTS / f).exists())
    appA = f'<section class="part"><div class="part-title">Appendix A</div><h1>Benchmark charts (Phase 4)</h1><div class="grid2">{figs}</div></section>'

    slices = dashboard_slices(hero)
    appB = ('<section class="part"><div class="part-title">Appendix B</div><h1>Dashboard screenshots (Phase 5)</h1>'
            '<p>Generated by <code>python main.py demo</code> → <code>outputs/demo_small_dashboard.html</code>. '
            'The page is interactive in a browser: trip selector, hover tooltips, light/dark theme.</p>'
            + "".join(f'<figure><img src="{b64_pil(s)}"><figcaption>Figure B{i + 1}. Dashboard, part {i + 1} of {len(slices)}</figcaption></figure>'
                      for i, s in enumerate(slices))
            + "</section>")

    trace_file = ROOT / "outputs" / "demo_small_trace.txt"
    trace = trace_file.read_text(encoding="utf-8") if trace_file.exists() else "Run: python main.py demo"
    trace = re.sub(r"\x1b\[[0-9;]*m", "", trace)
    # split the trace at each phase banner so each phase starts cleanly
    blocks = re.split(r"\n(?=\n╔)", trace)
    appC = ('<section class="part"><div class="part-title">Appendix C</div><h1>Demo output trace</h1>'
            '<p>Exact console output of <code>python main.py demo</code> (small dataset: 30 parcels, 15 customers, 2 vans × 60 kg).</p>'
            + "".join(f'<pre class="trace">{html.escape(b.strip(chr(10)))}</pre>' for b in blocks)
            + "</section>")

    appD = """<section class="part"><div class="part-title">Appendix D</div><h1>How to run</h1>
<pre><code>cd "c:\\ADA capstone"
python main.py demo                       # full Phase 1-5 trace + dashboard
python main.py demo --sample medium       # 150 parcels, 4 vans
python main.py plan --input data/large.json --capacity 150 --vans 18
python main.py benchmark                  # Phase 4 experiments (CSV, JSON, charts)
python -m unittest discover -s tests -t . -v
python tools/make_pdf.py                  # rebuild this PDF</code></pre>
<h3>Project structure</h3>
<pre><code>main.py                      CLI: demo | plan | benchmark | report | generate
parcelpilot/models.py        data model (Parcel, Location, Dataset, TripPlan ...)
parcelpilot/sorting.py       merge / quick / heap / insertion sort
parcelpilot/knapsack.py      0/1 knapsack DP (2-D, 1-D), greedy, brute force
parcelpilot/graph.py         adjacency-list graph, Dijkstra, Floyd-Warshall
parcelpilot/tsp.py           nearest neighbour, 2-opt, Held-Karp
parcelpilot/planner.py       pipeline: fleet heap, deadline-aware DP, caching
parcelpilot/benchmark.py     Phase 4 experiments E1-E6
parcelpilot/report.py        HTML dashboard
tests/test_algorithms.py     20 correctness tests
data/                        small / medium / large datasets
docs/                        design, report, screenshots, this PDF</code></pre></section>"""

    return f"""<!doctype html><html><head><meta charset="utf-8"><title>ParcelPilot – Capstone Report</title>
<style>{CSS}</style></head><body>{cover}{part1}{part2}{appA}{appB}{appC}{appD}</body></html>"""


def find_browser() -> str:
    for b in BROWSERS:
        if Path(b).exists() or shutil.which(b):
            return b
    sys.exit("Chrome or Edge not found - open outputs/report_print.html and use Print -> Save as PDF.")


def render(browser: str, pages: dict | None) -> None:
    OUT_HTML.write_text(build_html(pages), encoding="utf-8")
    subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT_PDF}", OUT_HTML.resolve().as_uri()],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def find_toc_pages() -> dict:
    """Locate each contents entry in the rendered PDF (searching forward,
    after the contents page itself) and return {search_key: page_number}."""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return {}
    doc = pdfium.PdfDocument(str(OUT_PDF))
    texts = [" ".join(doc[i].get_textpage().get_text_range().split()) for i in range(len(doc))]
    doc.close()
    # contents page = the page that lists the first and the last entry together
    ci = next((i for i, t in enumerate(texts)
               if "Contents" in t and TOC[1][0] in t and TOC[-1][0] in t), 2)
    found, cur = {}, 0
    for _, key, _ in TOC:
        first = cur if key == "DECLARATION_MARK" else max(cur, ci + 1)
        for i in range(first, len(texts)):
            if key in texts[i]:
                found[key] = i + 1
                cur = i
                break
    return found


def main() -> None:
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    try:                                   # an open PDF viewer locks the file on Windows
        if OUT_PDF.exists():
            OUT_PDF.unlink()
    except PermissionError:
        sys.exit(f"Close the PDF in your viewer first, then run again:\n  {OUT_PDF}")
    browser = find_browser()
    render(browser, None)                  # pass 1: layout
    pages = find_toc_pages()               # read where each section landed
    render(browser, pages)                 # pass 2: contents page with numbers
    print(f"PDF written: {OUT_PDF}")
    for label, key, _ in TOC:
        print(f"  {pages.get(key, '?'):>3}  {label}")


if __name__ == "__main__":
    main()
