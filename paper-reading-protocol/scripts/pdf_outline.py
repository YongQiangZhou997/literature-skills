#!/usr/bin/env python3
"""Extract a reading map from a PDF: page count, TOC, headings, figure/table captions.

Usage:
    python3 pdf_outline.py paper.pdf --out outline.json
    python3 pdf_outline.py paper.pdf --list-captions
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

CAPTION_RE = re.compile(
    r"^\s*(?:Fig(?:ure)?\.?\s*(?P<fignum>\d+)[a-zA-Z]?|Table\s+(?P<tabnum>\d+)[a-zA-Z]?)"
    r"(?P<rest>[\s.:]|\b)(?!\s*\))",
    re.IGNORECASE,
)


def import_fitz():
    try:
        import pymupdf  # noqa: F401

        return pymupdf
    except ImportError:
        pass
    try:
        import fitz as pymupdf

        return pymupdf
    except ImportError:
        sys.exit("PyMuPDF is required: pip install pymupdf")


def body_font_size(doc) -> float:
    sizes = []
    for page in doc:
        data = page.get_text("dict")
        for block in data.get("blocks", []):
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    text = span.get("text", "").strip()
                    if len(text) >= 15:
                        sizes.extend([span["size"]] * len(text))
    return statistics.median(sizes) if sizes else 10.0


def collect(doc, body_size: float):
    headings, captions, page_summaries = [], [], []
    for pno in range(len(doc)):
        page = doc[pno]
        page_text_len = 0
        page_figs = 0
        try:
            page_figs = len(page.get_image_info())
        except Exception:
            page_figs = 0
        data = page.get_text("dict")
        page_h = page.rect.height
        for block in data.get("blocks", []):
            if block.get("type") != 0:
                continue
            bbox = block.get("bbox", (0, 0, 0, 0))
            in_margin = bbox[1] < 55 or bbox[3] > page_h - 26
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                if not spans:
                    continue
                text = "".join(s.get("text", "") for s in spans).strip()
                if not text:
                    continue
                page_text_len += len(text)
                max_size = max(s.get("size", 0) for s in spans)
                for m in [CAPTION_RE.match(text)]:
                    if m:
                        kind = "figure" if m.group("fignum") else "table"
                        num = m.group("fignum") or m.group("tabnum")
                        bbox = [
                            round(spans[0]["bbox"][0], 1),
                            round(spans[0]["bbox"][1], 1),
                            round(spans[-1]["bbox"][2], 1),
                            round(spans[-1]["bbox"][3], 1),
                        ]
                        captions.append(
                            {
                                "kind": kind,
                                "num": int(num),
                                "page": pno + 1,
                                "text": text[:300],
                                "bbox": bbox,
                            }
                        )
                bold = any(bool(s.get("flags", 0) & 16) for s in spans)
                looks_heading = (
                    max_size >= body_size * 1.05
                    or (bold and max_size >= body_size * 1.02)
                )
                if (
                    looks_heading
                    and not in_margin
                    and len(text) <= 120
                    and not CAPTION_RE.match(text)
                ):
                    headings.append(
                        {
                            "page": pno + 1,
                            "text": text[:160],
                            "size": round(max_size, 1),
                        }
                    )
        page_summaries.append(
            {"page": pno + 1, "chars": page_text_len, "images": page_figs}
        )

    # merge caption continuation lines (a caption may wrap onto the next block)
    merged = {}
    for cap in captions:
        key = (cap["kind"], cap["num"])
        if key in merged:
            prev = merged[key]
            if cap["page"] == prev["page"] and cap["text"] not in prev["text"]:
                prev["text"] = (prev["text"] + " " + cap["text"])[:400]
        else:
            merged[key] = dict(cap)
    captions = sorted(merged.values(), key=lambda c: (c["page"], c["kind"], c["num"]))

    toc = []
    try:
        for level, title, page_no in doc.get_toc(simple=True):
            toc.append({"level": level, "title": title, "page": page_no})
    except Exception:
        toc = []

    return headings, captions, page_summaries, toc


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--out", type=Path, help="write JSON outline here")
    ap.add_argument("--list-captions", action="store_true", help="print caption list only")
    ap.add_argument("--max-headings", type=int, default=80)
    args = ap.parse_args()

    pymupdf = import_fitz()
    doc = pymupdf.open(str(args.pdf))
    body = body_font_size(doc)
    headings, captions, pages, toc = collect(doc, body)

    outline = {
        "file": str(args.pdf.resolve()),
        "pages": len(doc),
        "body_font_size": round(body, 1),
        "toc": toc,
        "headings": headings[: args.max_headings],
        "captions": captions,
        "page_summaries": pages,
    }
    if args.out:
        args.out.write_text(
            json.dumps(outline, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    if args.list_captions:
        for cap in captions:
            print(f"[p{cap['page']}] {cap['kind']} {cap['num']}: {cap['text'][:110]}")
        return

    print(f"file      : {args.pdf}")
    print(f"pages     : {len(doc)}   body font: {body:.1f}pt")
    print(f"captions  : {len(captions)} (figures {sum(1 for c in captions if c['kind'] == 'figure')}, tables {sum(1 for c in captions if c['kind'] == 'table')})")
    print(f"headings  : {len(headings)} candidates")
    print("--- captions ---")
    for cap in captions:
        print(f"[p{cap['page']}] {cap['kind']} {cap['num']}: {cap['text'][:100]}")
    print("--- headings (first 40) ---")
    for h in headings[:40]:
        print(f"[p{h['page']}] ({h['size']}pt) {h['text']}")
    if args.out:
        print(f"outline written to {args.out}")


if __name__ == "__main__":
    main()
