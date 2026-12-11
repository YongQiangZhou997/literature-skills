#!/usr/bin/env python3
"""Gate a paper note before delivery.

Checks: frontmatter, six sections, model sub-sections 5.1-5.5, image files exist,
placeholders, journal-metric keywords/year, table/figure anchors.

Usage: python3 check_note.py note.md [--min-anchors 5]
Exit code 0 = PASS, 1 = FAIL.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REQUIRED_FM = ["title", "journal", "year", "type", "source_scope", "url"]
PLACEHOLDER_RE = re.compile(r"(TODO|TBD|待补充|待填写|XXX|\?\?\?|\{\{[^}]*\}\})")
IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
ANCHOR_RE = re.compile(r"(?:表\s*\d+|图\s*\d+|Table\s+\d+|Fig(?:ure)?\.?\s*\d+)")
HEADING_RE = re.compile(r"^(#{1,4})\s*(\d+(?:\.\d+)?)\.?[\s、]", re.MULTILINE)
YEAR_RE = re.compile(r"(?:19|20)\d{2}")


def parse_frontmatter(text: str):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, "first line must be ---"
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, "frontmatter not closed"
    fm = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return {}, f"invalid frontmatter line: {line!r}"
        key, value = line.split(":", 1)
        fm[key.strip()] = value.strip().strip('"').strip("'")
    return fm, None


def section_blocks(text: str):
    """Map top-level section number -> block text."""
    blocks, current = {}, None
    for line in text.splitlines():
        m = HEADING_RE.match(line)
        if m and len(m.group(1)) <= 3:
            num = m.group(2)
            if "." not in num:
                current = num
                blocks[current] = []
                continue
        if current is not None:
            blocks[current].append(line)
    return {k: "\n".join(v) for k, v in blocks.items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("note", type=Path)
    ap.add_argument("--min-anchors", type=int, default=5)
    args = ap.parse_args()

    text = args.note.read_text(encoding="utf-8")
    failures, notes = [], []

    fm, err = parse_frontmatter(text)
    if err:
        failures.append(f"frontmatter: {err}")
        fm = {}
    for key in REQUIRED_FM:
        if not fm.get(key):
            failures.append(f"frontmatter 缺少或为空: {key}")
    note_type = fm.get("type", "").lower()

    found = {m.group(2) for m in HEADING_RE.finditer(text)}
    for i in range(1, 7):
        if str(i) not in found:
            failures.append(f"缺少第 {i} 节（## {i}. ...）")

    if note_type == "model":
        for i in range(1, 6):
            if f"5.{i}" not in found:
                failures.append(f"模型类笔记缺少 5.{i}")
    elif note_type and any(f"5.{i}" in found for i in range(1, 6)):
        notes.append(f"type={note_type} 但出现了 5.x 小节，确认是否误用模型模板")

    if any(p.search(text) for p in [PLACEHOLDER_RE]):
        hits = sorted({m.group(0) for m in PLACEHOLDER_RE.finditer(text)})
        failures.append(f"残留占位符: {', '.join(hits)}")

    missing = []
    for rel in IMG_RE.findall(text):
        rel = rel.strip().split()[0]
        if rel.startswith(("http://", "https://", "data:")):
            continue
        target = (args.note.parent / rel).resolve()
        if not target.exists():
            missing.append(rel)
    if missing:
        failures.append(f"图片文件不存在: {', '.join(missing)}")

    url = fm.get("url", "")
    if url and not url.startswith(("http://", "https://")):
        failures.append("frontmatter 的 url 必须以 http(s) 开头")

    sec1 = section_blocks(text).get("1", "")
    sec4 = section_blocks(text).get("4", "")
    if "任务与 IO" not in sec4:
        failures.append("第 4 节缺少「任务与 IO」一句话（做 X，输入 A，输出 C）")
    elif "输入" not in sec4 or "输出" not in sec4:
        failures.append("「任务与 IO」必须同时写明输入与输出")

    if "原文链接" not in sec1:
        failures.append("第 1 节缺少「原文链接」行（DOI 或出版商 URL）")
    if "影响因子" not in sec1:
        failures.append("第 1 节缺少「影响因子」")
    if "中科院分区" not in sec1:
        failures.append("第 1 节缺少「中科院分区」")
    if not (YEAR_RE.search(sec1) or "未核实" in sec1):
        failures.append("第 1 节缺少年份或「未核实」标注")

    anchors = len(ANCHOR_RE.findall(text))
    if anchors < args.min_anchors:
        failures.append(f"表/图锚点过少（{anchors} < {args.min_anchors}），结果无法溯源")

    body = text
    sections = section_blocks(text)
    print(f"note      : {args.note}")
    print(f"type      : {note_type or '(未设置)'}")
    print(f"sections  : {', '.join(sorted(sections)) or '(none)'}")
    print(f"anchors   : {anchors}")
    print(f"images    : {len(IMG_RE.findall(text))} referenced, {len(IMG_RE.findall(text)) - len(missing)} found")
    for n in notes:
        print(f"note: {n}")
    if failures:
        print("\nFAIL")
        for f in failures:
            print(f"  - {f}")
        sys.exit(1)
    print("\nPASS")


if __name__ == "__main__":
    main()
