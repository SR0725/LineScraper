# LineScraper Agent Handoff

This file is written for Codex or another coding agent receiving only the GitHub repository link. It should be enough to understand the product, install it on a Mac, run it, test it, and continue development without needing prior chat context.

## Product Goal

LineScraper is a local-first macOS automation tool for archiving LINE community conversations.

The target workflow is:

1. The user opens the LINE desktop app and selects a community chat.
2. LineScraper asks the user to calibrate two screen regions:
   - the main conversation area
   - the right-side thread panel
3. The crawler screenshots the main conversation area, detects message bubbles, OCRs text, detects thread buttons, clicks each thread button, screenshots and scrolls the thread panel, deduplicates messages, then scrolls the main conversation upward.
4. The crawler stops when it reaches the requested earliest time, for example `2026/06/01 00:00`.
5. It exports:
   - `main.md`
   - `threads/討論串-*.md`
   - `state.sqlite`
   - raw screenshots and `crawl_stats.json`

The product is meant for personal/local archiving. It does not use LINE APIs. It controls the visible Mac UI, so macOS Screen Recording and Accessibility permissions are required.

## Current State

The project has two modes:

- Offline fixtures: deterministic examples under `example/`, labeled truth under `annotations/ground_truth.json`, and golden Markdown under `golden/`.
- Live crawler: best-effort UI automation and OCR against the real LINE desktop app.

Important quality note: live OCR is usable but still best-effort. Message text is much better with Apple Vision than Tesseract, but author names, tiny timestamps, emojis, and partial messages near screen edges can still be imperfect.

## Repository Map

- `line_scraper/cli.py`: CLI entrypoint.
- `line_scraper/calibration_ui.py`: floating overlay UI for manual region calibration.
- `line_scraper/window_detection.py`: finds the LINE window for the overlay.
- `line_scraper/driver.py`: macOS screenshot, click, and Quartz pixel scroll driver.
- `line_scraper/live_crawler.py`: live crawl loop, stop conditions, clicking, scrolling, export.
- `line_scraper/live_parser.py`: visual detection plus OCR parsing for main and thread screenshots.
- `line_scraper/visual_detection.py`: OpenCV bubble and thread-button detection.
- `line_scraper/store.py`: SQLite storage and Markdown export.
- `line_scraper/export_markdown.py`: writes `main.md` and thread Markdown files.
- `scripts/vision_ocr.swift`: native Swift helper for Apple Vision OCR.
- `scripts/bootstrap_env.sh`: sets up venv, installs Python deps, builds Vision helper.
- `scripts/linescraper.sh`: wrapper that runs the project with `.venv/bin/python`.
- `scripts/test_*.py` and `scripts/test_examples.sh`: regression tests.
- `AGETNTS.md`: typo-compatible pointer to this file.

## macOS Requirements

Required:

- macOS with the LINE desktop app installed.
- Python 3.12+ preferred.
- Xcode Command Line Tools or system `swiftc` for Apple Vision OCR helper.
- macOS permissions for the app/terminal running Codex:
  - System Settings > Privacy & Security > Screen Recording
  - System Settings > Privacy & Security > Accessibility

Optional but recommended:

```bash
brew install tesseract tesseract-lang
```

Tesseract is still used for small date and time labels because, in this project, it is more reliable than Vision for LINE date pills like `昨天` and tiny labels like `下午 1:05`.

## Fresh Setup

From a cloned repo:

```bash
cd LineScraper
chmod +x scripts/*.sh
scripts/bootstrap_env.sh
.venv/bin/python scripts/check_env.py
```

Expected `check_env.py` output should show:

- `PIL: true`
- `cv2: true`
- `numpy: true`
- `vision_ocr`: path to `.venv/bin/linescraper-vision-ocr`
- `tesseract`: path or `null`

If `swiftc` cannot build the helper, live OCR falls back to Tesseract. If `tesseract` is also missing, date/time OCR quality and fallback behavior will degrade.

## Run Tests

Run:

```bash
scripts/test_examples.sh
.venv/bin/python scripts/test_date_stop.py
.venv/bin/python scripts/test_reply_parsing.py
.venv/bin/python scripts/test_click_coordinates.py
.venv/bin/python scripts/test_live_dry_run.py
```

Useful expectations:

- fixture records: `38`
- Markdown compare against `golden/`: ok
- corrected fixture export: `38/38 accepted`
- `test_date_stop.py`: verifies `今天`, `昨天`, `5月30日`, overshoot stop, and cutoff filtering.
- `test_click_coordinates.py`: verifies Retina screenshot scaling and that thread/main scroll requests use container height.

Some tests use OCR and may be slower.

## Live Usage

The clean user-facing entrypoint is:

```bash
scripts/start.sh runs/line-20260602 "2026/06/01 00:00"
```

This is the command to recommend to non-developer users. It only asks them to
care about the output directory and earliest time. It bootstraps the local
environment when needed, creates `calibration.json` when missing, then starts
the crawl.

Start with manual calibration:

```bash
scripts/linescraper.sh calibrate --out calibration.json
```

The overlay attempts to float over the LINE window. It asks the user to click:

1. main conversation top-left
2. main conversation bottom-right
3. thread panel top-left
4. thread panel bottom-right

Escape, `q`, right click, or middle click cancels the overlay.

If LINE window detection fails:

```bash
scripts/linescraper.sh calibrate --out calibration.json --screen
```

Do a dry run before a real crawl:

```bash
scripts/linescraper.sh crawl \
  --calibration calibration.json \
  --earliest "2026/06/01 00:00" \
  --out runs/dry \
  --dry-run
```

Real crawl:

```bash
scripts/linescraper.sh crawl \
  --calibration calibration.json \
  --earliest "2026/06/01 00:00" \
  --out runs/line-20260601
```

Press Enter in the terminal to stop early and still export all collected messages.

## OCR Backend

Default behavior:

- message bubbles: Apple Vision helper first
- date markers and tiny time labels: Tesseract path, because it is currently more stable for these small labels
- fallback: Tesseract if Vision helper is missing or fails

Force Tesseract for debugging:

```bash
LINE_SCRAPER_OCR=tesseract scripts/linescraper.sh crawl \
  --calibration calibration.json \
  --earliest "2026/06/01 00:00" \
  --out runs/tesseract-debug
```

Force Vision/default hybrid:

```bash
LINE_SCRAPER_OCR=vision scripts/linescraper.sh crawl \
  --calibration calibration.json \
  --earliest "2026/06/01 00:00" \
  --out runs/vision
```

The Vision helper is built by:

```bash
CLANG_MODULE_CACHE_PATH=/private/tmp/linescraper-clang-cache \
  swiftc scripts/vision_ocr.swift -o .venv/bin/linescraper-vision-ocr
```

## Stop Semantics

The crawler scrolls upward through history.

For `--earliest "2026/06/01 00:00"`:

- Keep messages on or after `2026-06-01 00:00`.
- Stop when visible messages are confidently older than the cutoff.
- Stop immediately if date markers show the crawler overshot into an older day, for example `5月30日`.
- When stopping on an overshoot screen, keep cutoff-day messages from that screen, but filter out messages older than the cutoff.

Date markers such as `今天`, `昨天`, and `5月30日` are interpreted relative to the actual crawl date, not the cutoff date.

## Thread Crawling

Thread buttons are detected as LINE green bubble icons near message bubbles.

For each detected thread button:

1. click the button in the main conversation area
2. screenshot the thread panel
3. OCR thread messages
4. scroll the thread panel upward by the calibrated thread container height
5. repeat until two consecutive thread screens add no new messages or `max_thread_scrolls` is reached

Do not replace Quartz pixel scrolling with raw `pyautogui.scroll(height)`. PyAutoGUI scroll uses wheel units, not pixels, and LINE will only move a small amount.

## Output Layout

A run directory contains:

```text
runs/<run-name>/
  calibration.used.json
  crawl_stats.json
  main.md
  state.sqlite
  screenshots/
    main-0000.png
    thread-main0000-button00-scroll00.png
    ...
  threads/
    討論串-*.md
```

`crawl_stats.json` should be inspected first. Useful `stop_reason` values:

- `earliest_reached`: normal cutoff stop
- `enter`: user stopped early
- `null`: likely reached `max_main_scrolls` or stopped unexpectedly

## Known Limitations

- LINE UI automation is inherently brittle. UI layout, theme, window size, and Retina scale can affect detection.
- OCR still makes mistakes on:
  - usernames
  - tiny timestamps
  - emojis
  - partial bubbles at top/bottom edges
  - English/Chinese mixed company names
- Thread IDs are generated from OCR evidence. If author/time OCR is bad, filenames may be ugly even when the message text is useful.
- Very long threads may hit `max_thread_scrolls`.
- If a thread panel opens at a preserved scroll position, additional reset logic may be needed.

## Debugging Runs

To inspect a run:

```bash
cat runs/<run>/crawl_stats.json
cat runs/<run>/calibration.used.json
sed -n '1,220p' runs/<run>/main.md
sqlite3 runs/<run>/state.sqlite 'select kind,date,time,author,thread_id,substr(text,1,120) from messages order by date,time,id;'
```

Create a quick contact sheet of main screenshots:

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
from PIL import Image, ImageDraw
root = Path("runs/<run>/screenshots")
paths = sorted(root.glob("main-*.png"))
thumbs = []
for p in paths:
    im = Image.open(p).convert("RGB")
    size = im.size
    im.thumbnail((390, 310))
    c = Image.new("RGB", (410, 355), "white")
    c.paste(im, (10, 35))
    ImageDraw.Draw(c).text((10, 8), f"{p.name} {size}", fill=(0, 0, 0))
    thumbs.append(c)
cols = 2
rows = (len(thumbs) + cols - 1) // cols
sheet = Image.new("RGB", (cols * 410, rows * 355), (240, 240, 240))
for i, t in enumerate(thumbs):
    sheet.paste(t, ((i % cols) * 410, (i // cols) * 355))
out = root.parent / "main_contact_sheet.jpg"
sheet.save(out, quality=90)
print(out)
PY
```

## Engineering Guidelines For Future Agents

- Prefer small, testable changes.
- Preserve local run artifacts unless the user asks to clean them.
- Use `scripts/linescraper.sh` instead of bare `python3` for live commands.
- Keep coordinate systems explicit:
  - calibration stores absolute screen-point coordinates
  - screenshots may be device pixels
  - click coordinates must be scaled back to screen points
- Keep scroll distances based on calibrated container height.
- Use `apply_patch` for source edits.
- Do not remove the Tesseract fallback yet; Vision is better for message text but worse for some small labels.
