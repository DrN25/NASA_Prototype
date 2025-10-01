#!/usr/bin/env python3
"""Download metadata and PDFs from Europe PMC for a CSV of article links.

Usage: python ingest/download_pmc_from_csv.py [CSV_PATH] [--limit N] [--workers W]

Outputs:
- data/raw_meta/{PMCID}.json  (raw API response)
- data/meta/{PMCID}.json      (normalized metadata)
- data/raw_pdfs/{PMCID}.pdf   (downloaded PDF when available)
- logs/download_epmc.log      (errors and failures)

The CSV is expected to have a column named 'Link' containing URLs like
https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7012842/
"""
from pathlib import Path
import csv
import re
import time
import json
import argparse
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed


BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"
OUT_RAW_META = Path("data/raw_meta")
OUT_META = Path("data/meta")
OUT_PDF = Path("data/raw_pdfs")
LOG = Path("logs/download_epmc.log")

OUT_RAW_META.mkdir(parents=True, exist_ok=True)
OUT_META.mkdir(parents=True, exist_ok=True)
OUT_PDF.mkdir(parents=True, exist_ok=True)
LOG.parent.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"}
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

pmc_re = re.compile(r"/articles/(PMC\d+)", re.IGNORECASE)


def get_pmc_from_url(url):
    m = pmc_re.search(url)
    return m.group(1) if m else None


def fetch_epmc_meta(pmcid, max_retries=4):
    out_raw = OUT_RAW_META / f"{pmcid}.json"
    if out_raw.exists():
        try:
            cached = json.loads(out_raw.read_text(encoding="utf-8"))
            # If cached is an error payload from Europe PMC, ignore and re-fetch
            if isinstance(cached, dict) and cached.get("errCode"):
                # fall through to re-fetch
                pass
            else:
                return cached
        except Exception:
            pass
    # Europe PMC article endpoint for PMCID is /articles/pmcid/{id}
    # Try a few endpoint variations: some Europe PMC routes expect the numeric id
    # without the 'PMC' prefix or different source casing. We'll attempt in order.
    numeric = pmcid.upper().replace("PMC", "")
    # Prefer using the search endpoint with resultType=core which tends to return
    # a uniform 'result' list including fields like fullTextUrlList and abstractText.
    candidates = [
        f"{BASE}/search?query={pmcid}&resultType=core&format=json&pageSize=1",
        f"{BASE}/search?query={pmcid}&resultType=lite&format=json&pageSize=1",
        f"{BASE}/articles/pmcid/{pmcid}?format=json",
        f"{BASE}/articles/PMC/{numeric}?format=json",
        f"{BASE}/articles/pmc/{numeric}?format=json",
    ]
    # Try each candidate URL with retries
    for url in candidates:
        tries = 0
        while tries <= max_retries:
            try:
                r = SESSION.get(url, timeout=30)
            except Exception as e:
                log(f"ERROR_HTTP {pmcid} {e}")
                time.sleep(2 ** tries)
                tries += 1
                continue

            if r.status_code == 200:
                try:
                    data = r.json()
                except Exception as e:
                    log(f"BAD_JSON {pmcid} {e}")
                    return None

                out_raw.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

                # Europe PMC search responses use resultList.result; support both shapes
                first = None
                if isinstance(data, dict):
                    # new search shape
                    rl = data.get("resultList")
                    if isinstance(rl, dict) and isinstance(rl.get("result"), list) and rl.get("result"):
                        first = rl.get("result")[0]
                    # older/simpler shape
                    elif isinstance(data.get("result"), list) and data.get("result"):
                        first = data.get("result")[0]

                if first:
                    # save the extracted 'first' as the canonical response for normalization
                    out_raw.write_text(json.dumps(first, ensure_ascii=False, indent=2), encoding="utf-8")
                    return first

                # Handle Europe PMC error payload explicitly
                if isinstance(data, dict) and data.get("errCode"):
                    log(f"EPMC_ERR {pmcid} {data.get('errCode')} {data.get('errMsg')}")
                    break

                return data

            elif r.status_code in (429, 503):
                backoff = 2 ** tries
                log(f"RATE_LIMIT {pmcid} status={r.status_code} backoff={backoff}")
                time.sleep(backoff)
                tries += 1
                continue

            else:
                log(f"FAIL_META {pmcid} status:{r.status_code}")
                break
    log(f"FAIL_META_RETRIES {pmcid}")
    return None


def download_pdf_from_meta(meta, pmcid, max_retries=4):
    try:
        # meta may have keys under 'result' or be the result itself
        r = meta.get("result") or meta
        ft = r.get("fullTextUrlList", {}).get("fullTextUrl", [])
        if isinstance(ft, dict):
            ft = [ft]
        pdf_url = None
        for entry in ft:
            if not isinstance(entry, dict):
                continue
            style = str(entry.get("documentStyle", "")).lower()
            url = entry.get("url")
            if not url:
                continue
            if "pdf" in style or url.lower().endswith(".pdf"):
                pdf_url = url
                break
        # If API did not provide a PDF url, try well-known NCBI PMC PDF URL patterns
        if not pdf_url:
            guesses = [
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf",
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/{pmcid}.pdf",
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/1",
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmcid}/pdf/{pmcid[:-1]}.pdf",
            ]
            # also try variants without PMC prefix (numeric id)
            num = pmcid.upper().replace("PMC", "")
            guesses += [
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/PMC{num}/pdf",
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/PMC{num}/pdf/1",
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/pmc{num}/pdf",
            ]
            for g in guesses:
                try:
                    h = SESSION.head(g, allow_redirects=True, timeout=15)
                except Exception:
                    h = None
                if h and h.status_code == 200 and 'application/pdf' in (h.headers.get('Content-Type','') or '').lower():
                    pdf_url = g
                    break
            # if still not found, leave pdf_url None and log later
        out = OUT_PDF / f"{pmcid}.pdf"
        if out.exists():
            return out
        tries = 0
        while tries <= max_retries:
            try:
                r = SESSION.get(pdf_url, stream=True, timeout=60)
            except Exception as e:
                log(f"ERROR_PDF_HTTP {pmcid} {e}")
                time.sleep(2 ** tries)
                tries += 1
                continue
            if r.status_code == 200:
                with open(out, "wb") as fh:
                    for chunk in r.iter_content(1024 * 64):
                        if chunk:
                            fh.write(chunk)
                return out
            elif r.status_code in (429, 503):
                time.sleep(2 ** tries)
                tries += 1
            else:
                log(f"FAIL_PDF {pmcid} status:{r.status_code} url:{pdf_url}")
                return None
    except Exception as e:
        log(f"EXC_PDF {pmcid} {e}")
    return None


def normalize_meta(raw_meta, pmcid):
    result = {}
    r = raw_meta.get("result") or raw_meta
    result["id"] = pmcid
    result["title"] = r.get("title") or r.get("articleTitle")
    result["authors"] = []
    al = r.get("authorList", {}).get("author")
    if isinstance(al, dict):
        al = [al]
    if al:
        for a in al:
            name = None
            if isinstance(a, dict):
                name = " ".join(filter(None, [a.get("firstName"), a.get("lastName")])).strip()
                if not name:
                    name = a.get("fullName") or a.get("authorName")
                aff = a.get("affiliation")
            else:
                name = str(a)
                aff = None
            result["authors"].append({"name": name, "affiliation": aff})
    else:
        if r.get("authorString"):
            result["authors"] = [{"name": s.strip(), "affiliation": None} for s in r["authorString"].split(";")]
    result["journal"] = r.get("journalTitle")
    result["date"] = r.get("firstPublicationDate") or r.get("pubYear")
    result["doi"] = r.get("doi")
    result["abstract"] = r.get("abstractText") or r.get("dcterms:abstract")
    ft = r.get("fullTextUrlList", {}).get("fullTextUrl", [])
    if isinstance(ft, dict):
        ft = [ft]
    pdf_url = None
    for entry in ft:
        if not isinstance(entry, dict):
            continue
        url = entry.get("url")
        style = str(entry.get("documentStyle", "")).lower()
        if url and ("pdf" in style or url.lower().endswith(".pdf")):
            pdf_url = url
            break
    result["pdf_url"] = pdf_url
    return result


def log(msg):
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(LOG, "a", encoding="utf-8") as lf:
        lf.write(f"{ts} {msg}\n")


def handle_one(pmc):
    raw_meta = fetch_epmc_meta(pmc)
    if not raw_meta:
        return False
    pdf_path = download_pdf_from_meta(raw_meta, pmc)
    norm = normalize_meta(raw_meta, pmc)
    if pdf_path:
        norm["pdf_path"] = str(pdf_path)
    try:
        with open(OUT_META / f"{pmc}.json", "w", encoding="utf-8") as f:
            json.dump(norm, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log(f"WRITE_META_FAIL {pmc} {e}")
        return False
    print("Processed", pmc)
    return True


def process_csv(csv_path, limit=None, workers=5):
    pmcs = []
    with open(csv_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            url = row.get('Link') or row.get('link') or row.get('URL') or row.get('Href')
            if not url:
                # try first column fallback
                first = next(iter(row.values()), None)
                url = first
            if not url:
                continue
            pmc = get_pmc_from_url(url)
            if pmc:
                pmcs.append(pmc)
            else:
                log(f"NO_PMC_IN_URL {url}")
    if limit:
        pmcs = pmcs[:limit]
    print(f"Found {len(pmcs)} PMC IDs. Processing with {workers} workers...")
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(handle_one, pmc): pmc for pmc in pmcs}
        for fut in as_completed(futures):
            pmc = futures[fut]
            try:
                ok = fut.result()
            except Exception as e:
                log(f"EXC_HANDLE {pmc} {e}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('csv', nargs='?', default='SB_publication_PMC.csv')
    parser.add_argument('--limit', type=int, default=None, help='Limit number of rows to process')
    parser.add_argument('--workers', type=int, default=5, help='Parallel workers')
    args = parser.parse_args()
    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f"CSV file not found: {csv_path}")
        return
    process_csv(str(csv_path), limit=args.limit, workers=args.workers)


if __name__ == '__main__':
    main()
