"""One-off survey run on the GitHub runner: which official sites open from there, and what OCR / pdftotext read
from the statements published as images or PDFs. Writes probe/report.md."""
import re
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import extract  # noqa: E402

SITES = {
    "OM": "https://www.mara.gov.om/", "AE": "https://www.awqaf.gov.ae/ar", "DZ": "https://www.marw.dz/",
    "ID": "https://kemenag.go.id/", "LY": "https://www.awkaf.ly/", "SD": "https://www.mra.gov.sd/",
    "IQ": "https://www.sunniaffairs.gov.iq/", "MA": "https://www.habous.gov.ma/", "TN": "https://diwanalifta.pm.gov.tn/ar",
    "QA": "https://www.islam.gov.qa/", "KW": "https://www.awqaf.gov.kw/ar", "PS": "https://www.darifta.ps/news/index.php",
}
out = ["# probe", ""]


def line(s):
    out.append(s)
    print(s)


for k, u in SITES.items():
    try:
        text, kind, raw = extract.document(u)
        moon = len(extract.MOON.findall(text))
        att = extract.attachments(u, raw, None, 8) if raw else []
        line(f"- {k} OK {len(raw or text)}B moon-words={moon} files={att[:8]}")
    except Exception as e:
        line(f"- {k} FAIL {str(e)[:120]}")

line("")
line("## Pakistan (image statements)")
try:
    _, _, raw = extract.document("https://mora.gov.pk/LatestNews")
    details = re.findall(r'href="(/NewsDetail/[^"]+)"', raw)
    seen = []
    for d in details:
        if d in seen:
            continue
        seen.append(d)
        u = "https://mora.gov.pk" + d
        text, _, r = extract.document(u)
        if not extract.MOON.search(text):
            continue
        for a in extract.attachments(u, r, None, 2):
            t = extract.document(a)[0]
            line(f"### {a}\n```\n{t.strip()[:1500]}\n```")
        if len(seen) > 6:
            break
except Exception:
    line("```\n" + traceback.format_exc()[-800:] + "\n```")

line("")
line("## Morocco (PDF statements on the home page)")
try:
    _, _, raw = extract.document("https://www.habous.gov.ma/")
    for a in extract.attachments("https://www.habous.gov.ma/", raw, r"\.pdf", 12):
        t = extract.document(a)[0]
        flag = "MOON" if extract.MOON.search(t) else "-"
        line(f"### {flag} {a}\n```\n{t.strip()[:300]}\n```")
except Exception:
    line("```\n" + traceback.format_exc()[-800:] + "\n```")

Path(__file__).with_name("report.md").write_text("\n".join(out) + "\n", encoding="utf-8")
