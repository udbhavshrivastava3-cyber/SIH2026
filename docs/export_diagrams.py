#!/usr/bin/env python3
"""
High-Resolution Diagram Exporter
Converts HTML diagrams to PNG with 300 DPI for crisp PDF/PPT output.
"""
import os
import sys
import subprocess
from PIL import Image

DIAG_DIR = os.path.dirname(os.path.abspath(__file__))
HTML_DIR = os.path.join(DIAG_DIR, "html_diagrams")

# Mapping: HTML file -> output PNG name
DIAGRAMS = {
    "working_flowchart.html": "working_flowchart.png",
    "app_workflow.html": "app_workflow.png",
    "architecture.html": "architecture.png",
    "financial_engine.html": "financial_engine.png",
}

# Target dimensions at 300 DPI (standard slide is 10" x 7.5")
# We use extra-large dimensions for clarity when scaled down in slides
TARGET_WIDTH_PX = 3000  # ~10 inches at 300 DPI
DPI = 300

def get_browser_cmd():
    """Find a suitable headless browser."""
    browsers = [
        "chromium",
        "chromium-browser", 
        "google-chrome",
        "google-chrome-stable",
        "chrome",
    ]
    for browser in browsers:
        try:
            result = subprocess.run(
                [browser, "--version"],
                capture_output=True,
                timeout=5
            )
            if result.returncode == 0:
                return browser
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return None

def export_diagram(html_file, png_name):
    """Export a single HTML diagram to high-res PNG."""
    html_path = os.path.join(HTML_DIR, html_file)
    if not os.path.exists(html_path):
        print(f"  Skipping {html_file} (not found)")
        return False
    
    # Build file:// URL
    abs_html = os.path.abspath(html_path)
    url = f"file://{abs_html}"
    
    output_png = os.path.join(DIAG_DIR, png_name)
    
    browser = get_browser_cmd()
    
    if browser is None:
        print(f"  Warning: No headless browser found. Skipping {html_file}")
        return False
    
    # Use --screenshot with high resolution
    # --window-size sets the viewport, --force-device-scale-factor increases resolution
    scale_factor = 3  # 3x for ~3000px width
    
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--window-size=1000,750",
        "--force-device-scale-factor=3",
        "--screenshot=" + output_png,
        url
    ]
    
    print(f"  Exporting {html_file} -> {png_name} (3x scale)...")
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            timeout=60,
            cwd=DIAG_DIR
        )
        
        if result.returncode != 0:
            print(f"    Error: {result.stderr.decode()[:200]}")
            return False
        
        if os.path.exists(output_png):
            # Verify and set DPI metadata
            img = Image.open(output_png)
            img.save(output_png, dpi=(DPI, DPI), optimize=True, quality=95)
            print(f"    ✓ {png_name}: {img.size} @ {DPI} DPI")
            return True
        return False
        
    except subprocess.TimeoutExpired:
        print(f"    Timeout exporting {html_file}")
        return False
    except Exception as e:
        print(f"    Error: {e}")
        return False

def main():
    print("=" * 60)
    print("High-Resolution Diagram Exporter (300 DPI)")
    print("=" * 60)
    print()
    
    browser = get_browser_cmd()
    if browser is None:
        print("ERROR: No headless browser (Chrome/Chromium) found.")
        print("Please install Google Chrome or Chromium to export diagrams.")
        sys.exit(1)
    
    print(f"Using browser: {browser}")
    print()
    
    # Export each diagram
    for html_file, png_name in DIAGRAMS.items():
        export_diagram(html_file, png_name)
    
    # Also check existing PNGs and ensure they have 300 DPI
    print()
    print("Updating DPI metadata on existing PNGs...")
    existing_pngs = [
        "dashboard_new.png",
        "Untitled design.png",
        "utitled.jpeg",
    ]
    
    for png_name in existing_pngs:
        png_path = os.path.join(DIAG_DIR, png_name)
        if os.path.exists(png_path):
            try:
                img = Image.open(png_path)
                # Convert JPEG to PNG if needed
                if png_name.endswith('.jpeg'):
                    png_path_png = png_path.replace('.jpeg', '.png')
                    img = img.convert('RGB')
                    img.save(png_path_png, dpi=(DPI, DPI), quality=95)
                    print(f"  ✓ Converted {png_name} -> PNG @ {DPI} DPI, size: {img.size}")
                else:
                    img.save(png_path, dpi=(DPI, DPI), optimize=True, quality=95)
                    print(f"  ✓ {png_name}: {img.size} @ {DPI} DPI")
            except Exception as e:
                print(f"  ✗ {png_name}: {e}")
    
    print()
    print("Done!")

if __name__ == "__main__":
    main()
