#!/usr/bin/env python3
"""Rice dashboard builder. Standard library only.
Fetches Google News RSS for each topic below, removes duplicates, keeps the last
DAYS days, and writes docs/index.html. Run daily (see .github/workflows/daily.yml).
Edit TOPICS to add or remove searches (e.g. a company you are interviewing with)."""
import html, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

DAYS = 14
MAX_PER_TOPIC = 12
TOPICS = {
 "India export policy and duties": ['India non-basmati rice export duty', 'DGFT rice export notification', 'India rice export ban minimum export price'],
 "Prices (India, Thailand, Vietnam, Pakistan)": ['Asia rice export prices India Thailand Vietnam', 'FOB rice price parboiled'],
 "Importers (Philippines, Africa, Indonesia)": ['Philippines rice import', 'Nigeria rice import', 'Senegal Guinea broken rice India', 'Indonesia Bangladesh rice import'],
 "Monsoon, El Nino and crop": ['India kharif rice production', 'El Nino monsoon India rice', 'India rice sowing area'],
 "FCI stocks, OMSS, ethanol, MSP": ['FCI rice stock OMSS', 'rice ethanol FCI', 'paddy MSP procurement'],
 "NCEL and G2G deals": ['National Cooperative Exports Limited rice', 'NCEL rice G2G'],
 "Companies (edit for your interviews)": ['AWL Agri Business Fortune rice', 'ITC Agri Business rice'],
}
BASELINE = {  # from the internship report, Table 26 (Dec 2026 column) and key figures
 "scenarios": [["India parboiled 5%", 329, 352, 383], ["India white 5%", 331, 350, 381],
               ["India white 25%", 310, 333, 364], ["India 100% broken", 268, 291, 322]],
 "facts": ["World production 2027 about 537 MMT; trade about 60.4 MMT; stocks about 195.03 MMT; stock-to-use about 36.4%.",
           "India: about 40% of world rice trade. 2026-27 exportable surplus about 22.84 MMT only in the optimistic case with no policy limits.",
           "Priority markets: Philippines (WR 25%), Nigeria (parboiled), Senegal and Guinea (100% broken); medium: Cote d'Ivoire, Kenya.",
           "Method: Prophet weekly forecasts, 95% interval, error about 5%, three scenarios (bear, base, bull)."],
}
UA = {"User-Agent": "Mozilla/5.0 (rice-dashboard)"}

def feed_url(q):
    p = urllib.parse.urlencode({"q": q + " when:14d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})
    return "https://news.google.com/rss/search?" + p

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def parse(xml_bytes):
    out = []
    root = ET.fromstring(xml_bytes)
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        src = it.find("source")
        source = (src.text if src is not None else "") or ""
        try:
            dt = parsedate_to_datetime(it.findtext("pubDate"))
            if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if source and title.endswith(" - " + source): title = title[: -len(source) - 3]
        if title and link.startswith("http"): out.append({"title": title, "link": link, "source": source, "dt": dt})
    return out

def collect(fetch_fn=fetch):
    now = datetime.now(timezone.utc); cutoff = now - timedelta(days=DAYS)
    seen, result, errors = set(), {}, []
    for topic, queries in TOPICS.items():
        items = []
        for q in queries:
            try: items += parse(fetch_fn(feed_url(q)))
            except Exception as e: errors.append(f"{q}: {e}")
        items.sort(key=lambda x: x["dt"], reverse=True)
        keep = []
        for x in items:
            key = re.sub(r"\W+", " ", x["title"].lower())[:80]
            if x["dt"] < cutoff or key in seen: continue
            seen.add(key); keep.append(x)
            if len(keep) >= MAX_PER_TOPIC: break
        result[topic] = keep
    return result, errors, now

def render(result, errors, now):
    ist = now + timedelta(hours=5, minutes=30)
    e = html.escape
    parts = []
    for topic, items in result.items():
        parts.append(f"<h2>{e(topic)}</h2>")
        if not items: parts.append("<p class='m'>No items in the last %d days.</p>" % DAYS); continue
        for x in items:
            new = (now - x["dt"]) < timedelta(hours=36)
            d = (x["dt"] + timedelta(hours=5, minutes=30)).strftime("%d %b %Y")
            parts.append(f"<p><a href='{e(x['link'])}' target='_blank' rel='noopener'>{e(x['title'])}</a> "
                         f"<span class='m'>{e(x['source'])}, {d}{' <b>NEW</b>' if new else ''}</span></p>")
    rows = "".join(f"<tr><td>{e(g)}</td><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for g, a, b, c in BASELINE["scenarios"])
    facts = "".join(f"<li>{e(f)}</li>" for f in BASELINE["facts"])
    err = f"<p class='m'>Feed problems this run: {e('; '.join(errors))}</p>" if errors else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rice Intelligence Dashboard</title><style>
body{{background:#fff;color:#111;font:17px/1.5 "Times New Roman",Times,serif;max-width:860px;margin:0 auto;padding:18px}}
h1{{font-size:26px;margin:0}}h2{{font-size:19px;border-bottom:1px solid #111;margin:28px 0 8px}}
p{{margin:6px 0}}.m{{color:#555;font-size:14px}}a{{color:#0b3d91}}table{{border-collapse:collapse;width:100%;font-size:15px}}
td,th{{border:1px solid #bbb;padding:4px 8px;text-align:left}}th{{background:#f3f3f3}}</style></head><body>
<h1>Rice Intelligence Dashboard</h1>
<p class="m">Last updated {ist.strftime('%d %b %Y, %H:%M')} IST. Rebuilt automatically every day. Headlines come from Google News; open the link for the full article and always read it before quoting it in an interview.</p>
{err}
<h2>Your report baseline (Dec 2026 scenarios, US$/t FOB)</h2>
<table><tr><th>Grade</th><th>Bear</th><th>Base</th><th>Bull</th></tr>{rows}</table><ul>{facts}</ul>
{''.join(parts)}
</body></html>"""

def main():
    result, errors, now = collect()
    total = sum(len(v) for v in result.values())
    if total == 0 and errors:
        print("All feeds failed; keeping previous page.", *errors, sep="\n"); sys.exit(1)
    os.makedirs("docs", exist_ok=True)
    with open("docs/index.html", "w", encoding="utf-8") as f: f.write(render(result, errors, now))
    print(f"Wrote docs/index.html with {total} items; {len(errors)} feed errors.")

if __name__ == "__main__": main()
