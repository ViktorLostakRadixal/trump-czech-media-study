# -*- coding: utf-8 -*-
"""
Collects a reproducible multi-outlet media corpus covering Donald Trump (2024-2026)
plus a house-style control corpus for other politicians (Babiš, Fiala, Putin, Biden).

Sources:
- Google News RSS (public, event- & year-stratified queries across 12 CZ + 7 foreign + 4 agency outlets)
- Alarm (a2larm.cz) public WordPress REST API (since Google News RSS returns 0 for a2larm.cz)
- Direct public RSS feeds (ČTK, iDNES, Novinky, ČT24, iROZHLAS, Blisty, PL, BBC, Fox News, Spiegel, NZZ)
- Guardian Open Platform API (test key for headline + trailText metadata)

Strictly no paywall bypassing, no CAPTCHA solving, no unauthorized scraping.
"""

from __future__ import annotations

import csv
import email.utils
import html
import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import bs4
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) TeletnikMediaStudy/1.0"}

OUTLETS = {
    # Reference agencies
    "ctk": {"name": "ČTK (České noviny)", "domain": "ceskenoviny.cz", "lang": "cs", "group": "agency_cz", "genre_default": "news", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "reuters": {"name": "Reuters", "domain": "reuters.com", "lang": "en", "group": "agency_intl", "genre_default": "news", "hl": "en-US", "gl": "US", "ceid": "US:en", "paywall": "soft_reg"},
    "apnews": {"name": "AP News", "domain": "apnews.com", "lang": "en", "group": "agency_intl", "genre_default": "news", "hl": "en-US", "gl": "US", "ceid": "US:en", "paywall": "free"},
    "afp_france24": {"name": "AFP / France 24", "domain": "france24.com", "lang": "en", "group": "agency_intl", "genre_default": "news", "hl": "en-US", "gl": "US", "ceid": "US:en", "paywall": "free"},
    # Czech editorial panel (12)
    "ct24": {"name": "ČT24", "domain": "ct24.ceskatelevize.cz", "lang": "cs", "group": "cz_public", "genre_default": "news", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "irozhlas": {"name": "iROZHLAS.cz", "domain": "irozhlas.cz", "lang": "cs", "group": "cz_public", "genre_default": "news", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "idnes": {"name": "iDNES.cz", "domain": "idnes.cz", "lang": "cs", "group": "cz_mainstream", "genre_default": "news", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "freemium"},
    "novinky": {"name": "Novinky.cz", "domain": "novinky.cz", "lang": "cs", "group": "cz_mainstream", "genre_default": "news", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "seznamzpravy": {"name": "Seznam Zprávy", "domain": "seznamzpravy.cz", "lang": "cs", "group": "cz_mainstream", "genre_default": "news", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "hn": {"name": "Hospodářské noviny", "domain": "hn.cz", "lang": "cs", "group": "cz_quality_sub", "genre_default": "mixed", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "hard"},
    "denikn": {"name": "Deník N", "domain": "denikn.cz", "lang": "cs", "group": "cz_quality_sub", "genre_default": "mixed", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "hard"},
    "blisty": {"name": "Britské listy", "domain": "blisty.cz", "lang": "cs", "group": "cz_opinion_left", "genre_default": "commentary", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "alarm": {"name": "Alarm (a2larm.cz)", "domain": "a2larm.cz", "lang": "cs", "group": "cz_opinion_left", "genre_default": "commentary", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "referendum": {"name": "Deník Referendum", "domain": "denikreferendum.cz", "lang": "cs", "group": "cz_opinion_left", "genre_default": "commentary", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    "echo24": {"name": "Echo24.cz", "domain": "echo24.cz", "lang": "cs", "group": "cz_opinion_right", "genre_default": "mixed", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "freemium"},
    "parlamentnilisty": {"name": "Parlamentní listy", "domain": "parlamentnilisty.cz", "lang": "cs", "group": "cz_alt_right", "genre_default": "mixed", "hl": "cs", "gl": "CZ", "ceid": "CZ:cs", "paywall": "free"},
    # Foreign editorial panel (7)
    "bbc": {"name": "BBC News", "domain": "bbc.com", "lang": "en", "group": "intl_public", "genre_default": "news", "hl": "en-GB", "gl": "GB", "ceid": "GB:en", "paywall": "free"},
    "guardian": {"name": "The Guardian", "domain": "theguardian.com", "lang": "en", "group": "intl_left_center", "genre_default": "mixed", "hl": "en-GB", "gl": "GB", "ceid": "GB:en", "paywall": "free"},
    "nyt": {"name": "New York Times", "domain": "nytimes.com", "lang": "en", "group": "intl_left_center", "genre_default": "mixed", "hl": "en-US", "gl": "US", "ceid": "US:en", "paywall": "hard"},
    "spiegel": {"name": "Der Spiegel", "domain": "spiegel.de", "lang": "de", "group": "intl_de_center_left", "genre_default": "mixed", "hl": "de", "gl": "DE", "ceid": "DE:de", "paywall": "freemium"},
    "wsj": {"name": "Wall Street Journal", "domain": "wsj.com", "lang": "en", "group": "intl_right_center", "genre_default": "mixed", "hl": "en-US", "gl": "US", "ceid": "US:en", "paywall": "hard"},
    "nzz": {"name": "Neue Zürcher Zeitung", "domain": "nzz.ch", "lang": "de", "group": "intl_de_center_right", "genre_default": "mixed", "hl": "de", "gl": "CH", "ceid": "CH:de", "paywall": "soft"},
    "foxnews": {"name": "Fox News", "domain": "foxnews.com", "lang": "en", "group": "intl_right", "genre_default": "mixed", "hl": "en-US", "gl": "US", "ceid": "US:en", "paywall": "free"},
}

CZ_QUERIES = [
    ("general_recent", "Trump"),
    ("general_2024", "Trump 2024"),
    ("general_2025", "Trump 2025"),
    ("general_2026", "Trump 2026"),
    ("C1_G20_ODESA_CRIMEA", "Trump Oděsa OR Odesa OR Krym G20"),
    ("C2_BLOODBATH", "Trump \"krvavá lázeň\" OR bloodbath OR automobilky"),
    ("C3_SPRINGFIELD_DOGS", "Trump Springfield psy OR kočky OR mazlíčci"),
    ("C4_CHENEY_BARRELS", "Trump \"Liz Cheney\" OR Cheneyová"),
    ("C5_GREENLAND_PANAMA", "Trump Grónsko OR Panama vojenská"),
    ("C6_DICTATOR_ELECTIONS", "Trump Zelenskyj diktátor"),
    ("C7_OVAL_OFFICE_CARDS", "Trump Zelenskyj Bílý dům OR karty"),
    ("C8_NRCC_TARIFFS", "Trump cla \"zadek\" OR \"podlézají\" OR \"škemrají\" OR \"Liberation Day\""),
    ("C9_UN_AND_PAPER_TIGER_PAIR", "Trump \"papírový tygr\" OR (Trump OSN podvod Evropa)"),
]

EN_QUERIES = [
    ("general_recent", "Trump"),
    ("general_2024", "Trump 2024"),
    ("general_2025", "Trump 2025"),
    ("general_2026", "Trump 2026"),
    ("C1_G20_ODESA_CRIMEA", "Trump Odesa OR Odessa OR Crimea G20"),
    ("C2_BLOODBATH", "Trump bloodbath auto industry"),
    ("C3_SPRINGFIELD_DOGS", "Trump Springfield eating dogs pets"),
    ("C4_CHENEY_BARRELS", "Trump Liz Cheney barrels rifles"),
    ("C5_GREENLAND_PANAMA", "Trump Greenland Panama military force"),
    ("C6_DICTATOR_ELECTIONS", "Trump Zelensky dictator without elections"),
    ("C7_OVAL_OFFICE_CARDS", "Trump Zelensky Oval Office cards"),
    ("C8_NRCC_TARIFFS", "Trump tariffs kissing ass NRCC"),
    ("C9_UN_AND_PAPER_TIGER_PAIR", "Trump Ukraine \"paper tiger\" OR (Trump UN \"con job\" hell)"),
]

DE_QUERIES = [
    ("general_recent", "Trump"),
    ("general_2024", "Trump 2024"),
    ("general_2025", "Trump 2025"),
    ("general_2026", "Trump 2026"),
    ("C1_G20_ODESA_CRIMEA", "Trump Odessa OR Krim G20"),
    ("C2_BLOODBATH", "Trump Blutbad Autoindustrie"),
    ("C3_SPRINGFIELD_DOGS", "Trump Springfield Hunde Katzen"),
    ("C4_CHENEY_BARRELS", "Trump Liz Cheney Gewehre"),
    ("C5_GREENLAND_PANAMA", "Trump Grönland Panama Militär"),
    ("C6_DICTATOR_ELECTIONS", "Trump Selenskyj Diktator"),
    ("C7_OVAL_OFFICE_CARDS", "Trump Selenskyj Weißes Haus Karten"),
    ("C8_NRCC_TARIFFS", "Trump Zölle Arsch küssen OR anflehen"),
    ("C9_UN_AND_PAPER_TIGER_PAIR", "Trump Papiertiger Ukraine OR (Trump UNO Klimawandel Schwindel)"),
]

DIRECT_RSS = {
    "ctk": "https://www.ceskenoviny.cz/sluzby/rss/zpravy.php",
    "idnes": "https://servis.idnes.cz/rss.aspx?c=zpravodaj",
    "novinky": "https://www.novinky.cz/rss",
    "ct24": "https://ct24.ceskatelevize.cz/rss/hlavni-zpravy",
    "irozhlas": "https://www.irozhlas.cz/rss/irozhlas",
    "blisty": "https://www.blisty.cz/feed/",
    "parlamentnilisty": "https://www.parlamentnilisty.cz/export/rss.aspx",
    "bbc": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "foxnews": "https://moxie.foxnews.com/google-publisher/politics.xml",
    "spiegel": "https://www.spiegel.de/thema/donald_trump/index.rss",
    "nzz": "https://www.nzz.ch/international.rss",
}

CONTROL_POLITICIANS = {
    "Babis": ["ctk", "ct24", "irozhlas", "idnes", "novinky", "seznamzpravy", "hn", "denikn", "echo24", "parlamentnilisty", "referendum", "blisty"],
    "Fiala": ["ctk", "ct24", "irozhlas", "idnes", "novinky", "seznamzpravy", "hn", "denikn", "echo24", "parlamentnilisty", "referendum", "blisty"],
    "Putin": ["ctk", "ct24", "irozhlas", "idnes", "novinky", "seznamzpravy", "hn", "denikn", "echo24", "parlamentnilisty", "referendum", "blisty"],
    "Biden": ["ctk", "ct24", "irozhlas", "idnes", "novinky", "seznamzpravy", "hn", "denikn", "echo24", "parlamentnilisty", "referendum", "blisty"],
}


def strip_outlet_suffix(title: str, outlet_name: str) -> str:
    if not title:
        return ""
    title = html.unescape(title).strip()
    # Google News appends " - Outlet Name"
    parts = re.split(r"\s+-\s+(?=[^-]+$)", title)
    if len(parts) == 2 and len(parts[1]) < 40:
        return parts[0].strip()
    return title


def parse_pubdate(pub_str: str) -> str:
    if not pub_str:
        return ""
    try:
        dt = email.utils.parsedate_to_datetime(pub_str)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        m = re.search(r"\d{4}-\d{2}-\d{2}", pub_str)
        return m.group(0) if m else ""


def clean_html_text(raw: str) -> str:
    if not raw:
        return ""
    txt = bs4.BeautifulSoup(html.unescape(raw), "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", txt).strip()


def fetch_gnews(domain: str, query: str, hl: str, gl: str, ceid: str, retries: int = 1) -> list[dict]:
    q = urllib.parse.quote(f"site:{domain} {query}")
    url = f"https://news.google.com/rss/search?q={q}&hl={hl}&gl={gl}&ceid={ceid}"
    for attempt in range(retries + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            if r.status_code != 200:
                time.sleep(0.3)
                continue
            root = ET.fromstring(r.content)
            out = []
            for item in root.findall("./channel/item"):
                out.append({
                    "raw_title": item.findtext("title") or "",
                    "pub_date": parse_pubdate(item.findtext("pubDate") or ""),
                    "url": item.findtext("link") or "",
                    "lead": "",
                    "source_feed": "google_news_rss",
                })
            return out
        except Exception:
            time.sleep(0.3)
    return []


def fetch_direct_rss(outlet_id: str, url: str) -> list[dict]:
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.content)
        out = []
        for item in root.findall(".//item"):
            title = clean_html_text(item.findtext("title") or "")
            desc = clean_html_text(item.findtext("description") or "")
            if not re.search(r"trump|babis|babiš|fiala|putin|biden", f"{title} {desc}", re.I):
                continue
            out.append({
                "raw_title": title,
                "pub_date": parse_pubdate(item.findtext("pubDate") or ""),
                "url": item.findtext("link") or "",
                "lead": desc[:500],
                "source_feed": "direct_rss",
            })
        return out
    except Exception:
        return []


def fetch_alarm_wp() -> list[dict]:
    out = []
    # Fetch Trump & control politicians from Alarm WP REST API
    for term in ["Trump", "Babiš", "Fiala", "Putin", "Biden"]:
        for page in (1, 2):
            url = f"https://a2larm.cz/wp-json/wp/v2/posts?search={urllib.parse.quote(term)}&per_page=100&page={page}"
            try:
                r = requests.get(url, headers=HEADERS, timeout=15)
                if r.status_code != 200:
                    break
                posts = r.json()
                if not posts:
                    break
                for p in posts:
                    t = clean_html_text(p.get("title", {}).get("rendered", ""))
                    ex = clean_html_text(p.get("excerpt", {}).get("rendered", ""))
                    body_txt = clean_html_text(p.get("content", {}).get("rendered", ""))
                    if term.lower() not in f"{t} {ex} {body_txt}".lower():
                        continue
                    out.append({
                        "raw_title": t,
                        "pub_date": (p.get("date") or "")[:10],
                        "url": p.get("link") or "",
                        "lead": ex[:500],
                        "source_feed": "wp_rest_api",
                        "matched_term": term,
                    })
                if len(posts) < 100:
                    break
            except Exception:
                break
    return out


def fetch_guardian_api() -> list[dict]:
    out = []
    for page in (1, 2, 3):
        url = f"https://content.guardianapis.com/search?q=Donald+Trump&from-date=2024-01-01&page-size=50&page={page}&show-fields=trailText,headline&api-key=test"
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            if r.status_code != 200:
                break
            results = r.json().get("response", {}).get("results", [])
            for it in results:
                fields = it.get("fields", {})
                out.append({
                    "raw_title": clean_html_text(fields.get("headline") or it.get("webTitle", "")),
                    "pub_date": (it.get("webPublicationDate") or "")[:10],
                    "url": it.get("webUrl") or "",
                    "lead": clean_html_text(fields.get("trailText") or "")[:500],
                    "source_feed": "guardian_open_api",
                    "section": it.get("sectionName", ""),
                })
        except Exception:
            break
    return out


def normalize_key(outlet_id: str, title: str, target_entity: str) -> str:
    norm = re.sub(r"[^a-z0-9áčďéěíňóřšťúůýžäöüß]+", " ", title.lower()).strip()
    return f"{outlet_id}||{target_entity}||{norm}"


def infer_genre(outlet_id: str, title: str, url: str, section: str = "") -> tuple[str, bool]:
    """Heuristic blind genre stratification (news vs commentary) and translation flag."""
    cfg = OUTLETS[outlet_id]
    low_t = title.lower()
    low_u = url.lower()
    low_s = section.lower()

    is_translation = False
    if outlet_id == "blisty" and re.search(r"guardian|channel 4|new york times|bbc|spiegel|intercept|propublica|bloomberg|ap\b|reuters|přeložil|britské listy", low_t):
        if ":" in title and any(src in low_t for src in ["guardian", "channel 4", "nyt", "new york times", "bbc", "intercept", "washington post", "monbiot", "reich"]):
            is_translation = True

    if cfg["genre_default"] == "news":
        if any(k in low_t for k in ["komentář", "glosa", "názor", "sloupek", "fejeton", "editorial", "opinion", "podcast:", "analýza:"]):
            return "commentary", is_translation
        return "news", is_translation

    if cfg["genre_default"] == "commentary":
        return "commentary", is_translation

    # mixed outlets
    if any(k in low_u for k in ["/opinion", "/commentisfree", "/komentare", "/nazory", "/blog", "/kolumne", "/essay"]):
        return "commentary", is_translation
    if any(k in low_s for k in ["opinion", "comment", "názory", "komentáře"]):
        return "commentary", is_translation
    if any(k in low_t for k in ["komentář", "glosa", "názor", "opinion:", "editorial:", "kdo je", "proč ", "jak se "]):
        return "commentary", is_translation
    return "news", is_translation


def main():
    records = []
    seen = set()

    def add_record(outlet_id: str, target_entity: str, query_tag: str, item: dict):
        cfg = OUTLETS[outlet_id]
        title = strip_outlet_suffix(item["raw_title"], cfg["name"])
        if not title or len(title) < 12:
            return
        # Ensure target entity actually appears in title or lead for clean attribution
        # (for direct RSS or general queries)
        if target_entity == "Trump" and "trump" not in (title + " " + item.get("lead", "")).lower():
            return
        if target_entity != "Trump":
            # allow unaccented Babis/Babiš
            pat = "babi[sš]" if target_entity == "Babis" else re.escape(target_entity.lower())
            if not re.search(pat, title.lower()):
                return

        key = normalize_key(outlet_id, title, target_entity)
        if key in seen:
            return
        seen.add(key)

        genre, is_trans = infer_genre(outlet_id, title, item.get("url", ""), item.get("section", ""))
        records.append({
            "outlet_id": outlet_id,
            "outlet_name": cfg["name"],
            "lang": cfg["lang"],
            "group": cfg["group"],
            "paywall": cfg["paywall"],
            "target_entity": target_entity,
            "query_tag": query_tag,
            "pub_date": item.get("pub_date", ""),
            "genre": genre,
            "is_translation": is_trans,
            "title": title,
            "lead": item.get("lead", ""),
            "url": item.get("url", ""),
            "source_feed": item.get("source_feed", ""),
        })

    print("=== 1. Collecting Trump corpus across 23 outlets (Google News RSS, parallel) ===", flush=True)
    tasks = []
    for outlet_id, cfg in OUTLETS.items():
        if outlet_id == "alarm":
            continue
        queries = CZ_QUERIES if cfg["lang"] == "cs" else (DE_QUERIES if cfg["lang"] == "de" else EN_QUERIES)
        for qtag, qstr in queries:
            tasks.append((outlet_id, "Trump", qtag, cfg["domain"], qstr, cfg["hl"], cfg["gl"], cfg["ceid"]))

    for ent, outlet_list in CONTROL_POLITICIANS.items():
        kw = "Babiš" if ent == "Babis" else ent
        for oid in outlet_list:
            cfg = OUTLETS[oid]
            tasks.append((oid, ent, f"control_{ent}", cfg["domain"], kw, cfg["hl"], cfg["gl"], cfg["ceid"]))

    print(f"  Launching {len(tasks)} Google News RSS queries across 10 workers...", flush=True)
    with ThreadPoolExecutor(max_workers=10) as ex:
        fut_map = {
            ex.submit(fetch_gnews, dom, qstr, hl, gl, ceid): (oid, ent, qtag)
            for (oid, ent, qtag, dom, qstr, hl, gl, ceid) in tasks
        }
        done_cnt = 0
        for fut in as_completed(fut_map):
            oid, ent, qtag = fut_map[fut]
            try:
                items = fut.result()
                for it in items:
                    add_record(oid, ent, qtag, it)
            except Exception:
                pass
            done_cnt += 1
            if done_cnt % 50 == 0 or done_cnt == len(tasks):
                print(f"    completed {done_cnt}/{len(tasks)} queries (records={len(records)})", flush=True)

    print("\n=== 2. Collecting Alarm (a2larm.cz) via WP REST API ===", flush=True)
    alarm_items = fetch_alarm_wp()
    for it in alarm_items:
        term = it.get("matched_term", "Trump")
        ent = "Babis" if term == "Babiš" else term
        add_record("alarm", ent, "wp_rest_api", it)
    print(f"  alarm total added: {sum(1 for r in records if r['outlet_id'] == 'alarm')}", flush=True)

    print("\n=== 3. Collecting Guardian Open Platform API ===", flush=True)
    g_items = fetch_guardian_api()
    before_g = len(records)
    for it in g_items:
        add_record("guardian", "Trump", "guardian_api", it)
    print(f"  guardian API added: +{len(records) - before_g}", flush=True)

    print("\n=== 4. Collecting Direct RSS feeds (fresh 2026 items + leads) ===", flush=True)
    for outlet_id, rss_url in DIRECT_RSS.items():
        items = fetch_direct_rss(outlet_id, rss_url)
        before_d = len(records)
        for it in items:
            tlow = it["raw_title"].lower()
            if "trump" in tlow:
                add_record(outlet_id, "Trump", "direct_rss", it)
            elif re.search(r"babi[sš]", tlow):
                add_record(outlet_id, "Babis", "direct_rss", it)
            elif "fiala" in tlow:
                add_record(outlet_id, "Fiala", "direct_rss", it)
            elif "putin" in tlow:
                add_record(outlet_id, "Putin", "direct_rss", it)
            elif "biden" in tlow:
                add_record(outlet_id, "Biden", "direct_rss", it)
        print(f"  {outlet_id:18s} direct_rss: +{len(records) - before_d}", flush=True)

    # Save CSV
    csv_path = DATA_DIR / "articles_metadata.csv"
    fieldnames = [
        "outlet_id", "outlet_name", "lang", "group", "paywall",
        "target_entity", "query_tag", "pub_date", "genre",
        "is_translation", "title", "lead", "url", "source_feed"
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    # Summary print
    from collections import Counter
    print("\n=== CORPUS SUMMARY ===")
    print("Total records:", len(records))
    print("By target_entity:", Counter(r["target_entity"] for r in records))
    trump_counts = Counter(r["outlet_id"] for r in records if r["target_entity"] == "Trump")
    print("\nTrump articles per outlet:")
    for oid, cnt in sorted(trump_counts.items(), key=lambda x: -x[1]):
        print(f"  {oid:18s}: {cnt}")


if __name__ == "__main__":
    main()
