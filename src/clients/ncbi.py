"""Simple NCBI esummary client for PMC IDs."""
import requests
from typing import Optional

BASE = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi'


class NCBIClient:
    def __init__(self, session=None):
        self.s = session or requests.Session()

    def esummary_pmc(self, pmcid: str) -> Optional[dict]:
        # strip PMC prefix
        idnum = pmcid.upper().replace('PMC', '')
        params = {'db': 'pmc', 'id': idnum, 'retmode': 'json'}
        r = self.s.get(BASE, params=params, timeout=30)
        if r.status_code != 200:
            return None
        js = r.json()
        res = js.get('result', {}).get(idnum)
        return res
"""NCBI E-utilities client wrapper."""
from typing import Optional, Dict, Any
import requests

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"})


class NCBIClient:
    ESUMMARY = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"

    def esummary_pmc(self, pmcid: str) -> Optional[Dict[str, Any]]:
        numeric = pmcid.upper().replace("PMC", "")
        params = {"db": "pmc", "id": numeric, "retmode": "json"}
        r = SESSION.get(self.ESUMMARY, params=params, timeout=30)
        if r.status_code != 200:
            return None
        data = r.json()
        res = data.get("result", {})
        item = res.get(numeric)
        return item
