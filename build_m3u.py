#!/usr/bin/env python3
"""Build channels.m3u from the free public Famelack channel data."""
import json
import urllib.request
from collections import Counter

ROOT = "https://data.famelack.com/tv"
CATS = "animation auto business classic comedy cooking culture documentary education entertainment family kids legislative lifestyle movies music news outdoor relax religious science series shop show sports top-news travel weather".split()
PRIORITY = ["sports", "kids", "movies", "series", "animation", "news", "top-news", "documentary", "music", "comedy", "family", "entertainment", "science", "lifestyle", "religion", "religious", "cooking", "culture", "education", "travel", "weather", "business", "auto", "classic", "show", "shop", "outdoor", "relax", "legislative"]
LABEL = {"top-news": "Top News", "religious": "Religious", "kids": "Kids", "sports": "Sports"}


# Known wrong language tags in the Famelack data: nanoid -> real audio languages.
LANG_FIX = {"0lVBw32w9JPjcN": ["urd"]}  # Cartoon Network (PK) plays Urdu audio

DROP_ENGLISH = {"IN", "PK", "BD", "LK", "NP", "BT", "MV", "TH", "ID", "VN", "MY", "KH", "LA", "MM"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def label(c):
    return LABEL.get(c, c.capitalize())


def main():
    all_items = get(f"{ROOT}/categories/all.json")
    try:
        lang_meta = get(f"{ROOT}/languages_metadata.json")
    except Exception as e:
        print("no languages metadata", e)
        lang_meta = {}
    cats_of = {}
    for c in CATS:
        try:
            items = get(f"{ROOT}/categories/{c}.json")
        except Exception as e:
            print("skip", c, e)
            continue
        for x in items:
            cats_of.setdefault(x["nanoid"], []).append(c)

    rows = []
    for x in all_items:
        streams = (x.get("sources") or {}).get("streams") or []
        streams = [s for s in streams if s.startswith("http")]
        if not streams:
            continue
        cs = cats_of.get(x["nanoid"], [])
        picked = next((c for c in PRIORITY if c in cs), None)
        group = label(picked) if picked else "Other"
        langs = []
        codes = list(x.get("languages") or [])
        fix = LANG_FIX.get(x["nanoid"])
        if fix:
            codes = fix
        # Local channels in these countries are often tagged English next to their
        # real local language, but they play local audio. Drop the English tag.
        elif "eng" in codes and len(codes) > 1 and (x.get("country") or "").upper() in DROP_ENGLISH:
            codes = [c for c in codes if c != "eng"]
        for code in codes:
            name = (lang_meta.get(code) or {}).get("name") or code
            if name not in langs:
                langs.append(name)
        rows.append({"id": x["nanoid"], "name": x["name"].strip(), "country": (x.get("country") or "").upper(), "group": group, "langs": langs, "streams": streams})

    dup = Counter((r["name"], r["group"]) for r in rows)
    for r in rows:
        if dup[(r["name"], r["group"])] > 1 and r["country"]:
            r["name"] = f"{r['name']} ({r['country']})"

    order = ["Kids", "Sports", "Movies", "Series", "Animation", "News", "Top News", "Documentary", "Music", "Comedy", "Family", "Entertainment", "Other"]
    rows.sort(key=lambda r: (order.index(r["group"]) if r["group"] in order else len(order), r["name"].lower()))

    out = ["#EXTM3U"]
    for r in rows:
        lang = ";".join(r["langs"])
        out.append(f'#EXTINF:-1 tvg-id="{r["id"]}" tvg-country="{r["country"]}" tvg-language="{lang}" group-title="{r["group"]}",{r["name"]}')
        out.append(r["streams"][0])
    open("channels.m3u", "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("channels", len(rows), "lines", len(out))
    for g in order:
        n = sum(1 for r in rows if r["group"] == g)
        if n:
            print(f"  {g}: {n}")


if __name__ == "__main__":
    main()
