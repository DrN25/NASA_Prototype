#!/usr/bin/env python3
"""Debug Europe PMC search call for a single PMCID.

Usage: python ingest/debug_epmc_call.py PMC7998608
"""
import sys
import requests
import json

PMCID = sys.argv[1] if len(sys.argv) > 1 else None
if not PMCID:
    print("Provide a PMCID to debug, e.g. PMC7998608")
    raise SystemExit(1)

URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
params = {"query": PMCID, "resultType": "core", "format": "json", "pageSize": 1}
headers = {"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)", "Accept": "application/json"}

print("Requesting:", URL)
print("Params:", params)
print("Headers:", headers)

try:
    r = requests.get(URL, params=params, headers=headers, timeout=30)
except Exception as e:
    print("HTTP error:", e)
    raise

print("Status:", r.status_code)
print("Response headers:")
for k, v in r.headers.items():
    print(f"  {k}: {v}")

text = r.text
print("Response body (first 4000 chars):")
print(text[:4000])

try:
    j = r.json()
    print("Parsed JSON keys:", list(j.keys())[:20])
except Exception as e:
    print("Could not parse JSON:", e)
