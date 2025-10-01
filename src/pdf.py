from pathlib import Path
import requests


def download_url(url: str, out_path: Path, timeout: int = 30) -> bool:
    try:
        r = requests.get(url, stream=True, timeout=timeout)
        if r.status_code != 200:
            return False
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, 'wb') as f:
            for chunk in r.iter_content(1024 * 8):
                if not chunk:
                    break
                f.write(chunk)
        return True
    except Exception:
        return False
"""PDF download and extraction helpers."""
from pathlib import Path
import requests
from typing import Optional
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "SpaceBioGraph/1.0 (contact: youremail@example.com)"})


def download_url(url: str, out_path: Path, timeout: int = 60) -> Optional[Path]:
    try:
        r = SESSION.get(url, stream=True, timeout=timeout)
    except Exception:
        return None
    if r.status_code != 200:
        return None
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as fh:
        for chunk in r.iter_content(1024 * 64):
            if chunk:
                fh.write(chunk)
    return out_path
