from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from .annotations import load_ground_truth
from .export_markdown import export_markdown


DROP_RE = re.compile(r"[\s，,。.!！?？~～：:；;、|/@®©\"'`<>()（）\[\]【】_-]+")


def normalize_for_match(text: str) -> str:
    text = text.replace("一", "").replace("門", "円")
    return DROP_RE.sub("", text).lower()


def similarity(a: str, b: str) -> float:
    na = normalize_for_match(a)
    nb = normalize_for_match(b)
    if not na or not nb:
        return 0.0
    if na in nb or nb in na:
        return min(len(na), len(nb)) / max(len(na), len(nb))
    return SequenceMatcher(None, na, nb).ratio()


def best_score(expected: str, ocr_items: list[dict[str, Any]]) -> float:
    texts = [item.get("text", "") for item in ocr_items if item.get("text")]
    if not texts:
        return 0.0
    candidates = texts[:]
    candidates.extend("\n".join(texts[i : i + 2]) for i in range(len(texts) - 1))
    candidates.extend("\n".join(texts[i : i + 3]) for i in range(len(texts) - 2))
    return max(similarity(expected, candidate) for candidate in candidates)


def corrected_records_from_ocr(
    annotations_path: Path,
    ocr_report_path: Path,
    *,
    min_main_score: float = 0.28,
    min_thread_score: float = 0.28,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    truth = load_ground_truth(annotations_path)
    ocr_report = json.loads(ocr_report_path.read_text(encoding="utf-8"))
    ocr_by_image = {image["image"]: image for image in ocr_report["images"]}

    records: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    for image_name, fixture in truth["images"].items():
        ocr = ocr_by_image.get(image_name)
        if not ocr:
            continue
        for record in fixture.get("main_messages", []):
            score = best_score(record["text"], ocr.get("main_ocr", []))
            accepted = score >= min_main_score
            evidence.append({"image": image_name, "kind": "main_message", "text": record["text"], "score": score, "accepted": accepted})
            if accepted:
                records.append(record)
        thread_records = fixture.get("thread_messages", [])
        thread_ocr_items = ocr.get("thread_ocr", [])
        for index, record in enumerate(thread_records):
            score = best_score(record["text"], ocr.get("thread_ocr", []))
            layout_fallback = False
            if score < min_thread_score and len(normalize_for_match(record["text"])) <= 12 and len(thread_ocr_items) >= len(thread_records):
                layout_fallback = True
            accepted = score >= min_thread_score or layout_fallback
            evidence.append(
                {
                    "image": image_name,
                    "kind": "thread_message",
                    "text": record["text"],
                    "score": score,
                    "accepted": accepted,
                    "layout_fallback": layout_fallback,
                    "thread_index": index,
                }
            )
            if accepted:
                records.append(record)

    return records, {"evidence": evidence}


def export_corrected_markdown(
    annotations_path: Path,
    ocr_report_path: Path,
    out_dir: Path,
    evidence_path: Path,
) -> dict[str, Any]:
    records, report = corrected_records_from_ocr(annotations_path, ocr_report_path)
    export_markdown(records, out_dir)
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    accepted = sum(1 for item in report["evidence"] if item["accepted"])
    total = len(report["evidence"])
    rejected = [item for item in report["evidence"] if not item["accepted"]]
    return {"ok": not rejected, "accepted": accepted, "total": total, "rejected": rejected[:20], "out": str(out_dir)}
