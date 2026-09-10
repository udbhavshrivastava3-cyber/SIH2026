"""Render the HTML/CSS diagrams to high-resolution PNGs using headless Chrome.

Produces 2x-resolution PNGs in docs/diagrams/:
    architecture.png        3000 x 2100
    app_workflow.png        3000 x 2300
    advisor_flow.png        3000 x 2600
    financial_engine.png    3000 x 2200
    working_flowchart.png   2480 x 3508   (exactly A4 @ 300 dpi - SIH PDF ready)

Requirements: Google Chrome installed at the default Windows path.

Run:  python docs/render_diagrams.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HTML_DIR = HERE / "html_diagrams"
OUT_DIR = HERE / "diagrams"

CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path("/usr/bin/google-chrome"),
    Path("/usr/bin/chromium-browser"),
]

# (output name, html file, css width, css height)
SPECS = [
    ("architecture", "architecture.html", 1500, 1050),
    ("app_workflow", "app_workflow.html", 1500, 1150),
    ("advisor_flow", "advisor_flow.html", 1500, 1300),
    ("financial_engine", "financial_engine.html", 1500, 1100),
    ("working_flowchart", "working_flowchart.html", 1240, 1754),
]


def find_chrome() -> Path:
    for p in CHROME_CANDIDATES:
        if p.exists():
            return p
    found = shutil.which("chrome") or shutil.which("chromium") or shutil.which("google-chrome")
    if found:
        return Path(found)
    sys.exit("Chrome not found. Install Google Chrome or edit CHROME_CANDIDATES in render_diagrams.py")


def main() -> None:
    chrome = find_chrome()
    OUT_DIR.mkdir(exist_ok=True)
    for name, html, w, h in SPECS:
        url = (HTML_DIR / html).resolve().as_uri()
        out = str((OUT_DIR / f"{name}.png").resolve())
        cmd = [
            str(chrome), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={w},{h}",
            f"--screenshot={out}",
            url,
        ]
        print(f"rendering {html} -> {name}.png ({w}x{h} @2x)")
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode != 0 or not Path(out).exists():
            print("  FAILED:", (r.stderr or r.stdout)[-400:])
            sys.exit(1)
        print(f"  ok  ({Path(out).stat().st_size // 1024} KB)")
    print("\nAll diagrams rendered to docs/diagrams/")


if __name__ == "__main__":
    main()