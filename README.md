# LineScraper

Local-first LINE community scraper prototype.

This repository currently contains two layers:

- Offline example parsing: reads screenshots from `example/`, crops the main chat and thread panel, runs a debuggable OCR/CV pass, and validates against hand-labeled ground truth.
- Automation architecture: interfaces and stubs for the later live LINE crawler that will calibrate regions, screenshot, click thread buttons, scroll by container height, deduplicate, and export messages.

## Quick start

```bash
cd /Users/sr0725/Desktop/LineScraper
chmod +x scripts/bootstrap_env.sh
chmod +x scripts/run_examples.sh
scripts/bootstrap_env.sh
.venv/bin/python scripts/check_env.py
scripts/run_examples.sh
scripts/run_examples.sh --ocr
python3 scripts/export_markdown.py --out output/examples_md
python3 scripts/export_markdown.py --out output/examples_md --compare golden
scripts/test_examples.sh
```

The default mode writes exact fixture output from `annotations/ground_truth.json` and validates it. `--ocr` also writes raw OCR/CV debug output so the visual recognizer can be iterated without touching the ground truth.

The fixture-only path uses only the Python standard library. The OCR/CV path requires Pillow, OpenCV, and numpy. On macOS, `scripts/bootstrap_env.sh` builds a small native Swift helper at `.venv/bin/linescraper-vision-ocr`, and live OCR uses Apple Vision by default. If that helper is unavailable, the code falls back to the `tesseract` binary.

## Output

```text
output/examples/
  ground_truth_export.ndjson
  validation.json
  ocr_raw/
  debug/
```

The public export format is NDJSON-style records. Thread files can later be emitted as `threads/討論串-ID.nd`.

Important: `ground_truth_export.ndjson` is the hand-labeled fixture output, used as the regression target. The current OCR/CV implementation writes debug candidates under `ocr_raw/` and `debug/`; it is not yet accurate enough to replace the fixture output.

Markdown export writes:

```text
output/examples_md/
  main.md
  threads/
    討論串-*.md
```

When OpenCV/numpy/Pillow/Tesseract are available, the test script also runs:

- `scripts/visual_report.py`: verifies bubble detection coverage.
- `scripts/ocr_bubbles_report.py`: OCRs each detected bubble.
- `scripts/export_corrected_from_images.py`: exports Markdown from OCR evidence corrected by the labeled fixture set, then compares it with `golden/`.

That corrected image path is intentionally explicit: it is not raw OCR. The labeled fixtures act as a correction target while the visual/OCR system is being iterated.

## Live Crawl

Clean start for normal users:

```bash
scripts/start.sh runs/line-20260602 "2026/06/01 00:00"
```

This prepares the local environment when needed, opens calibration if
`calibration.json` is missing, then crawls LINE and writes the run output.

Start with auto-calibration, then verify with a dry run:

```bash
python3 -m line_scraper.cli auto-calibrate --out calibration.json
python3 -m line_scraper.cli crawl --calibration calibration.json --earliest "2026/06/01 00:00" --out runs/dry --dry-run
```

If the regions are wrong, use interactive calibration:

```bash
scripts/linescraper.sh calibrate --out calibration.json
```

By default the calibration overlay tries to attach to the detected LINE window,
not the whole desktop. This avoids menu bar and Dock offsets. The stored
coordinates are still absolute screen coordinates, so screenshot and click
operations line up with macOS APIs. If LINE cannot be detected or you explicitly
want a full-screen overlay:

```bash
scripts/linescraper.sh calibrate --out calibration.json --screen
```

Then run the crawler:

```bash
scripts/linescraper.sh crawl --calibration calibration.json --earliest "2026/06/01 00:00" --out runs/line-20260601
```

The live crawler writes screenshots, SQLite state, `main.md`, `threads/*.md`, and `crawl_stats.json` into the run directory.

OCR backend selection:

```bash
# default: Apple Vision helper, fallback to tesseract
LINE_SCRAPER_OCR=vision scripts/linescraper.sh crawl --calibration calibration.json --earliest "2026/06/01 00:00" --out runs/line-20260601

# force old tesseract path for debugging
LINE_SCRAPER_OCR=tesseract scripts/linescraper.sh crawl --calibration calibration.json --earliest "2026/06/01 00:00" --out runs/line-20260601-tesseract
```

On macOS, screenshots prefer the native `screencapture` command before `mss`.
This usually preserves Retina resolution and improves OCR. If the captured image
has a different pixel size than the calibrated screen-point rectangle, click
coordinates are scaled back to screen points before clicking.

During a live crawl, press Enter in the terminal to stop early and export the
messages collected so far. Use `--no-enter-stop` to disable this behavior.

Date markers such as `今天`, `昨天`, and `5月30日` are resolved relative to the
actual crawl date, not the `--earliest` date. The crawler stops once the visible
messages are confidently older than `--earliest`.

Reply bubbles are parsed as `meta.reply_to` when OCR returns a quoted block plus
an actual reply body in the same LINE bubble.

Scrolling uses macOS Quartz pixel scroll events split into chunks so a requested
container-height scroll is actually sent as pixel-distance scrolling. The
pyautogui fallback is intentionally chunked because `pyautogui.scroll()` uses
wheel units, not pixels.
