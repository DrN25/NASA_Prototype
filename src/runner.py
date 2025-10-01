"""Small command-line runner to drive the ingest -> extract -> nlp steps for a few PMCs."""
from pathlib import Path
from .clients import EuropePMCClient, NCBIClient
from .pdf import download_url
from .extract import extract_text_from_pdf
from .nlp import extract_keywords, extractive_summary
import argparse
import json


OUT_META = Path("data/meta")
OUT_RAW = Path("data/raw_meta")
OUT_PDF = Path("data/raw_pdfs")
OUT_ART = Path("data/articles")


def process_pmc(pmcid: str):
    ep = EuropePMCClient()
    nc = NCBIClient()
    meta = ep.search_core(pmcid)
    if not meta:
        meta = nc.esummary_pmc(pmcid) or {}
    OUT_RAW.mkdir(parents=True, exist_ok=True)
    (OUT_RAW / f"{pmcid}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')

    # try to find PDF link
    pdf_url = None
    ft = meta.get('fullTextUrlList') or meta.get('fullTextUrl')
    if isinstance(ft, dict):
        ft = ft.get('fullTextUrl')
    if isinstance(ft, list):
        for e in ft:
            if isinstance(e, dict) and e.get('documentStyle') and 'pdf' in e.get('documentStyle').lower():
                pdf_url = e.get('url')
                break
    if not pdf_url:
        # guess NCBI PMC pdf URL
        pdf_url = f"https://europepmc.org/articles/{pmcid}?pdf=render"

    pdf_path = OUT_PDF / f"{pmcid}.pdf"
    downloaded = download_url(pdf_url, pdf_path)

    # extract text if pdf exists
    art_path = OUT_ART / f"{pmcid}.txt"
    if downloaded:
        try:
            extract_text_from_pdf(downloaded, art_path)
        except Exception as e:
            print("Extraction failed:", e)
    else:
        print(f"PDF not downloaded for {pmcid} (tried {pdf_url})")

    # run NLP if article text exists
    if art_path.exists():
        text = art_path.read_text(encoding='utf-8')[:20000]
        kws = extract_keywords(text)
        summ = extractive_summary(text)
        out = {
            "id": pmcid,
            "keywords": kws,
            "summary": summ,
        }
        OUT_META.mkdir(parents=True, exist_ok=True)
        (OUT_META / f"{pmcid}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f"Processed {pmcid}: keywords={kws}")
    else:
        print(f"No article text for {pmcid}, skipping NLP")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('pmcs', nargs='*')
    args = parser.parse_args()
    if not args.pmcs:
        print('Provide PMC IDs, e.g. PMC7998608')
        return
    for p in args.pmcs:
        process_pmc(p)


if __name__ == '__main__':
    main()
