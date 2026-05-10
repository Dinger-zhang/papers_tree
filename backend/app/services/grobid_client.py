import requests
from app.config import GROBID_URL

def parse_pdf_with_grobid(pdf_path: str) -> str:
    url = f"{GROBID_URL}/api/processFulltextDocument"
    with open(pdf_path, "rb") as f:
        files = {"input": f}
        params = {"consolidateCitations": "1"}  # GROBID 可尝试自动绑定引用
        resp = requests.post(url, files=files, params=params)
    resp.raise_for_status()
    return resp.text  # TEI XML