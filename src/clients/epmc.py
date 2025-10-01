"""Minimal Europe PMC client used to search for a PMCID's core metadata."""
import requests
from typing import Optional

BASE = 'https://www.ebi.ac.uk/europepmc/webservices/rest'


class EuropePMCClient:
    def __init__(self, session=None):
        self.s = session or requests.Session()

    def search_core(self, pmcid: str) -> Optional[dict]:
        """Search Europe PMC for a PMCID and return the first core result if any."""
        q = f"PMCID:{pmcid}"
        url = f"{BASE}/search?query={q}&resultType=core&format=json"
        r = self.s.get(url, timeout=30)
        if r.status_code != 200:
            return None
        js = r.json()
        rl = js.get('resultList') or {}
        res = rl.get('result')
        if isinstance(res, list) and res:
            return res[0]
        if isinstance(res, dict):
            return res
        return None
"""Europe PMC client wrapper."""
from typing import Optional, Dict, Any
from ..config import DEFAULT_WORKERS
import requests

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"})


class EuropePMCClient:
    BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest"

    def search_core(self, pmcid: str) -> Optional[Dict[str, Any]]:
        url = f"{self.BASE}/search"
        params = {"query": pmcid, "resultType": "core", "format": "json", "pageSize": 1}
        r = SESSION.get(url, params=params, timeout=30)
        if r.status_code != 200:
            return None
        data = r.json()
        rl = data.get("resultList")
        if isinstance(rl, dict) and isinstance(rl.get("result"), list) and rl.get("result"):
            return rl.get("result")[0]
        # fallback older shape
        if isinstance(data.get("result"), list) and data.get("result"):
            return data.get("result")[0]
        return None
