#!/usr/bin/env python3
"""Build the Musk Master-Plan app (English + Chinese) from its SQLite archive.

Usage: python3 -I build.py <app_folder>

Writes index.html (newest edition), archive/<id>.html (every edition),
editions.json (date picker) and renames the service-worker cache.
Chinese comes from ../zh_cache.json (English text -> Chinese); anything missing
shows in English and is listed as a WARNING, so a missing translation never breaks a build."""
import json, sys, html, re, pathlib, datetime, sqlite3

TOOLS = pathlib.Path(__file__).resolve().parent
ROOT = TOOLS.parent
TEMPLATE = (TOOLS / "template.html").read_text(encoding="utf-8")
CACHE_P = ROOT / "zh_cache.json"
ZH = json.loads(CACHE_P.read_text(encoding="utf-8")) if CACHE_P.exists() else {}
MYT = datetime.timezone(datetime.timedelta(hours=8))
e = html.escape
MISSING = set()

ORDER = ["achieved", "live", "progress", "delayed", "abandoned"]
SNAME = {"achieved": ("✔ Achieved", "✔ 已实现"), "live": ("▲ Live & scaling", "▲ 已上线·扩张中"),
         "progress": ("● In progress", "● 进行中"), "delayed": ("⏳ Delayed", "⏳ 已延误"),
         "abandoned": ("✖ Abandoned / failed", "✖ 放弃 / 失败")}
SSHORT = {"achieved": ("Achieved", "已实现"), "live": ("Live", "已上线"), "progress": ("In progress", "进行中"),
          "delayed": ("Delayed", "已延误"), "abandoned": ("Abandoned", "放弃")}
SKEY = {"achieved": ("done as promised, even if late", "按承诺完成，即使迟了"),
        "live": ("working, but smaller than promised", "已运作，但规模小于承诺"),
        "progress": ("being built; no promised date missed yet", "正在建设，尚未错过承诺日期"),
        "delayed": ("a promised date has passed", "承诺日期已过"),
        "abandoned": ("dropped, missed for good, or lost", "已放弃、彻底错过或失败")}
CONAME = {"Tesla": "特斯拉", "SpaceX": "SpaceX", "xAI & X": "xAI 与 X", "Neuralink": "Neuralink",
          "Boring Co": "Boring 公司", "Politics": "政治"}
NEWSCOL = {"SPACEX": "#257de0", "TESLA": "#ec4647", "XAI & X": "#3a3a3a", "NEURALINK": "#6a4ce2",
           "BORING CO": "#e5671f", "POLITICS": "#8e939c", "STARLINK": "#00a884"}
NEWSZH = {"SPACEX": "SpaceX", "TESLA": "特斯拉", "XAI & X": "xAI 与 X", "NEURALINK": "Neuralink",
          "BORING CO": "Boring 公司", "POLITICS": "政治", "STARLINK": "Starlink", "MUSK": "马斯克"}
CHART_TITLES = {"scoreboard.png": ("📊 The scoreboard", "📊 记分板"),
                "promises.png": ("⏰ Promise vs. reality", "⏰ 承诺与现实"),
                "trend_tesla.png": ("🚗 Tesla cars delivered per year", "🚗 特斯拉每年交付量"),
                "trend_spacex.png": ("🚀 SpaceX Falcon launches per year", "🚀 SpaceX Falcon 每年发射次数"),
                "trend_starlink.png": ("🛰️ Starlink customers", "🛰️ Starlink 用户数"),
                "trend_neuralink.png": ("🧠 Neuralink: people implanted", "🧠 Neuralink 植入人数")}
WD = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def T(en, zh):
    return f'<span class="en">{en}</span><span class="zh">{zh}</span>'


def tr(s):
    """mini-html English -> bilingual span pair (both already safe mini-html)."""
    if not s:
        return ""
    z = ZH.get(s)
    if z is None:
        MISSING.add(s)
        z = s
    return T(s, z)


def slug(name):
    s = re.sub(r"<[^>]+>", "", name).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:48]


def strip(s):
    return re.sub(r"<[^>]+>", "", s or "")


def safe_url(u):
    if not isinstance(u, str) or not u.startswith("https://") or any(c in u for c in ' "<>\\\'') or "@" in u.split("/")[2]:
        return None
    host = u.split("/")[2].lower()
    if any(host == h or host.endswith("." + h) for h in ("google.com", "bit.ly", "t.co", "lnkd.in")):
        return None
    return u


def host_name(u):
    h = u.split("/")[2].lower()
    return h[4:] if h.startswith("www.") else h


def src_btns(urls):
    out = []
    for i, u in enumerate(urls or []):
        u = safe_url(u)
        if u:
            out.append(f'<a class="sbtn lbtn" href="{e(u)}" target="_blank" rel="noopener noreferrer">'
                       f'{T("Source", "来源")}: {e(host_name(u))} ↗</a>')
    return "".join(out)


def ed_label(d):
    dt = datetime.date.fromisoformat(d["date"])
    zh = f'第{d["number"]}期 · {dt.year}年{dt.month}月{dt.day}日 {WD[dt.weekday()]}'
    return T(e(d["edition_label"]), zh)


def modal(mid, label, title, body, extra=""):
    return (f'<div class="modal" id="{mid}"><div class="sheet"><a class="x" href="#_" aria-label="Close">×</a>'
            f'<div class="label">{label}</div><div class="mt">{title}</div><div class="mb">{body}</div>{extra}'
            f'<div class="mbtns"><a class="sbtn" href="#_">{T("Close", "关闭")}</a></div></div></div>')


def sbar(counts):
    tot = sum(counts.get(k, 0) for k in ORDER) or 1
    return "".join(f'<div class="st-{k}" style="background:var(--s);width:{counts.get(k,0)*100/tot:.2f}%"></div>'
                   for k in ORDER if counts.get(k))


def build_page(d, eds, history, prev, P, is_latest):
    counts = d["counts"]
    total = sum(counts.get(k, 0) for k in ORDER)
    done = counts.get("achieved", 0) + counts.get("live", 0)
    rep = {}
    rep["P"] = P
    rep["CUR_ID"] = d["id"]
    rep["EDLABEL"] = ed_label(d)
    rep["HEADLINE"] = tr(d["headline"])
    rep["CHIPS"] = "".join(f'<span class="chip st-{k}"><i style="background:var(--s)"></i>{T(SSHORT[k][0], SSHORT[k][1])} {counts.get(k,0)}</span>' for k in ORDER)
    rep["SBAR"] = sbar(counts)
    rep["SCORELINE"] = T(f"{done} of {total} plans done or live ({round(done*100/max(total,1))}%)",
                         f"{total} 个计划中 {done} 个已完成或已上线（{round(done*100/max(total,1))}%）")
    rep["BANNER"] = "" if is_latest else (f'<a class="oldbar" href="{P}index.html">'
                                          + T(f"📅 You are reading #{d['number']} ({d['date']}). Tap for the newest edition →",
                                              f"📅 你正在看第{d['number']}期（{d['date']}）。点此查看最新一期 →") + "</a>")
    rep["CHANGED"] = "".join(f"<li>{tr(x)}</li>" for x in d.get("changed", []))
    # status moves computed from the archive (vs previous edition)
    moves = []
    if prev:
        pst = {slug(p["name"]): p["status"] for c in prev["companies"] for p in c["plans"]}
        for c in d["companies"]:
            for p in c["plans"]:
                s0 = pst.get(slug(p["name"]))
                if s0 and s0 != p["status"]:
                    moves.append(f'<div class="small" style="margin-top:6px">{tr(p["name"])}: '
                                 f'<span class="spill st-{s0}">{T(*SSHORT[s0])}</span> → <span class="spill st-{p["status"]}">{T(*SSHORT[p["status"]])}</span></div>')
    rep["STATUSMOVES"] = "".join(moves)
    rep["THIRTY"] = "".join(f"<li>{tr(x)}</li>" for x in d.get("thirty", []))
    st = d.get("story", {})
    stt = st.get("title", "")
    rep["STORYTITLE"] = T(stt[:1].upper() + stt[1:], ZH.get(stt, stt)) if stt else ""
    rep["STORYSUB"] = tr(st.get("subtitle", ""))
    modals = [modal("story", "📖 " + T("Story of the day", "今日故事"), tr(st.get("title", "")),
                    f'<div class="small" style="margin-bottom:10px">{tr(st.get("subtitle",""))}</div>'
                    + "".join(f"<p>{tr(p)}</p>" for p in st.get("paras", [])))]
    # recent + archive
    def erow(x, cur):
        href = f"{P}index.html" if x["id"] == eds[0]["id"] else f"{P}archive/{x['id']}.html"
        c = x["counts"]
        dots = "".join(f'<span class="st-{k}" style="font-size:11px;font-weight:800;color:var(--s);margin-left:5px">{c.get(k,0)}</span>' for k in ORDER)
        return (f'<a class="row{" cur" if cur else ""}" href="{href}"><span class="h"><span class="d">#{x["number"]} · {x["date"]}</span><br>'
                f'{tr(x["headline"])}</span><span style="white-space:nowrap">{dots}</span></a>')
    rep["RECENT"] = "".join(erow(x, x["id"] == d["id"]) for x in eds[:4])
    rep["ARCHIVE"] = "".join(erow(x, x["id"] == d["id"]) for x in eds)
    rep["COUNT"] = str(len(eds))
    # plans
    prev_plans = {slug(p["name"]): p for c in prev["companies"] for p in c["plans"]} if prev else {}
    rep["FILTERS"] = (f'<button type="button" class="on" data-f="all">{T("All", "全部")} {total}</button>'
                      + "".join(f'<button type="button" data-f="{k}">{T(*SSHORT[k])} {counts.get(k,0)}</button>' for k in ORDER))
    blocks = []
    for c in d["companies"]:
        cc = {}
        for p in c["plans"]:
            cc[p["status"]] = cc.get(p["status"], 0) + 1
        items = []
        for p in c["plans"]:
            sl = slug(p["name"])
            mid = "plan-" + sl
            badge = ""
            pp = prev_plans.get(sl)
            if prev and not pp:
                badge = f'<span class="badge chg">{T("NEW", "新")}</span>'
            elif pp and pp["status"] != p["status"]:
                badge = f'<span class="badge chg">{T("STATUS CHANGED", "状态变化")}</span>'
            elif pp and pp["text"] != p["text"]:
                badge = f'<span class="badge">{T("UPDATED", "有更新")}</span>'
            items.append(f'<a class="plan st-{p["status"]}" data-s="{p["status"]}" href="#{mid}"><span class="spill">{T(*SNAME[p["status"]])}</span>{badge}'
                         f'<div class="pn">{tr(p["name"])}</div><div class="clamp">{tr(p["text"])}</div></a>')
            hist = history.get(sl, [])
            hh = "".join(f'<span class="st-{s}"><i></i>#{n} {T(SSHORT[s][0], SSHORT[s][1])}</span>' for n, s in hist)
            extra = (f'<div class="small" style="margin-top:12px">{T("Status in each saved edition", "历次状态")}</div><div class="hist">{hh}</div>'
                     + (f'<div class="mbtns">{src_btns(p.get("urls"))}</div>' if p.get("urls") else ""))
            modals.append(modal(mid, f'{T(e(c["name"]), CONAME.get(c["name"], e(c["name"])))} · <span class="st-{p["status"]}"><span class="spill">{T(*SNAME[p["status"]])}</span></span>',
                                tr(p["name"]), f"<p>{tr(p['text'])}</p>", extra))
        blocks.append(f'<div class="cosec"><div class="co"><b>{T(e(c["name"]), CONAME.get(c["name"], e(c["name"])))}</b>'
                      f'<span class="small">{T(f"{len(c["plans"])} plans", f"{len(c["plans"])} 个计划")}</span></div>'
                      f'<div class="mini">{sbar(cc)}</div><div class="coint">{tr(c.get("intro",""))}</div>{"".join(items)}</div>')
    rep["PLANS"] = "".join(blocks)
    # news
    nb = []
    for i, n in enumerate(d.get("news", [])):
        tag = n["company"].upper()
        col = NEWSCOL.get(tag, "#6a4ce2")
        tagh = T(e(n["company"]), NEWSZH.get(tag, e(n["company"])))
        nb.append(f'<a class="card ncard" href="#news-{i}" style="border-left:5px solid {col}"><div class="ntag" style="color:{col}">{tagh}</div>'
                  f'<div class="body" style="margin-top:4px">{tr(n["text"])}</div><div class="more">{T("Details and sources ›", "详情与来源 ›")}</div></a>')
        modals.append(modal(f"news-{i}", f'<span style="color:{col}">{tagh}</span>', "", f"<p>{tr(n['text'])}</p>",
                            f'<div class="mbtns">{src_btns(n.get("urls"))}</div>' if n.get("urls") else
                            f'<div class="small">{T("No link given in the email.", "邮件未附链接。")}</div>'))
    rep["NEWS"] = "".join(nb) or f'<div class="card">{T("No news in this edition.", "本期没有新闻。")}</div>'
    srcs = []
    for s in d.get("sources", []):
        u = safe_url(s.get("url"))
        if u:
            srcs.append(f'<a href="{e(u)}" target="_blank" rel="noopener noreferrer">{e(s["title"])} ↗</a>')
    rep["SOURCES"] = "".join(srcs) or f'<div class="small">{T("None listed.", "未列出。")}</div>'
    # charts
    imgdir = f"{P}img/{d['id']}/"
    have = d.get("_charts", set())
    ch = []
    def chart(name, note):
        if name not in have:
            return ""
        return (f'<div class="card"><h2>{T(*CHART_TITLES[name])}</h2><img class="chart" loading="lazy" src="{imgdir}{name}" alt="{name}">'
                + (f'<div class="body" style="margin-top:8px">{tr(note)}</div>' if note else "") + "</div>")
    ch.append(chart("scoreboard.png", d.get("scoreboard_note")))
    ch.append(chart("promises.png", d.get("promise_note")))
    for t in d.get("trends", []):
        if t["img"] in CHART_TITLES:
            ch.append(chart(t["img"], t["text"]))
    if not any(ch):
        ch.append(f'<div class="card"><div class="body">{tr(d.get("scoreboard_note",""))}</div><div class="body" style="margin-top:8px">{tr(d.get("promise_note",""))}</div>'
                  f'<div class="small" style="margin-top:8px">{T("Charts were not saved for this edition.", "这一期没有保存图表。")}</div></div>')
    rep["CHARTS"] = "".join(ch)
    eco = f'<img class="chart" loading="lazy" src="{imgdir}ecosystem.png" alt="ecosystem" style="margin-bottom:10px">' if "ecosystem.png" in have else ""
    rep["ECO"] = (f'<div class="card"><h2>🔗 {T("How it all connects", "公司之间如何关联")}</h2>{eco}<ol style="padding-left:20px;margin:0">'
                  + "".join(f'<li style="margin:7px 0;font-size:15px">{tr(x)}</li>' for x in d.get("connects", [])) + "</ol></div>")
    rep["KEY"] = "".join(f'<p><span class="st-{k}"><span class="spill">{T(*SNAME[k])}</span></span> {T(*SKEY[k])}</p>' for k in ORDER)
    rep["NUMBERS"] = "".join(f'<div class="num"><div class="v">{e(n["value"])}</div><div class="t">{tr(n["text"])}</div></div>' for n in d.get("numbers", []))
    rep["WATCH"] = "".join(f'<div class="ev"><div class="w">{tr(w["when"])}</div><div class="body">{tr(w["text"])}</div></div>' for w in d.get("watch", []))
    rep["CAUTION"] = "".join(f'<div class="cz"><b>{tr(c["title"])}</b><span class="body">{tr(c["text"])}</span></div>' for c in d.get("caution", []))
    rep["MODALS"] = "".join(modals)
    rep["BUILT"] = datetime.datetime.now(MYT).strftime("%d %b %Y %H:%M")
    page = TEMPLATE
    for k, v in rep.items():
        page = page.replace("{{" + k + "}}", v)
    left = re.findall(r"\{\{[A-Z_0-9]+\}\}", page)
    if left:
        sys.exit(f"unfilled placeholders: {set(left)}")
    return page


def main():
    app = pathlib.Path(sys.argv[1])
    con = sqlite3.connect(str(app / "musk.db"))
    rows = con.execute("SELECT id, data_json FROM editions ORDER BY date DESC, number DESC").fetchall()
    if not rows:
        sys.exit("no editions in musk.db")
    datas = [json.loads(r[1]) for r in rows]
    for d in datas:
        folder = app / "img" / d["id"]
        d["_charts"] = {p.name for p in folder.glob("*.png")} if folder.exists() else set()
    eds = [{"id": d["id"], "date": d["date"], "number": d["number"], "headline": d["headline"], "counts": d["counts"]} for d in datas]
    # status history per plan, oldest first
    history = {}
    for d in reversed(datas):
        for c in d["companies"]:
            for p in c["plans"]:
                history.setdefault(slug(p["name"]), []).append((d["number"], p["status"]))
    (app / "archive").mkdir(exist_ok=True)
    for i, d in enumerate(datas):
        prev = datas[i + 1] if i + 1 < len(datas) else None
        sub_hist = {}
        for k, v in history.items():
            sub_hist[k] = [x for x in v if x[0] <= d["number"]]
        page = build_page(d, eds, sub_hist, prev, "../", False)
        (app / "archive" / f"{d['id']}.html").write_text(page, encoding="utf-8")
    latest = build_page(datas[0], eds, history, datas[1] if len(datas) > 1 else None, "", True)
    (app / "index.html").write_text(latest, encoding="utf-8")
    (app / "editions.json").write_text(json.dumps([{"id": x["id"], "date": x["date"], "number": x["number"]} for x in eds]), encoding="utf-8")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M")
    (app / "sw.js").write_text(
        "// Network first, so each new edition shows as soon as you're online; cached copy offline.\n"
        f"const CACHE='musk-plan-{stamp}';\n"
        "self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(CACHE).then(c=>c.addAll(['./','index.html','manifest.json','editions.json']).catch(()=>{})));});\n"
        "self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));});\n"
        "self.addEventListener('fetch',e=>{if(e.request.method!=='GET'||!e.request.url.startsWith(self.location.origin))return;e.respondWith(fetch(e.request).then(r=>{const cp=r.clone();caches.open(CACHE).then(c=>c.put(e.request,cp));return r;}).catch(()=>caches.match(e.request).then(r=>r||caches.match('index.html'))));});\n",
        encoding="utf-8")
    if MISSING:
        print(f"WARNING: {len(MISSING)} strings have no Chinese yet (shown in English). Run zh.py todo/merge.")
    print(f"built index.html ({datas[0]['id']}, #{datas[0]['number']}) + {len(datas)} archive pages")


if __name__ == "__main__":
    main()
