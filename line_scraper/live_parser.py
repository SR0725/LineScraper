from __future__ import annotations

import re
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .models import MessageRecord, make_thread_id, normalize_text
from .visual_detection import DetectedBox, detect_main_message_boxes, detect_main_thread_buttons, detect_thread_message_boxes


TIME_RE = re.compile(r"(上午|下午)?\s*(\d{1,2})[:：](\d{2})")
DATE_RE = re.compile(r"(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日?")


@dataclass(frozen=True)
class ThreadTarget:
    button: DetectedBox
    thread_id: str


@dataclass(frozen=True)
class DateMarker:
    y: int
    value: date


@dataclass(frozen=True)
class ParsedScreen:
    messages: list[MessageRecord]
    thread_buttons: list[DetectedBox]
    raw_boxes: list[DetectedBox]
    thread_targets: list[ThreadTarget] | None = None
    screen_dates: list[date] | None = None


def parse_main_screen(
    image_path: Path,
    run_date: date,
    *,
    now: datetime | None = None,
    default_date: date | None = None,
) -> ParsedScreen:
    boxes = detect_main_message_boxes(image_path)
    buttons = detect_main_thread_buttons(image_path)
    screen_dates = detect_screen_dates(image_path, run_date)
    markers: list[DateMarker] = []
    screen_date = max(screen_dates) if screen_dates else (default_date or run_date)
    records: list[MessageRecord] = []
    used_buttons: list[DetectedBox] = []
    targets: list[ThreadTarget] = []
    target_boxes: list[DetectedBox] = []
    for box in boxes:
        text = cleanup_message_text(ocr_box(image_path, box, invert=False))
        if not looks_like_message(text):
            continue
        author = cleanup_single_line(ocr_region_around_main_author(image_path, box))
        time_text = cleanup_single_line(ocr_region_right_of_box(image_path, box))
        msg_time = normalize_time(time_text) or "00:00"
        msg_date, msg_time = adjust_future_datetime(date_for_box(box, markers, screen_date), msg_time, now)
        thread_button = nearest_button_below(buttons, box)
        if thread_button and thread_button not in used_buttons:
            used_buttons.append(thread_button)
        thread_id = make_thread_id(msg_date.isoformat(), msg_time, author or "unknown", text) if thread_button else None
        if thread_button and thread_id:
            targets.append(ThreadTarget(button=thread_button, thread_id=thread_id))
            target_boxes.append(thread_button)
        records.append(
            MessageRecord(
                kind="main_message",
                date=msg_date.isoformat(),
                time=msg_time,
                author=author or "unknown",
                text=text,
                source_image=image_path.name,
                thread_id=thread_id,
                time_inferred=msg_time == "00:00",
            ).to_dict()
        )
    records, targets = align_inferred_dates(records, targets, target_boxes, screen_dates)
    return ParsedScreen(
        messages=records,
        thread_buttons=used_buttons,
        raw_boxes=boxes,
        thread_targets=targets,
        screen_dates=merge_dates([marker.value for marker in markers], screen_dates),
    )


def parse_thread_screen(image_path: Path, run_date: date, thread_id: str, *, now: datetime | None = None) -> ParsedScreen:
    boxes = detect_thread_message_boxes(image_path)
    screen_dates = detect_screen_dates(image_path, run_date)
    markers: list[DateMarker] = []
    screen_date = max(screen_dates) if screen_dates else run_date
    records: list[MessageRecord] = []
    last_author = "unknown"
    for box in boxes:
        text = cleanup_message_text(ocr_box(image_path, box, invert=True))
        if not looks_like_message(text):
            continue
        quote, body = split_reply_quote(text)
        text = body or text
        author = cleanup_single_line(ocr_region_around_thread_author(image_path, box)) or last_author
        if author != "unknown":
            last_author = author
        time_text = cleanup_single_line(ocr_region_right_of_box(image_path, box))
        msg_time = normalize_time(time_text) or "00:00"
        msg_date, msg_time = adjust_future_datetime(date_for_box(box, markers, screen_date), msg_time, now)
        records.append(
            MessageRecord(
                kind="thread_message",
                date=msg_date.isoformat(),
                time=msg_time,
                author=author,
                text=text,
                source_image=image_path.name,
                thread_id=thread_id,
                time_inferred=msg_time == "00:00",
                meta={"reply_to": quote} if quote else {},
            ).to_dict()
        )
    records, _targets = align_inferred_dates(records, [], [], screen_dates)
    return ParsedScreen(
        messages=records,
        thread_buttons=[],
        raw_boxes=boxes,
        thread_targets=[],
        screen_dates=merge_dates([marker.value for marker in markers], screen_dates),
    )


def nearest_button_below(buttons: list[DetectedBox], box: DetectedBox) -> DetectedBox | None:
    candidates = [
        b
        for b in buttons
        if box.x - 20 <= b.x <= box.x + 280 and box.y + box.h - 90 <= b.y <= box.y + box.h + 140
    ]
    return min(candidates, key=lambda b: abs(b.y - (box.y + box.h))) if candidates else None


def align_inferred_dates(
    records: list[dict],
    targets: list[ThreadTarget],
    target_boxes: list[DetectedBox],
    screen_dates: list[date],
) -> tuple[list[dict], list[ThreadTarget]]:
    if screen_dates:
        return records, targets
    confident_dates = [record.get("date") for record in records if not record.get("time_inferred") and record.get("date")]
    if not confident_dates:
        return records, targets
    anchor = max(set(confident_dates), key=confident_dates.count)
    if not anchor:
        return records, targets

    remapped_thread_ids: dict[str, str] = {}
    aligned: list[dict] = []
    for record in records:
        if not record.get("time_inferred") or record.get("date") == anchor:
            aligned.append(record)
            continue
        updated = dict(record)
        old_thread_id = updated.get("thread_id")
        updated["date"] = anchor
        if old_thread_id:
            new_thread_id = make_thread_id(anchor, updated.get("time", "00:00"), updated.get("author", "unknown"), updated.get("text", ""))
            updated["thread_id"] = new_thread_id
            updated["id"] = None
            remapped_thread_ids[old_thread_id] = new_thread_id
        aligned.append(MessageRecord(**updated).to_dict())

    if not remapped_thread_ids:
        return aligned, targets
    remapped_targets = [
        ThreadTarget(button=target.button, thread_id=remapped_thread_ids.get(target.thread_id, target.thread_id))
        for target in targets
    ]
    return aligned, remapped_targets


def ocr_box(image_path: Path, box: DetectedBox, *, invert: bool) -> str:
    return ocr_crop(image_path, box.x, box.y, box.w, box.h, invert=invert, psm=6)


def ocr_region_right_of_box(image_path: Path, box: DetectedBox) -> str:
    x = box.x + box.w
    y = max(0, box.y + box.h - 70)
    # Tesseract is more reliable for tiny LINE time labels; Vision sometimes
    # drops the meridiem character, e.g. "下午 1:05" -> "午1:05".
    return ocr_crop(image_path, x, y, 210, 80, invert=False, psm=7, backend="tesseract")


def ocr_region_around_main_author(image_path: Path, box: DetectedBox) -> str:
    return ocr_crop(image_path, max(0, box.x - 15), max(0, box.y - 70), 260, 70, invert=False, psm=7)


def ocr_region_around_thread_author(image_path: Path, box: DetectedBox) -> str:
    return ocr_crop(image_path, max(0, box.x - 20), max(0, box.y - 80), 330, 75, invert=True, psm=7)


def ocr_crop(image_path: Path, x: int, y: int, w: int, h: int, *, invert: bool, psm: int, backend: str | None = None) -> str:
    from PIL import Image, ImageEnhance, ImageOps

    with Image.open(image_path).convert("RGB") as image:
        width, height = image.size
        crop = image.crop((max(0, x), max(0, y), min(width, x + w), min(height, y + h)))
    selected_backend = (backend or os.environ.get("LINE_SCRAPER_OCR", "vision")).strip().lower()
    if selected_backend != "tesseract" and should_use_vision_ocr():
        text = vision_ocr_image(crop)
        if text.strip():
            return text
    return tesseract_ocr_image(crop, invert=invert, psm=psm)


def tesseract_ocr_image(crop, *, invert: bool, psm: int) -> str:
    from PIL import ImageEnhance, ImageOps

    gray = ImageOps.grayscale(crop)
    if invert:
        gray = ImageOps.invert(gray)
    gray = ImageEnhance.Contrast(gray).enhance(2.2)
    gray = gray.resize((gray.width * 3, gray.height * 3))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmp = Path(f.name)
    try:
        gray.save(tmp)
        proc = subprocess.run(
            ["tesseract", str(tmp), "stdout", "-l", "chi_tra+eng", "--psm", str(psm)],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        return proc.stdout
    finally:
        tmp.unlink(missing_ok=True)


def should_use_vision_ocr() -> bool:
    backend = os.environ.get("LINE_SCRAPER_OCR", "vision").strip().lower()
    if backend in {"tesseract", "tes"}:
        return False
    return vision_ocr_binary() is not None


def vision_ocr_binary() -> str | None:
    configured = os.environ.get("LINE_SCRAPER_VISION_OCR_BIN")
    candidates = []
    if configured:
        candidates.append(configured)
    candidates.append(str(Path(__file__).resolve().parents[1] / ".venv" / "bin" / "linescraper-vision-ocr"))
    found = shutil.which("linescraper-vision-ocr")
    if found:
        candidates.append(found)
    for candidate in candidates:
        if candidate and Path(candidate).exists() and os.access(candidate, os.X_OK):
            return candidate
    return None


def vision_ocr_image(crop) -> str:
    binary = vision_ocr_binary()
    if not binary:
        return ""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmp = Path(f.name)
    try:
        crop.save(tmp)
        proc = subprocess.run(
            [binary, str(tmp), os.environ.get("LINE_SCRAPER_VISION_LEVEL", "accurate")],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=float(os.environ.get("LINE_SCRAPER_VISION_TIMEOUT", "20")),
        )
        if proc.returncode != 0:
            if os.environ.get("LINE_SCRAPER_OCR", "vision").strip().lower() == "vision":
                return ""
            return ""
        return proc.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
    finally:
        tmp.unlink(missing_ok=True)


def cleanup_message_text(text: str) -> str:
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "感謝大家願意加入這個社群" in line or "謝大家願意加入這個社群" in line:
            continue
        if "查看討論" in line or "則訊息" in line:
            continue
        if line.startswith("@") and len(line) < 4:
            continue
        lines.append(cleanup_ocr_prefix(line))
    lines = drop_likely_header_lines(lines)
    return normalize_text("\n".join(lines))


def cleanup_ocr_prefix(line: str) -> str:
    line = re.sub(r"^[說全圖字xoy&|\\)]+\s+(?=(請問|想請問|有人|我想|想問))", "", line)
    line = re.sub(r"^[`'\"“”‘’=_\-—. :|]+", "", line).strip()
    return line


def drop_likely_header_lines(lines: list[str]) -> list[str]:
    cleaned = [line for line in lines if line]
    while len(cleaned) > 1 and is_likely_header_line(cleaned[0], cleaned[1]):
        cleaned.pop(0)
    return cleaned


def is_likely_header_line(line: str, next_line: str) -> bool:
    if len(line) > 24:
        return False
    if len(line) <= 10 and re.search(r"(大學|政大|台大|臺大|北大|清大|中興|輔仁)", next_line):
        return True
    if next_line.startswith(("請問", "想請問", "想問", "有人", "我想")):
        return True
    if re.search(r"(大學|政大|台大|臺大|北大|清大|中興|輔仁|Hedy|Bron|olly|Aubrey)", line):
        return True
    return False


def split_reply_quote(text: str) -> tuple[str | None, str]:
    """Split LINE reply bubbles into quoted text and actual body.

    LINE renders a reply as a single gray bubble with a quoted block at the top,
    often containing the original author plus quoted text, then a separator and
    the actual reply body. OCR gives us this as multiple lines. The robust signal
    is that the final line is the new reply when there are at least three lines.
    """

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 3:
        return None, text
    # Short one-line replies like the screenshot example:
    # 臺大Joly / 上週收到... / 哪個職缺~ / 專案管理AI排程的
    quote = "\n".join(lines[:-1])
    body = lines[-1]
    if len(body) <= 40 and len(quote) >= 6:
        return quote, body
    return None, text


def cleanup_single_line(text: str) -> str:
    cleaned = cleanup_message_text(text)
    if not cleaned:
        return ""
    return cleaned.splitlines()[0].strip(" -|/@®©")


def looks_like_message(text: str) -> bool:
    if len(normalize_text(text)) < 2:
        return False
    compact = normalize_text(text)
    if len(compact) < 6 and re.fullmatch(r"[A-Za-z0-9\s._~|/-]+", compact):
        return False
    reject = ["哈嘍大家好我是熊", "台灣大學生實習交流群", "討論串", "聊天室查看訊息", "感謝大家願意加入這個社群", "謝大家願意加入這個社群"]
    return not any(item in text for item in reject)


def normalize_time(text: str) -> str | None:
    match = TIME_RE.search(text)
    if not match:
        return None
    meridiem, hour_raw, minute_raw = match.groups()
    hour = int(hour_raw)
    minute = int(minute_raw)
    if meridiem == "下午" and hour < 12:
        hour += 12
    if meridiem == "上午" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def date_for_box(box: DetectedBox, markers: list[DateMarker], fallback: date) -> date:
    if not markers:
        return fallback
    before = [marker for marker in markers if marker.y <= box.y + max(8, box.h // 4)]
    if before:
        return before[-1].value
    # When a screenshot starts just above a date pill, messages above that pill
    # are from the previous LINE date group.
    return markers[0].value - timedelta(days=1)


def adjust_future_datetime(msg_date: date, msg_time: str, now: datetime | None) -> tuple[date, str]:
    if not now or msg_time == "00:00":
        return msg_date, msg_time
    try:
        hour, minute = (int(part) for part in msg_time.split(":", 1))
    except ValueError:
        return msg_date, msg_time
    candidate = datetime.combine(msg_date, time(hour, minute))
    if candidate > now + timedelta(hours=2) and hour == 12:
        midnight_candidate = datetime.combine(msg_date, time(0, minute))
        if midnight_candidate <= now + timedelta(hours=2):
            return msg_date, f"00:{minute:02d}"
    if candidate > now + timedelta(hours=2):
        return msg_date - timedelta(days=1), msg_time
    return msg_date, msg_time


def detect_date_markers(image_path: Path, today: date) -> list[DateMarker]:
    from PIL import Image

    with Image.open(image_path) as image:
        width, height = image.size
    # LINE date pills are centered horizontally in both the main chat and the
    # thread panel. Restricting OCR to this strip keeps live crawling fast and
    # avoids random message text containing words like "今天".
    region = (width // 4, 0, width // 2, height)
    markers: list[DateMarker] = []
    for invert in (False, True):
        for word in ocr_words(image_path, invert=invert, psm=6, region=region, scale=2):
            marker_date = parse_date_marker_text(word["text"], today)
            if marker_date:
                markers.append(DateMarker(y=word["y"], value=marker_date))
    markers.sort(key=lambda marker: marker.y)

    deduped: list[DateMarker] = []
    for marker in markers:
        if deduped and abs(deduped[-1].y - marker.y) < 24 and deduped[-1].value == marker.value:
            continue
        deduped.append(marker)
    return deduped


def ocr_words(
    image_path: Path,
    *,
    invert: bool,
    psm: int,
    region: tuple[int, int, int, int] | None = None,
    scale: int = 3,
) -> list[dict[str, int | str]]:
    from PIL import Image, ImageEnhance, ImageOps

    with Image.open(image_path).convert("RGB") as image:
        offset_x = 0
        offset_y = 0
        if region:
            offset_x, offset_y, width, height = region
            image = image.crop((offset_x, offset_y, offset_x + width, offset_y + height))
        gray = ImageOps.grayscale(image)
    if invert:
        gray = ImageOps.invert(gray)
    gray = ImageEnhance.Contrast(gray).enhance(2.2)
    gray = gray.resize((gray.width * scale, gray.height * scale))
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmp = Path(f.name)
    try:
        gray.save(tmp)
        proc = subprocess.run(
            ["tesseract", str(tmp), "stdout", "-l", "chi_tra+eng", "--psm", str(psm), "tsv"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    finally:
        tmp.unlink(missing_ok=True)

    words: list[dict[str, int | str]] = []
    lines = proc.stdout.splitlines()
    if not lines:
        return words
    headers = lines[0].split("\t")
    for line in lines[1:]:
        cols = line.split("\t")
        if len(cols) != len(headers):
            continue
        row = dict(zip(headers, cols))
        text = row.get("text", "").strip()
        if not text:
            continue
        try:
            words.append(
                {
                    "text": text,
                    "x": offset_x + int(row["left"]) // scale,
                    "y": offset_y + int(row["top"]) // scale,
                    "w": int(row["width"]) // scale,
                    "h": int(row["height"]) // scale,
                }
            )
        except (KeyError, ValueError):
            continue
    return words


def detect_screen_date(image_path: Path, today: date) -> date:
    """Detect LINE date markers like 今天, 昨天, or 5月30日 from a screenshot."""

    text = central_date_strip_text(image_path)
    return detect_screen_date_from_text(text, today)


def detect_screen_dates(image_path: Path, today: date) -> list[date]:
    return extract_date_values_from_text(central_date_strip_text(image_path), today)


def central_date_strip_text(image_path: Path) -> str:
    from PIL import Image

    with Image.open(image_path) as image:
        width, height = image.size
    x = max(0, width // 2 - 120)
    return ocr_crop(image_path, x, 0, 240, height, invert=False, psm=6, backend="tesseract")


def merge_dates(*groups: list[date]) -> list[date]:
    values: list[date] = []
    for group in groups:
        for value in group:
            if value not in values:
                values.append(value)
    return values


def parse_date_marker_text(text: str, today: date) -> date | None:
    compact = re.sub(r"\s+", "", text)
    if "昨天" in compact:
        return today - timedelta(days=1)
    if "今天" in compact:
        return today
    match = DATE_RE.search(compact)
    if not match:
        return None
    month = int(match.group("month"))
    day = int(match.group("day"))
    year = today.year
    candidate = date(year, month, day)
    if candidate > today + timedelta(days=7):
        candidate = date(year - 1, month, day)
    return candidate


def extract_date_values_from_text(text: str, today: date) -> list[date]:
    values: list[date] = []
    compact = re.sub(r"\s+", "", text)
    if "昨天" in compact:
        values.append(today - timedelta(days=1))
    if "今天" in compact:
        values.append(today)
    for match in DATE_RE.finditer(compact):
        month = int(match.group("month"))
        day = int(match.group("day"))
        if not (1 <= month <= 12 and 1 <= day <= 31):
            continue
        year = today.year
        candidate = date(year, month, day)
        if candidate > today + timedelta(days=7):
            candidate = date(year - 1, month, day)
        if candidate not in values:
            values.append(candidate)
    return values


def detect_screen_date_from_text(text: str, today: date) -> date:
    return parse_date_marker_text(text, today) or today
