#!/usr/bin/env python3
"""Fetch basic metadata from NCBI E-utilities (esummary) for a list of PMCIDs.

Saves output to data/meta_ncbi/{PMCID}.json

Usage: python ingest/fetch_ncbi_meta.py PMC11988870 PMC3630201 ...
"""
from pathlib import Path
import requests
import sys
import time
import json

OUT = Path("data/meta_ncbi")
OUT.mkdir(parents=True, exist_ok=True)
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"})

ESUMMARY = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"


def fetch_pmc(pmcid):
    numeric = pmcid.upper().replace("PMC", "")
    params = {"db": "pmc", "id": numeric, "retmode": "json"}
    try:
        r = SESSION.get(ESUMMARY, params=params, timeout=30)
    except Exception as e:
        print("ERROR_HTTP", pmcid, e)
        return None
    if r.status_code != 200:
        print("FAIL", pmcid, r.status_code)
        return None
    try:
        data = r.json()
    except Exception as e:
        print("BAD_JSON", pmcid, e)
        return None
    # data['result'] should contain an entry keyed by numeric uid
    res = data.get("result", {})
    item = res.get(numeric) or {}
    norm = {"id": pmcid, "title": item.get("title"), "authors": [], "journal": item.get("fulljournalname"), "date": item.get("pubdate"), "doi": None, "abstract": None}
    # authors list
    auths = item.get("authors") or []
    for a in auths:
        name = a.get("name") if isinstance(a, dict) else str(a)
        norm["authors"].append({"name": name, "affiliation": None})
    # articleids may carry DOI
    for aid in item.get("articleids", []) or []:
        if isinstance(aid, dict) and aid.get("idtype") == "doi":
            norm["doi"] = aid.get("value")
    outp = OUT / f"{pmcid}.json"
    outp.write_text(json.dumps(norm, ensure_ascii=False, indent=2), encoding="utf-8")
    return norm


def main():
    ids = sys.argv[1:]
    if not ids:
        print("Provide PMC IDs as arguments, e.g. PMC11988870")
        return
    for pmc in ids:
        print("Fetching", pmc)
        norm = fetch_pmc(pmc)
        if not norm:
            print("Failed to fetch", pmc)
        time.sleep(0.34)  # be kind to NCBI


if __name__ == '__main__':
    main()
