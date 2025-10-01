#!/usr/bin/env python3
"""Utility to repair missing raw_meta JSON files by extracting title and
an approximate abstract from the already-extracted text files in data/articles.

Usage:
  python -m src.tools.fix_missing_meta PMC11166944
  python -m src.tools.fix_missing_meta  # will scan raw_meta for empty files
"""
from pathlib import Path
import json
import sys
import re

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data'
RAW_META = DATA / 'raw_meta'
ARTICLES = DATA / 'articles'
META = DATA / 'meta'


def read_json_safe(p: Path):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return None


def extract_title_and_abstract(txt: str):
    # normalize line endings and split
    lines = [l.strip() for l in txt.replace('\r\n', '\n').split('\n')]
    # drop leading empty lines
    i = 0
    while i < len(lines) and not lines[i]:
        i += 1

    # skip common header tokens like 'Article' or DOI lines
    while i < len(lines) and (lines[i].lower().startswith('article') or lines[i].lower().startswith('http') or re.match(r'https?://', lines[i])):
        i += 1

    # gather candidate title lines up to the first blank line or the line that looks like authors
    title_lines = []
    while i < len(lines) and lines[i]:
        # if a line looks like an author list (commas + initials), break
        if re.search(r'\b[A-Z]\.|,\s*[A-Z]', lines[i]) and len(lines[i].split())>2:
            break
        title_lines.append(lines[i])
        i += 1

    # fallback: join title lines and trim
    title = ' '.join(title_lines).strip()
    if not title or len(title) < 6:
        # try a more permissive next non-empty line
        j = 0
        for ln in lines:
            if ln and len(ln) > 20:
                title = ln
                break

    # find abstract: look for the first long paragraph after the title/author block
    # move i forward until next non-empty paragraph
    while i < len(lines) and not lines[i]:
        i += 1

    paragraphs = []
    cur = []
    while i < len(lines):
        if lines[i]:
            cur.append(lines[i])
        else:
            if cur:
                paragraphs.append(' '.join(cur).strip())
                cur = []
        i += 1
        if len(paragraphs) >= 3:
            break
    if cur:
        paragraphs.append(' '.join(cur).strip())

    # Heuristic: first paragraph is often the abstract; otherwise pick the first long paragraph
    abstract = ''
    if paragraphs:
        # choose the first paragraph that looks like a paragraph (length>80)
        for p in paragraphs:
            if len(p) > 80:
                abstract = p
                break
        if not abstract:
            abstract = paragraphs[0]

    return title, abstract


def fix_id(doc_id: str):
    rawp = RAW_META / f"{doc_id}.json"
    artp = ARTICLES / f"{doc_id}.txt"
    metap = META / f"{doc_id}.json"

    existing = read_json_safe(rawp) if rawp.exists() else None
    if existing and any(k in existing for k in ('title', 'abstractText')):
        print(f"{doc_id}: raw_meta already has title/abstract; skipping")
        return

    if not artp.exists():
        print(f"{doc_id}: no extracted article text at {artp}; cannot repair here")
        return

    txt = artp.read_text(encoding='utf-8', errors='ignore')
    title, abstract = extract_title_and_abstract(txt)

    meta_other = read_json_safe(metap) or {}

    out = existing or {}
    out['id'] = doc_id
    if meta_other.get('pdf_url') and not out.get('pdf_url'):
        out['pdf_url'] = meta_other['pdf_url']
    if title:
        out['title'] = title
    if abstract:
        out['abstractText'] = abstract

    rawp.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"Wrote {rawp} (title len={len(title)} abstract len={len(abstract)})")


def main(args):
    ids = args[1:]
    if not ids:
        # scan raw_meta for empty or nearly-empty files
        for p in RAW_META.glob('PMC*.json'):
            try:
                j = json.loads(p.read_text(encoding='utf-8'))
            except Exception:
                j = None
            if not j or not any(k in j for k in ('title', 'abstractText')):
                ids.append(p.stem)

    if not ids:
        print('No documents to fix.')
        return

    for doc_id in ids:
        try:
            fix_id(doc_id)
        except Exception as e:
            print(f"{doc_id}: failed: {e}")


if __name__ == '__main__':
    main(sys.argv)
