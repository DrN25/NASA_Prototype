"""API clients for Europe PMC and NCBI (esummary)."""
from typing import Optional, Dict, Any
import requests
from pathlib import Path
import time
import json

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"})


class EuropePMCClient:
    BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"

    def search_core(self, pmcid: str) -> Optional[Dict[str, Any]]:
        """Call search?query=PMCID&resultType=core and return first result object if present."""
        url = f"{self.BASE}/search"
        params = {"query": pmcid, "resultType": "core", "format": "json", "pageSize": 1}
        r = SESSION.get(url, params=params, timeout=30)
        if r.status_code != 200:
            return None
        data = r.json()
        rl = data.get("resultList")
        if isinstance(rl, dict) and isinstance(rl.get("result"), list) and rl.get("result"):
            return rl.get("result")[0]
        return None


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
