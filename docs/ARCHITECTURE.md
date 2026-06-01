# LineScraper Architecture

## Goal

Given an earliest time, for example `2026/06/01 00:00`, collect all LINE community main messages from the current viewport backwards until that time, and collect every thread attached to those main messages.

## Recommended implementation path

1. Offline dataset first
   - Keep screenshots in `example/`.
   - Keep hand-labeled truth in `annotations/ground_truth.json`.
   - Run the parser against screenshots and compare normalized records.
   - Save debug overlays and OCR text per image.

2. Local visual hot path
   - Use screenshots and OpenCV to find stable UI structures.
   - Use color tolerances in HSV/LAB instead of exact RGB equality.
   - Use OCR only on cropped bubble/name/time regions.
   - Use AI vision only as a fallback for uncertain pages.

3. Live automation
   - Manual calibration records:
     - main conversation region
     - thread panel region
     - scroll container height
   - Each crawl loop:
     - screenshot main region
     - detect date/time markers and message bubbles
     - detect green thread buttons
     - click each unvisited thread button
     - crawl thread panel by scrolling exactly one thread container height
     - deduplicate thread messages
     - close or return to main panel
     - scroll main region upward by one container height
     - stop after all visible messages are older than the requested earliest time

4. Durable state
   - SQLite checkpoint stores seen main message IDs, thread IDs, screenshot hashes, scroll positions, and export status.
   - NDJSON files are append-only and can be regenerated from SQLite.

## Components

- `Calibrator`
  - Captures the user-selected rectangles.
  - Samples background, white bubble, gray bubble, green thread icon, and nickname colors.
  - Saves `calibration.json`.

- `ScreenshotEngine`
  - Captures only calibrated regions.
  - Stores screenshot hashes for dedupe and reproducibility.

- `MessageDetector`
  - Finds bubble candidates, author labels, visible time labels, date pills, and thread buttons.
  - Returns structured `DetectedMessage` candidates with bounding boxes.

- `OcrEngine`
  - Runs local OCR on cropped regions.
  - Current prototype uses `tesseract` CLI with `chi_tra+eng`.
  - Future macOS path can add Apple Vision OCR as another provider.

- `ThreadCrawler`
  - Clicks a green thread button.
  - Reads the right-side thread panel.
  - Scrolls by the calibrated thread container height.
  - Stops after no new messages appear for two consecutive scrolls or after reaching the top/bottom boundary.

- `Deduper`
  - Main message ID:
    - `sha1(date|time|author|normalized_text|thread_anchor)`
  - Thread ID:
    - `thr_{date}_{time}_{author}_{sha1(parent_text)[:8]}`
  - Thread message ID:
    - `sha1(thread_id|date|time|author|normalized_text)`

## Data format

Main message record:

```json
{"kind":"main_message","id":"...","date":"2026-06-01","time":"18:32","author":"YY","text":"...","thread_id":"thr_20260601_1832_YY_...","source_image":"0s-1832t-0s.png"}
```

Thread message record:

```json
{"kind":"thread_message","id":"...","thread_id":"thr_20260601_1832_YY_...","date":"2026-06-01","time":"18:36","author":"政大 RY","text":"...","source_image":"0s-1832t-1s.png"}
```

## Date and time rules

- A visible `今天` marker resolves to the run date.
- A visible `5月30日(六)` marker resolves to the matching year inferred from the crawl run.
- Time labels like `下午 6:36` normalize to `18:36`.
- If a bubble has no visible time, inherit nearby group time only when grouping is unambiguous. Otherwise mark `time_inferred=true`.

## Why this architecture

Full AI screen reading is too slow for long LINE communities. The stable parts of LINE's UI are better handled by deterministic image processing. AI should be reserved for low-confidence fallbacks, not every frame.

