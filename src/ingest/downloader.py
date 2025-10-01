"""Downloader: read CSV of links/PMCs, fetch metadata and optionally download PDFs."""
from pathlib import Path
import csv
import re
import time
import json
from ..config import RAW_META, META_BASE, RAW_PDFS, DEFAULT_WORKERS, DEFAULT_CSV
from ..clients.epmc import EuropePMCClient
from ..pdf import download_url
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from urllib.parse import urljoin
import re

pmc_re = re.compile(r"/articles/(PMC\d+)", re.IGNORECASE)


def get_pmc_from_url(url: str):
    m = pmc_re.search(url)
    return m.group(1) if m else None


def ingest_from_csv(csv_path: Path = None, limit: int = None, workers: int = DEFAULT_WORKERS):
    ep = EuropePMCClient()
    RAW_META.mkdir(parents=True, exist_ok=True)
    META_BASE.mkdir(parents=True, exist_ok=True)
    RAW_PDFS.mkdir(parents=True, exist_ok=True)

    if csv_path is None:
        csv_path = DEFAULT_CSV
    if isinstance(csv_path, str):
        csv_path = Path(csv_path)

    pmcs = []
    with open(csv_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            url = row.get('Link') or row.get('link') or row.get('URL') or row.get('Href')
            if not url:
                first = next(iter(row.values()), None)
                url = first
            if not url:
                continue
            pmc = get_pmc_from_url(url)
            if pmc:
                pmcs.append(pmc)

    if limit:
        pmcs = pmcs[:limit]

    def handle(pmc):
        # attempt to fetch metadata; if none is returned, don't create an empty JSON file
        meta = ep.search_core(pmc)
        source = 'europepmc'
        if meta:
            RAW_META.joinpath(f"{pmc}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
        else:
            # avoid writing a blank JSON file which later causes the UI to show id-only nodes
            print(f"No metadata found for {pmc}; skipping raw_meta write")

        # extract pdf link from metadata (if available) or fall back to known patterns
        pdf_url = None
        if meta:
            ft = meta.get('fullTextUrlList') or meta.get('fullTextUrl')
            if isinstance(ft, dict):
                ft = ft.get('fullTextUrl')
            if isinstance(ft, list):
                for e in ft:
                    if isinstance(e, dict) and e.get('documentStyle') and 'pdf' in e.get('documentStyle').lower():
                        pdf_url = e.get('url')
                        break

        if not pdf_url:
            # try Europe PMC render PDF pattern as a fallback
            pdf_url = f"https://europepmc.org/articles/{pmc}?pdf=render"

        pdf_path = RAW_PDFS / f"{pmc}.pdf"
        downloaded = None
        if pdf_url:
            downloaded = download_url(pdf_url, pdf_path)
        # fallback: if download failed or pdf_url was None, try to discover PDF links
        if not downloaded:
            # try a few article page URLs where a PDF link might be embedded
            page_candidates = [
                f"https://pmc.ncbi.nlm.nih.gov/articles/{pmc}/",
                f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmc}/",
                f"https://europepmc.org/articles/{pmc}/",
                f"https://europepmc.org/articles/{pmc}?format=html",
            ]
            sess = requests.Session()
            sess.headers.update({"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"})
            found = False
            for page_url in page_candidates:
                try:
                    r = sess.get(page_url, timeout=15)
                except Exception:
                    continue
                if r.status_code != 200 or not r.text:
                    continue
                # find hrefs that point to PDFs
                hrefs = re.findall(r'href=["\']([^"\']+?\.pdf[^"\']*)["\']', r.text, flags=re.I)
                # also try links that contain '/pdf/' even if not ending in .pdf
                if not hrefs:
                    hrefs = re.findall(r'href=["\']([^"\']*?/pdf/[^"\']*)["\']', r.text, flags=re.I)
                for h in hrefs:
                    # resolve relative urls
                    candidate = h
                    try:
                        candidate = urljoin(page_url, h)
                    except Exception:
                        pass
                    try:
                        if download_url(candidate, pdf_path):
                            print(f"Discovered and downloaded PDF for {pmc} from {candidate}")
                            found = True
                            break
                    except Exception:
                        continue
                if found:
                    downloaded = pdf_path
                    break

        norm = {'id': pmc, 'source': source, 'pdf_url': str(pdf_url) if downloaded else None}
        META_BASE.joinpath(f"{pmc}.json").write_text(json.dumps(norm, ensure_ascii=False, indent=2), encoding='utf-8')
        return pmc

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(handle, pmc): pmc for pmc in pmcs}
        for fut in as_completed(futures):
            pmc = futures[fut]
            try:
                fut.result()
                print('Processed', pmc)
            except Exception as e:
                print('Error', pmc, e)
