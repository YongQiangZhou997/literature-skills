#!/usr/bin/env python3
"""Crop figures out of a PDF using their captions.

Examples:
    python3 extract_figures.py paper.pdf --outdir figures --all
    python3 extract_figures.py paper.pdf --outdir figures --caption "Fig. 1"
    python3 extract_figures.py paper.pdf --outdir figures --page 7

Strategy: locate caption lines ("Fig. 1", "Figure 2", "Table 3"), collect graphics
directly above the caption, absorb short text labels inside/next to that region, then
render at 300 dpi, trim white borders and fix rotated (landscape-on-portrait) figures.
A manifest.json records page, bbox, rotation and method so every crop can be audited.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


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


def import_pil():
    try:
        from PIL import Image

        return Image
    except ImportError:
        return None


CAPTION_RE = re.compile(
    r"^\s*(?:Fig(?:ure)?\.?\s*(?P<fignum>\d+)[a-zA-Z]?|Table\s+(?P<tabnum>\d+)[a-zA-Z]?)(?P<rest>[\s.:]|\b)(?!\s*\))",
    re.IGNORECASE,
)


def _block_last_line(block):
    for line in reversed(block.get("lines", [])):
        text = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
        if text:
            return text
    return ""


def _caption_span(block, blocks, pymupdf):
    """Caption paragraph may flow across columns; extend the box along the same y band."""
    span = pymupdf.Rect(block["bbox"])
    last = _block_last_line(block)
    if not last or last[-1] in ".!?)]":
        return span
    for other in blocks:
        if other is block or other.get("type") != 0:
            continue
        r = pymupdf.Rect(other["bbox"])
        if abs(r.y0 - span.y0) <= 6 and r.x0 >= span.x1 - 4 and r.x1 > span.x1:
            span |= r
    return span


def caption_lines(page):
    """Yield (kind, num, text, bbox, dir, span) for caption-looking lines."""
    pymupdf = import_fitz()
    data = page.get_text("dict")
    blocks = data.get("blocks", [])
    for block in blocks:
        if block.get("type") != 0:
            continue
        # only the first line of a paragraph can be a caption; body references
        # such as "Fig. 3a, ..." mid-paragraph must not be treated as captions
        for line in block.get("lines", [])[:1]:
            spans = line.get("spans", [])
            if not spans:
                continue
            text = "".join(s.get("text", "") for s in spans).strip()
            m = CAPTION_RE.match(text)
            if not m:
                continue
            rest = text[m.end():].lstrip()
            if rest and not (rest[0].isupper() or rest[0] in '|("([<'):
                continue
            x0, y0, x1, y1 = (
                spans[0]["bbox"][0],
                spans[0]["bbox"][1],
                spans[-1]["bbox"][2],
                spans[-1]["bbox"][3],
            )
            # rotated text yields reversed coordinates; normalize the box
            bbox = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            kind = "figure" if m.group("fignum") else "table"
            num = int(m.group("fignum") or m.group("tabnum"))
            span = _caption_span(block, blocks, pymupdf)
            yield kind, num, text, bbox, tuple(line.get("dir", (1, 0))), span


def graphics_rects(page, pymupdf):
    rects = []
    page_area = page.rect.get_area()
    try:
        for info in page.get_image_info():
            r = pymupdf.Rect(info["bbox"])
            if r.width > 15 and r.height > 15 and r.get_area() > 0.0005 * page_area:
                rects.append(r)
    except Exception:
        pass
    try:
        for d in page.get_drawings():
            r = pymupdf.Rect(d["rect"])
            # glyphs converted to vector paths are tiny; keep them so labels survive
            if r.width >= 2 and r.height >= 2:
                rects.append(r)
    except Exception:
        pass
    return rects


def overlap(a0, a1, b0, b1) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def expand_with_labels(page, clip, pymupdf, max_dist=18.0, max_h=40.0):
    """Absorb short text labels (legends, axis names) that sit at the figure edge."""
    try:
        blocks = page.get_text("dict").get("blocks", [])
    except Exception:
        return clip
    grown = clip
    for block in blocks:
        if block.get("type") != 0:
            continue
        r = pymupdf.Rect(block["bbox"])
        if r.height > max_h or r.width > clip.width + 40:
            continue
        if overlap(r.y0, r.y1, clip.y0, clip.y1) <= 0:
            continue
        if r.x1 < clip.x0 - max_dist or r.x0 > clip.x1 + max_dist:
            continue
        grown = grown | r
    return grown


def crop_for_caption(page, cap_rect, rects, pymupdf, gap, margin, direction=(1.0, 0.0), xrect=None):
    xrect = xrect or cap_rect
    if abs(direction[0]) < 0.7:
        # rotated figure: caption runs vertically, figure sits before it horizontally
        side_left = direction[1] < 0
        picked = []
        for r in rects:
            if overlap(r.y0, r.y1, cap_rect.y0, cap_rect.y1) <= 0.2 * min(r.height, cap_rect.height):
                continue
            dist = (cap_rect.x0 - r.x1) if side_left else (r.x0 - cap_rect.x1)
            if -2.0 <= dist <= gap:
                picked.append(r)
        if picked:
            union = pymupdf.Rect()
            for r in picked:
                union |= r
            union = expand_with_labels(page, union, pymupdf)
            clip = (pymupdf.Rect(union.x0 - margin, union.y0 - margin, union.x1 + margin, union.y1 + margin)) & page.rect
            if clip.width >= 40 and clip.height >= 60:
                return clip, "graphics-vertical"
        return None, "no-region"

    candidates = []
    for r in rects:
        if r.y1 > cap_rect.y0 + 2:
            continue
        if overlap(r.x0, r.x1, xrect.x0, xrect.x1) < min(r.width, xrect.width) * 0.20:
            continue
        if cap_rect.y0 - r.y1 > gap:
            continue
        candidates.append(r)
    if candidates:
        union = pymupdf.Rect()
        for r in candidates:
            union |= r
        # grow upward through vertically adjacent graphics so tall, full-page
        # figures are not truncated by the caption-distance limit
        for _ in range(8):
            grown = False
            for r in rects:
                if r.y1 <= union.y0 + 25 and r.y0 < union.y0 and overlap(r.x0, r.x1, xrect.x0, xrect.x1) > 0:
                    union |= r
                    grown = True
            if not grown:
                break
        union = expand_with_labels(page, union, pymupdf)
        clip = pymupdf.Rect(union.x0 - margin, union.y0 - margin, union.x1 + margin, union.y1 + margin)
        clip = clip & page.rect
        if clip.height >= 40 and clip.width >= 60:
            return clip, "graphics"

    # fallback: the text column directly above the caption
    text_blocks = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") != 0:
            continue
        b = pymupdf.Rect(block["bbox"])
        if b.y1 <= cap_rect.y0 - 1 and overlap(b.x0, b.x1, xrect.x0, xrect.x1) > 0.2 * xrect.width:
            text_blocks.append(b)
    y0 = max((b.y1 for b in text_blocks), default=page.rect.y0 + 36.0)
    clip = pymupdf.Rect(xrect.x0 - 12, y0 + 1, xrect.x1 + 12, cap_rect.y0 - 2) & page.rect
    if clip.height >= 40 and clip.width >= 40:
        return clip, "above-text"
    return None, "no-region"


def render(page, clip, out_path: Path, dpi: int):
    pix = page.get_pixmap(clip=clip, dpi=dpi, alpha=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(out_path))
    return out_path


def postprocess(path: Path, rotate: int, Image):
    """Trim white borders and rotate; keeps the original if PIL is unavailable."""
    if Image is None:
        return "no-pil" if rotate else "none"
    im = Image.open(path).convert("RGB")
    if rotate % 360:
        im = im.rotate(rotate, expand=True)
    w, h = im.size
    px = im.load()
    step = max(1, min(w, h) // 800)

    def row_white(y):
        return all(min(px[x, y]) >= 250 for x in range(0, w, step))

    def col_white(x):
        return all(min(px[x, y]) >= 250 for y in range(0, h, step))

    top, bottom = 0, h - 1
    while top < bottom and row_white(top):
        top += 1
    while bottom > top and row_white(bottom):
        bottom -= 1
    left, right = 0, w - 1
    while left < right and col_white(left):
        left += 1
    while right > left and col_white(right):
        right -= 1
    if right - left > 40 and bottom - top > 40:
        im = im.crop((max(0, left - 3), max(0, top - 3), min(w, right + 4), min(h, bottom + 4)))
    im.save(path)
    return "trimmed"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--outdir", type=Path, default=Path("figures"))
    ap.add_argument("--caption", action="append", default=[], help="e.g. 'Fig. 1'")
    ap.add_argument("--all", action="store_true", help="every caption of the selected kind")
    ap.add_argument("--kind", choices=["figure", "table", "both"], default="figure")
    ap.add_argument("--page", type=int, help="render a whole page instead of cropping")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--gap", type=float, default=240.0)
    ap.add_argument("--margin", type=float, default=8.0)
    ap.add_argument("--clip", help="force crop rect x0,y0,x1,y1 in PDF points")
    ap.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=None,
                    help="force rotation of the output image")
    ap.add_argument("--no-trim", action="store_true")
    ap.add_argument("--prefix", default="")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    pymupdf = import_fitz()
    Image = import_pil()
    doc = pymupdf.open(str(args.pdf))
    args.outdir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.outdir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else []

    if args.page is not None:
        pno = args.page - 1
        if not 0 <= pno < len(doc):
            raise SystemExit(f"page {args.page} out of range (1..{len(doc)})")
        page = doc[pno]
        out = render(page, page.rect, args.outdir / f"{args.prefix}page{pno + 1}.png", args.dpi)
        print(f"page {pno + 1} -> {out}")
        return

    wanted = {re.search(r"(\d+)", c).group(1) for c in args.caption} if args.caption else None
    found = []
    for pno in range(len(doc)):
        page = doc[pno]
        for kind, num, text, bbox, direction, block_bbox in caption_lines(page):
            if args.kind != "both" and kind != args.kind:
                continue
            if wanted is not None and str(num) not in wanted:
                continue
            if args.list:
                print(f"[p{pno + 1}] {kind} {num}: {text[:110]}")
                continue
            found.append((pno, page, kind, num, text, bbox, direction, pymupdf.Rect(bbox), pymupdf.Rect(block_bbox)))

    if args.list:
        return
    if not found:
        raise SystemExit(f"no captions matched — try --list to inspect")

    # a figure number may be referenced on later pages; keep the first (caption) hit
    seen, unique = set(), []
    for item in found:
        key = (item[2], item[3])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    found = unique

    cache = {}
    for pno, page, kind, num, text, bbox, direction, cap_rect, block_rect in found:
        cache.setdefault(pno, graphics_rects(page, pymupdf))
        clip, method = crop_for_caption(page, cap_rect, cache[pno], pymupdf, args.gap, args.margin, direction, block_rect)
        if args.clip:
            x0, y0, x1, y1 = (float(v) for v in args.clip.split(","))
            clip, method = pymupdf.Rect(x0, y0, x1, y1) & page.rect, "clip"
        rotate = args.rotate
        if rotate is None:
            rotate = 0 if abs(direction[0]) > 0.7 else (-90 if direction[1] < 0 else 90)
        if clip is None:
            out = render(page, page.rect, args.outdir / f"{args.prefix}{kind}{num}-p{pno + 1}.png", args.dpi)
            method = "page"
        else:
            out = render(page, clip, args.outdir / f"{args.prefix}{kind}{num}.png", args.dpi)
        post = postprocess(out, rotate, Image) if not args.no_trim else "skipped"
        manifest.append({
            "file": out.name,
            "kind": kind,
            "num": num,
            "page": pno + 1,
            "method": method,
            "rotate": rotate,
            "post": post,
            "dpi": args.dpi,
            "caption": text[:300],
            "bbox": None if method == "page" else [round(v, 1) for v in clip],
        })
        print(f"{out}  (page {pno + 1}, method={method}, rotate={rotate}, {post})")

    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"manifest -> {manifest_path}")


if __name__ == "__main__":
    main()
