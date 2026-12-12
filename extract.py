"""Text out of any official document: HTML, PDF (pdftotext) or image (tesseract OCR, Arabic + English + French
+ Malay + Turkish + Urdu). Only the numbers and names matter afterwards, so OCR noise around them is harmless.
On the GitHub runner: apt-get install poppler-utils tesseract-ocr tesseract-ocr-{ara,eng,fra,msa,tur,urd}."""
import html
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

UA = "mihrab-hijri/1.0 (+moon sighting announcements)"
OCR_LANGS = "ara+eng+fra+msa+tur+urd"
# Words that mark a moon-sighting document, in the languages of the sources.
MOON = re.compile(r"هلال|الأهلة|رؤية|moon|crescent|hilal|hilâl|ruet|rukyah|rukyat|croissant|lune|ay\s+g[öo]r|چاند", re.I)
ATTACH = re.compile(r"""(?:href|src)=["']([^"']+\.(?:pdf|jpe?g|png|webp)(?:\?[^"']*)?)["']""", re.I)
SKIP = re.compile(r"logo|icon|flag|banner|emblem|avatar|sprite|favicon|SiteImage/Setting", re.I)


def get(url: str) -> tuple[bytes, str]:
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@~!$'()*")  # Arabic paths (Jordan's decisions)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(), (r.headers.get("Content-Type") or "").lower()


def html_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", raw)
    return html.unescape(re.sub(r"(?s)<[^>]+>", "\n", raw))


def decode(data: bytes, ctype: str) -> str:
    m = re.search(r"charset=([\w-]+)", ctype)
    return data.decode(m.group(1) if m else "utf-8", errors="replace")


def kind(url: str, ctype: str, data: bytes) -> str:
    if "pdf" in ctype or data[:5] == b"%PDF-":
        return "pdf"
    if ctype.startswith("image/") or re.search(r"\.(jpe?g|png|webp)(\?|$)", url, re.I):
        return "image"
    return "html"


def pdf_text(data: bytes) -> str:
    if not shutil.which("pdftotext"):
        raise RuntimeError("pdftotext missing")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "doc.pdf"
        p.write_bytes(data)
        out = subprocess.run(["pdftotext", "-layout", str(p), "-"], capture_output=True, timeout=120)
        text = out.stdout.decode("utf-8", errors="replace")
        if len(text.strip()) < 40 and shutil.which("pdftoppm"):  # a scanned PDF: OCR its pages
            subprocess.run(["pdftoppm", "-r", "200", "-png", "-l", "3", str(p), str(Path(d) / "pg")], timeout=180)
            text = "\n".join(image_file_text(f) for f in sorted(Path(d).glob("pg*.png")))
        return text


def image_file_text(path: Path) -> str:
    if not shutil.which("tesseract"):
        raise RuntimeError("tesseract missing")
    out = subprocess.run(["tesseract", str(path), "-", "-l", OCR_LANGS, "--psm", "4"], capture_output=True, timeout=180)
    return out.stdout.decode("utf-8", errors="replace")


def image_text(data: bytes) -> str:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "img"
        p.write_bytes(data)
        return image_file_text(p)


def document(url: str) -> tuple[str, str, str]:
    """(text, kind, raw html or '') of the document at url."""
    data, ctype = get(url)
    k = kind(url, ctype, data)
    if k == "pdf":
        return pdf_text(data), k, ""
    if k == "image":
        return image_text(data), k, ""
    raw = decode(data, ctype)
    return html_text(raw), k, raw


def attachments(page_url: str, raw: str, pattern: str | None = None, take: int = 3) -> list[str]:
    """PDFs and images linked from a page (logos skipped), newest-looking first."""
    found = []
    for m in ATTACH.finditer(raw):
        link = m.group(1)
        if SKIP.search(link) or (pattern and not re.search(pattern, link)):
            continue
        u = urllib.parse.urljoin(page_url, html.unescape(link))
        if u not in found:
            found.append(u)
    return found[:take]
