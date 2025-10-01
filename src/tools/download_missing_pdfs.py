from pathlib import Path
import re
from urllib.parse import urljoin

from ..clients.epmc import EuropePMCClient
from ..pdf import download_url
from ..config import RAW_PDFS

import requests

PMCS = [
    'PMC3177255','PMC3982735','PMC4337661','PMC4378170','PMC4405755','PMC4453782',
    'PMC4682325','PMC4826010','PMC4902601','PMC4936552','PMC5933128','PMC6048781',
    'PMC6130020','PMC7610290','PMC8133610','PMC9706465'
]


def discover_and_download(pmc: str) -> bool:
    ep = EuropePMCClient()
    RAW_PDFS.mkdir(parents=True, exist_ok=True)
    pdf_path = RAW_PDFS / f"{pmc}.pdf"

    # 1) try metadata
    meta = ep.search_core(pmc)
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

    # 2) try common fallback
    if not pdf_url:
        pdf_url = f"https://europepmc.org/articles/{pmc}?pdf=render"

    if pdf_url:
        ok = download_url(pdf_url, pdf_path)
        if ok:
            print(pmc, 'Downloaded from metadata/fallback:', pdf_url)
            return True

    # 3) try to discover links in article pages
    page_candidates = [
        f"https://pmc.ncbi.nlm.nih.gov/articles/{pmc}/",
        f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmc}/",
        f"https://europepmc.org/articles/{pmc}/",
        f"https://europepmc.org/articles/{pmc}?format=html",
    ]
    sess = requests.Session()
    sess.headers.update({"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"})
    for page_url in page_candidates:
        try:
            r = sess.get(page_url, timeout=15)
        except Exception:
            continue
        if r.status_code != 200 or not r.text:
            continue
        hrefs = re.findall(r'href=["\']([^"\']+?\.pdf[^"\']*)["\']', r.text, flags=re.I)
        if not hrefs:
            hrefs = re.findall(r'href=["\']([^"\']*?/pdf/[^"\']*)["\']', r.text, flags=re.I)
        for h in hrefs:
            candidate = h
            try:
                candidate = urljoin(page_url, h)
            except Exception:
                pass
            try:
                if download_url(candidate, pdf_path):
                    print(pmc, 'Discovered and downloaded from page:', candidate)
                    return True
            except Exception:
                continue

    print(pmc, 'Failed to download PDF')
    return False


def main():
    for pmc in PMCS:
        discover_and_download(pmc)


if __name__ == '__main__':
    main()
