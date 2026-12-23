#!/usr/bin/env python3
"""Chinese text for the Musk plan app, kept in a cache keyed by the English text,
so a daily run only translates sentences that are new.

  python3 -I zh.py todo  <edition.json> [more editions...] <todo.json>
      lists every English string that has no Chinese yet -> todo.json
      ([{"en": "...", "zh": ""}, ...]); prints how many.
  python3 -I zh.py merge <todo.json>
      checks the filled-in "zh" fields and adds them to the cache.
  python3 -I zh.py missing <edition.json>
      prints how many strings of that edition still lack Chinese.

Rules for translators: Simplified Chinese, plain words; keep <b>…</b> and <i>…</i>
around the same words; keep numbers, $ amounts, dates and names (Tesla, SpaceX,
Starship, Grok, SPCX, TSLA, FSD …) as they are; no links.
"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "zh_cache.json")


def load_cache():
    return json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}


def strings(ed):
    out = [ed.get("headline", ""), ed.get("scoreboard_note", ""), ed.get("promise_note", "")]
    out += ed.get("changed", []) + ed.get("thirty", []) + ed.get("connects", [])
    st = ed.get("story", {})
    out += [st.get("title", ""), st.get("subtitle", "")] + st.get("paras", [])
    out += [n["text"] for n in ed.get("news", [])]
    for c in ed.get("companies", []):
        out.append(c.get("intro", ""))
        for p in c["plans"]:
            out += [p["name"], p["text"]]
    out += [t["text"] for t in ed.get("trends", [])]
    for n in ed.get("numbers", []):
        out += [n["text"]]
    for w in ed.get("watch", []):
        out += [w["when"], w["text"]]
    for c in ed.get("caution", []):
        out += [c["title"], c["text"]]
    seen, res = set(), []
    for s in out:
        if s and s not in seen:
            seen.add(s)
            res.append(s)
    return res


def tags(s):
    return (s.count("<b>"), s.count("</b>"), s.count("<i>"), s.count("</i>"))


def main():
    cmd = sys.argv[1]
    cache = load_cache()
    if cmd == "todo":
        eds, out = sys.argv[2:-1], sys.argv[-1]
        todo, seen = [], set()
        for e in eds:
            for s in strings(json.load(open(e, encoding="utf-8"))):
                if s not in cache and s not in seen:
                    seen.add(s)
                    todo.append({"en": s, "zh": ""})
        json.dump(todo, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("%d strings need Chinese -> %s" % (len(todo), out))
    elif cmd == "merge":
        todo = json.load(open(sys.argv[2], encoding="utf-8"))
        bad = 0
        for t in todo:
            en, zh = t.get("en", ""), (t.get("zh") or "").strip()
            if not zh:
                bad += 1
                print("EMPTY:", en[:70])
                continue
            if re.search(r"https?://|www\.", zh):
                bad += 1
                print("LINK NOT ALLOWED:", en[:70])
                continue
            if tags(en) != tags(zh):
                zh = re.sub(r"</?[bi]>", "", zh)  # keep the text, drop unbalanced bold
            zh = re.sub(r"<(?!/?[bi]>)[^>]*>", "", zh)
            cache[en] = zh
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
        print("cache now %d entries; %d skipped" % (len(cache), bad))
        sys.exit(1 if bad else 0)
    elif cmd == "missing":
        ed = json.load(open(sys.argv[2], encoding="utf-8"))
        miss = [s for s in strings(ed) if s not in cache]
        print(len(miss))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
