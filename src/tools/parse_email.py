#!/usr/bin/env python3
"""Turn one "Musk Master-Plan Tracker" email into an edition JSON (English only).

Usage: python3 -I parse_email.py <gmail_get_thread_result.json | email.html> <out.json>
  - The first argument is the file that Gmail's get_thread (FULL_CONTENT) result was
    saved to, or a plain .html file of the email body.
  - Prints the edition id (YYYY-MM-DD) on success.

Text keeps only <b> and <i>. Links are unwrapped from Google's redirect and kept only
in "urls" fields, and only if they are plain https links.
"""
import json, re, sys, html as H
from urllib.parse import urlparse, unquote
from bs4 import BeautifulSoup, NavigableString, Tag

STATUS = {"ACHIEVED": "achieved", "LIVE & SCALING": "live", "IN PROGRESS": "progress",
          "DELAYED": "delayed", "ABANDONED / FAILED": "abandoned", "ABANDONED": "abandoned"}
MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def real_url(u):
    u = H.unescape(u or "")
    if u.startswith("https://www.google.com/url?"):
        m = re.search(r"[?&]q=([^&]+)", u)
        if not m:
            return None
        u = unquote(m.group(1))
    p = urlparse(u)
    if p.scheme != "https" or not p.netloc or "@" in p.netloc:
        return None
    host = p.hostname or ""
    if host == "google.com" or host.endswith(".google.com"):
        return None
    return u


def mini(el):
    """Inner HTML with only <b>/<i> kept; everything else is text."""
    out = []
    for c in el.children:
        if isinstance(c, NavigableString):
            out.append(H.escape(str(c), quote=False))
        elif isinstance(c, Tag):
            if c.name in ("b", "strong"):
                out.append("<b>" + mini(c) + "</b>")
            elif c.name in ("i", "em"):
                out.append("<i>" + mini(c) + "</i>")
            elif c.name == "br":
                out.append(" ")
            elif c.name == "a":
                out.append(mini(c))
            else:
                out.append(mini(c))
    return re.sub(r"\s+", " ", "".join(out)).strip()


def plain(el):
    return re.sub(r"\s+", " ", el.get_text(" ")).strip()


def links(el):
    res = []
    for a in el.find_all("a"):
        u = real_url(a.get("href"))
        if u and u not in res:
            res.append(u)
    return res


def load(path):
    raw = open(path, encoding="utf-8").read()
    subject = ""
    if raw.lstrip().startswith("{"):
        d = json.loads(raw)
        m = d["messages"][0] if "messages" in d else d
        subject = m.get("subject", "")
        raw = m.get("htmlBody") or ""
    return subject, raw


def main(src, out):
    subject, body = load(src)
    if "MUSK MASTER-PLAN TRACKER" not in body:
        sys.exit("not a Musk Master-Plan Tracker email")
    soup = BeautifulSoup(body, "html.parser")
    ed = {"subject": subject}

    # Header block
    head = None
    for td in soup.find_all("td"):
        divs = td.find_all("div", recursive=False)
        if divs and plain(divs[0]) == "MUSK MASTER-PLAN TRACKER":
            head = divs
            break
    ed["headline"] = mini(head[1])
    ed["edition_label"] = plain(head[2])
    m = re.match(r"#(\d+)\s*·\s*\w+\s+(\d{1,2}) (\w{3}) (\d{4})", ed["edition_label"])
    ed["number"] = int(m.group(1))
    ed["date"] = "%s-%02d-%02d" % (m.group(4), MONTHS[m.group(3)], int(m.group(2)))
    ed["id"] = ed["date"]
    counts = {}
    for sp in head[3].find_all("span"):
        t = plain(sp)
        n = re.search(r"(\d+)\s*$", t)
        key = {"✔": "achieved", "▲": "live", "●": "progress", "⏳": "delayed", "✖": "abandoned"}.get(t[:1])
        if key and n:
            counts[key] = int(n.group(1))
    ed["counts"] = counts

    sections = {}
    for h2 in soup.find_all("h2"):
        sections[plain(h2)] = h2.parent

    def sec(key):
        for k, v in sections.items():
            if key.lower() in k.lower():
                return k, v
        return None, None

    # What changed
    _, s = sec("What changed")
    ed["changed"] = [mini(li) for li in s.find_all("li")] if s else []
    # In 30 seconds
    _, s = sec("In 30 seconds")
    ed["thirty"] = [mini(li) for li in s.find_all("li")] if s else []
    # Story
    k, s = sec("Story of the day")
    story = {"title": "", "subtitle": "", "paras": []}
    if s:
        story["title"] = re.sub(r"^.*?Story of the day:\s*", "", k)
        box = s.find("h2").find_next_sibling("div")
        sub = box.find("div")
        story["subtitle"] = mini(sub) if sub else ""
        story["paras"] = [mini(p) for p in box.find_all("p")]
    ed["story"] = story
    # News
    _, s = sec("Latest developments")
    news = []
    if s:
        for card in s.find_all("div", recursive=False):
            tag = card.find("div")
            p = card.find("p")
            if not p:
                continue
            news.append({"company": H.unescape(plain(tag)).replace("&AMP;", "&").replace("&amp;", "&"),
                         "text": mini(p), "urls": links(card)})
    ed["news"] = news
    # Scoreboard / promise takeaway
    _, s = sec("scoreboard")
    ed["scoreboard_note"] = mini(s.find("p")) if s and s.find("p") else ""
    _, s = sec("Promise vs")
    ed["promise_note"] = mini(s.find("p")) if s and s.find("p") else ""
    # Master list
    _, s = sec("master list")
    companies = []
    if s:
        cur = None
        for el in s.find_all(["div", "p"], recursive=False):
            if el.name == "p":
                if cur is not None and not cur["intro"]:
                    cur["intro"] = mini(el)
                continue
            kids = el.find_all("div", recursive=False)
            if len(kids) == 2 and "·" in plain(kids[0]) and "plans" in plain(kids[0]):
                name, cnt = [x.strip() for x in plain(kids[0]).split("·")]
                cur = {"name": name, "count": int(re.search(r"\d+", cnt).group()), "intro": "", "plans": []}
                companies.append(cur)
            elif len(kids) >= 3 and cur is not None:
                st = plain(kids[0]).lstrip("✔▲●⏳✖ ").strip()
                status = STATUS.get(st.upper())
                if not status:
                    continue
                cur["plans"].append({"status": status, "name": mini(kids[1]), "text": mini(kids[2]),
                                     "urls": links(el)})
    ed["companies"] = companies
    # Trends: images in order with caption
    _, s = sec("trend lines")
    trends = []
    if s:
        for img in s.find_all("img"):
            alt = (img.get("alt") or "").strip().lower().replace(" ", "_")
            p = img.find_next_sibling("p")
            trends.append({"img": alt + ".png", "text": mini(p) if p else ""})
    ed["trends"] = trends
    # Connections
    _, s = sec("connects")
    ed["connects"] = [mini(li) for li in s.find_all("li")] if s else []
    # Numbers
    _, s = sec("Numbers to know")
    nums = []
    if s:
        for box in s.find_all("div", recursive=False):
            kids = box.find_all("div", recursive=False)
            if len(kids) == 2:
                nums.append({"value": plain(kids[0]), "text": mini(kids[1])})
    ed["numbers"] = nums
    # Watch
    _, s = sec("What to watch")
    watch = []
    if s:
        for box in s.find_all("div", recursive=False):
            w = box.find("div")
            p = box.find("p")
            if w and p:
                watch.append({"when": plain(w), "text": mini(p)})
    ed["watch"] = watch
    # Protection zone
    _, s = sec("Protection zone")
    caution = []
    if s:
        outer = s.find("h2").find_next_sibling("div")
        for box in outer.find_all("div", recursive=False):
            kids = box.find_all("div", recursive=False)
            if len(kids) == 2:
                caution.append({"title": mini(kids[0]), "text": mini(kids[1])})
    ed["caution"] = caution
    # Sources
    _, s = sec("Main sources")
    srcs = []
    if s:
        for a in s.find_all("a"):
            u = real_url(a.get("href"))
            if u:
                srcs.append({"title": plain(a).rstrip(" ›").strip(), "url": u})
    ed["sources"] = srcs

    # Checks
    total = sum(len(c["plans"]) for c in companies)
    problems = []
    if not companies or total < 30:
        problems.append("master list has only %d plans" % total)
    for c in companies:
        if len(c["plans"]) != c["count"]:
            problems.append("%s: header says %d plans, found %d" % (c["name"], c["count"], len(c["plans"])))
    tally = {}
    for c in companies:
        for p in c["plans"]:
            tally[p["status"]] = tally.get(p["status"], 0) + 1
    if counts and tally != counts:
        problems.append("status counts %s differ from header %s" % (tally, counts))
    if not news:
        problems.append("no news found")
    ed["parse_warnings"] = problems
    json.dump(ed, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for p in problems:
        print("WARNING:", p, file=sys.stderr)
    print(ed["id"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
