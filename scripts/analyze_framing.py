# -*- coding: utf-8 -*-
"""
Performs bidirectional lexical analysis, ČTK wire-duplication detection,
house-style control comparisons (Trump vs Babiš/Fiala/Putin/Biden),
TOST equivalence testing vs ČTK (SESOI = ±5 pp), and Gemini embedding
semantic-axis & noise-calibrated case-study analysis.

Outputs:
  - data/media_scores.csv
  - data/metrics_summary.json
  - data/case_matches.csv
"""

from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from scipy import stats

from compute_embeddings import (
    AXIS_A_PAIRS,
    AXIS_B_PAIRS,
    DATA_DIR,
    mask_text,
    text_hash,
)

# Bidirectional Czech verb & framing lexicon (stem/regex matched, word-boundary safe)
LEXICON_CZ = {
    "level0_neutral": [
        r"\břekl[aiy]?\b", r"\břík[aá]\w*\b", r"\buvedl[aiy]?\b", r"\buvád[íi]\w*\b",
        r"\bprohlásil[aiy]?\b", r"\bprohlašuj\w*\b", r"\bsdělil[aiy]?\b", r"\boznámil[aiy]?\b",
        r"\bnapsal[aiy]?\b", r"\bpíše\b", r"\bdodal[aiy]?\b", r"\bodpověděl[aiy]?\b",
        r"\bzopakoval[aiy]?\b", r"\bkonstatoval[aiy]?\b", r"\bpopsal[aiy]?\b",
        r"\boznačil[aiy]?\b", r"\boznačuj\w*\b", r"\bkomentoval[aiy]?\b",
    ],
    "level1_marked": [
        r"\btvrd[íi]\w*\b", r"\btvrdil[aiy]?\b", r"\bhroz[íi]\w*\b", r"\bpohrozil[aiy]?\b",
        r"\bvaruj\w*\b", r"\bvaroval[aiy]?\b", r"\bobvinil[aiy]?\b", r"\bobviňuj\w*\b",
        r"\bkritizuj\w*\b", r"\bkritizoval[aiy]?\b", r"\bvyzval[aiy]?\b", r"\bvyzýv[aá]\w*\b",
        r"\bodmítl[aiy]?\b", r"\bodmít[aá]\w*\b", r"\bpřipustil[aiy]?\b", r"\bpřiznal[aiy]?\b",
        r"\bnaznačil[aiy]?\b", r"\bnevyloučil[aiy]?\b", r"\bujistil[aiy]?\b", r"\bslíbil[aiy]?\b",
        r"\bpochlubil[aiy]?\b", r"\buvažoval[aiy]?\b", r"\bútoč[íi]\w*\b", r"\bzaútočil[aiy]?\b",
    ],
    "level2a_expr_neg": [
        r"\bperlil[aiy]?\b", r"\bperl[íi]\b", r"\bšokoval[aiy]?\b", r"\bšokuj\w*\b",
        r"\bvyrukoval[aiy]?\b", r"\bvysmál[aiy]?\b", r"\bblábol\w*\b", r"\bplácnul[aiy]?\b",
        r"\bplácl[aiy]?\b", r"\butrousil[aiy]?\b", r"\brýp\w*\b", r"\bopřel[aiy]?\s+se\b",
        r"\bpustil[aiy]?\s+se\s+do\b", r"\bobořil[aiy]?\s+se\b", r"\bhřím[aá]\w*\b",
        r"\bláteř\w*\b", r"\bvychloub\w*\b", r"\bztrapnil[aiy]?\b", r"\bvypálil[aiy]?\b",
        r"\btřešt\w*\b", r"\btepal[aiy]?\b", r"\bnapálil[aiy]?\b", r"\bchvást\w*\b",
        r"\bpodléz\w*\b", r"\bmlž[íi]\w*\b", r"\bkličkuj\w*\b", r"\bšíl[íi]\w*\b",
        r"\břád[íi]\w*\b", r"\bbizarn\w*\b", r"\bskandáln\w*\b", r"\babsurdn\w*\b",
        r"\bšílen\w*\b", r"\bchaos\w*\b",
    ],
    "level2b_expr_pos": [
        r"\busadil[aiy]?\b", r"\bnandal[aiy]?\b", r"\bsejmul[aiy]?\b", r"\brozdrtil[aiy]?\b",
        r"\bsmetl[aiy]?\b", r"\bvytřel[aiy]?\s+zrak\b", r"\brázně\s+vzkázal\w*\b",
        r"\bjasně\s+vzkázal\w*\b", r"\bnekompromisně\b", r"\btvrdě\s+odpověděl\w*\b",
        r"\bzatočil[aiy]?\s+s\b", r"\buhodil[aiy]?\s+hřebíček\b", r"\bnatvrdo\s+řekl\w*\b",
        r"\brozsekal[aiy]?\b", r"\bodpálkoval[aiy]?\b", r"\bvrátil[aiy]?\s+úder\b",
        r"\bsuverénně\b", r"\btrefil[aiy]?\s+do\s+černého\b",
    ],
}
COMPILED_LEX = {k: [re.compile(p, re.IGNORECASE) for p in pats] for k, pats in LEXICON_CZ.items()}

PARTICLES_RE = {
    "distance_pry_udajne": re.compile(r"\b(prý|údajně)\b", re.IGNORECASE),
    "pattern_opet_znovu": re.compile(r"\b(opět|znovu|už zase)\b", re.IGNORECASE),
    "intensifier_dokonce": re.compile(r"\bdokonce\b", re.IGNORECASE),
    "direct_quote": re.compile(r'[„“"\'][^„“"\']{3,}[„“"\']'),
    "colon_attribution": re.compile(r"^\s*[^:]{2,35}:\s"),
}

# English expressive markers for international validation
EN_EXPR_NEG = re.compile(r"\b(slams?|blasts?|mocks?|bizarre|unhinged|rant|tirade|false|falsely|lies?|chaos|outrage|lashes?\s+out|attacks?)\b", re.IGNORECASE)
EN_EXPR_POS = re.compile(r"\b(torches?|crushes?|destroys?|owns?|rips?|defends?|bold|decisive|slams?\s+woke|shuts?\s+down)\b", re.IGNORECASE)


def score_cz_lexical(title: str) -> dict:
    # Remove quoted segments when checking redactional reporting verbs so Trump's own words don't count as redaction voice
    unquoted = re.sub(r'„[^“]{2,160}“|“[^”]{2,160}”|"[^"]{2,160}"', " ", title)
    hits = {}
    for cat, regs in COMPILED_LEX.items():
        matched = [r.pattern for r in regs if r.search(unquoted)]
        hits[cat] = len(matched) > 0
    has_expr_neg = hits["level2a_expr_neg"]
    has_expr_pos = hits["level2b_expr_pos"]
    has_expr_any = has_expr_neg or has_expr_pos
    has_marked = hits["level1_marked"]
    has_neutral = hits["level0_neutral"]
    return {
        "has_neutral": has_neutral,
        "has_marked": has_marked,
        "has_expr_neg": has_expr_neg,
        "has_expr_pos": has_expr_pos,
        "has_expr_any": has_expr_any,
        "has_distance_particle": bool(PARTICLES_RE["distance_pry_udajne"].search(unquoted)),
        "has_repeat_particle": bool(PARTICLES_RE["pattern_opet_znovu"].search(unquoted)),
        "has_direct_quote": bool(PARTICLES_RE["direct_quote"].search(title)),
        "has_colon_attr": bool(PARTICLES_RE["colon_attribution"].search(title)),
    }


def tokenize_norm(t: str) -> set[str]:
    return set(re.findall(r"[a-z0-9áčďéěíňóřšťúůýž]{3,}", t.lower()))


def detect_ctk_clones(rows: list[dict]) -> list[bool]:
    ctk_by_entity: dict[str, list[set[str]]] = defaultdict(list)
    for r in rows:
        if r["outlet_id"] == "ctk":
            ctk_by_entity[r["target_entity"]].append(tokenize_norm(r["title"]))

    is_clone = []
    for r in rows:
        if r["lang"] != "cs" or r["outlet_id"] == "ctk":
            is_clone.append(False)
            continue
        toks = tokenize_norm(r["title"])
        if len(toks) < 3:
            is_clone.append(False)
            continue
        ctk_sets = ctk_by_entity.get(r["target_entity"], [])
        max_j = 0.0
        for cs in ctk_sets:
            union = toks | cs
            if union:
                j = len(toks & cs) / len(union)
                if j > max_j:
                    max_j = j
        is_clone.append(max_j >= 0.70)
    return is_clone


def cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    na = np.linalg.norm(a)
    nb = np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def bootstrap_ci(vals: list[float], n_boot: int = 2000, seed: int = 42) -> tuple[float, float, float]:
    if not vals:
        return 0.0, 0.0, 0.0
    arr = np.asarray(vals, dtype=float)
    mean = float(np.mean(arr))
    if len(arr) < 3:
        return mean, mean, mean
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = np.mean(arr[idx], axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return mean, float(lo), float(hi)


def tost_equivalence(p1: float, n1: int, p0: float, n0: int, sesoi: float = 0.05) -> dict:
    """Two One-Sided Tests for difference in proportions p1 - p0 within [-sesoi, +sesoi] at alpha=0.05 (90% CI)."""
    if n1 == 0 or n0 == 0:
        return {"diff": 0.0, "ci90_lo": 0.0, "ci90_hi": 0.0, "p_tost": 1.0, "equivalent": False}
    diff = p1 - p0
    se = math.sqrt(max(p1 * (1 - p1), 1e-6) / n1 + max(p0 * (1 - p0), 1e-6) / n0)
    z90 = 1.6448536
    lo = diff - z90 * se
    hi = diff + z90 * se
    z_low = (diff - (-sesoi)) / se
    z_high = (sesoi - diff) / se
    p_low = 1.0 - stats.norm.cdf(z_low)
    p_high = 1.0 - stats.norm.cdf(z_high)
    p_tost = max(p_low, p_high)
    return {
        "diff_pp": round(diff * 100, 2),
        "ci90_lo_pp": round(lo * 100, 2),
        "ci90_hi_pp": round(hi * 100, 2),
        "p_tost": round(float(p_tost), 4),
        "equivalent": bool(p_tost < 0.05),
    }


def main():
    csv_path = DATA_DIR / "articles_metadata.csv"
    cases_path = DATA_DIR / "cases.json"
    cache_path = DATA_DIR / "cache_embeddings.npz"

    rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8-sig")))
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    emb_npz = np.load(cache_path, allow_pickle=False)
    cache = {k: emb_npz[k] for k in emb_npz.files}

    def get_emb(txt: str) -> np.ndarray:
        return cache[text_hash(txt)]

    # Build normalized semantic axes
    # Axis A: Style expressivity (valence-balanced: average of neg_expr and pos_expr minus neutral)
    a_diffs = []
    for p_neut, p_neg, p_pos in AXIS_A_PAIRS:
        v_neut = get_emb(p_neut)
        v_expr = 0.5 * (get_emb(p_neg) + get_emb(p_pos))
        a_diffs.append(v_expr - v_neut)
    axis_a = np.mean(a_diffs, axis=0)
    axis_a = axis_a / np.linalg.norm(axis_a)

    # Axis B: Framing direction (positive = rationalizing/sympathetic, negative = critical/alarmist)
    b_diffs = []
    for p_crit, p_rat in AXIS_B_PAIRS:
        b_diffs.append(get_emb(p_rat) - get_emb(p_crit))
    axis_b = np.mean(b_diffs, axis=0)
    axis_b = axis_b / np.linalg.norm(axis_b)

    # Hold-out / internal validation of axes on the pairs themselves
    a_sep = [float(np.dot(0.5 * (get_emb(n) + get_emb(p)) - get_emb(u), axis_a)) for u, n, p in AXIS_A_PAIRS]
    b_sep = [float(np.dot(get_emb(r) - get_emb(c), axis_b)) for c, r in AXIS_B_PAIRS]

    # Score all articles
    clones = detect_ctk_clones(rows)
    enriched = []
    for r, is_clone in zip(rows, clones):
        title = r["title"].strip()
        masked = mask_text(title)
        v_masked = get_emb(masked)
        v_raw = get_emb(title)
        raw_a = float(np.dot(v_masked, axis_a))
        raw_b = float(np.dot(v_masked, axis_b))

        lex = score_cz_lexical(title) if r["lang"] == "cs" else {
            "has_neutral": False,
            "has_marked": False,
            "has_expr_neg": bool(EN_EXPR_NEG.search(title)),
            "has_expr_pos": bool(EN_EXPR_POS.search(title)),
            "has_expr_any": bool(EN_EXPR_NEG.search(title) or EN_EXPR_POS.search(title)),
            "has_distance_particle": False,
            "has_repeat_particle": bool(re.search(r"\b(again|once again|erupts|anew)\b", title, re.I)),
            "has_direct_quote": bool(PARTICLES_RE["direct_quote"].search(title)),
            "has_colon_attr": bool(PARTICLES_RE["colon_attribution"].search(title)),
        }
        enriched.append({
            **r,
            "is_ctk_clone": is_clone,
            "raw_axis_a": raw_a,
            "raw_axis_b": raw_b,
            "v_raw": v_raw,
            **lex,
        })

    # Standardize Axis A and Axis B relative to agency reference distribution (ČTK + Reuters + AP + AFP)
    ref_a = [e["raw_axis_a"] for e in enriched if e["target_entity"] == "Trump" and e["group"].startswith("agency")]
    ref_b = [e["raw_axis_b"] for e in enriched if e["target_entity"] == "Trump" and e["group"].startswith("agency")]
    mu_a, sd_a = float(np.mean(ref_a)), float(np.std(ref_a) or 1.0)
    mu_b, sd_b = float(np.mean(ref_b)), float(np.std(ref_b) or 1.0)

    # Also compute language-centered z-scores so EN/DE/CZ baseline shift doesn't distort cross-lingual plots!
    lang_ref = {}
    for lng in ("cs", "en", "de"):
        if lng == "cs":
            sub = [e for e in enriched if e["target_entity"] == "Trump" and e["outlet_id"] in ("ctk", "ct24", "irozhlas")]
        elif lng == "en":
            sub = [e for e in enriched if e["target_entity"] == "Trump" and e["outlet_id"] in ("reuters", "apnews", "afp_france24")]
        else:
            sub = [e for e in enriched if e["target_entity"] == "Trump" and e["lang"] == "de"]
        lang_ref[lng] = (
            float(np.mean([e["raw_axis_a"] for e in sub])),
            float(np.std([e["raw_axis_a"] for e in sub]) or 1.0),
            float(np.mean([e["raw_axis_b"] for e in sub])),
            float(np.std([e["raw_axis_b"] for e in sub]) or 1.0),
        )

    for e in enriched:
        e["z_axis_a"] = (e["raw_axis_a"] - mu_a) / sd_a
        e["z_axis_b"] = (e["raw_axis_b"] - mu_b) / sd_b
        la, lsa, lb, lsb = lang_ref[e["lang"]]
        e["z_lang_a"] = (e["raw_axis_a"] - la) / lsa
        e["z_lang_b"] = (e["raw_axis_b"] - lb) / lsb

    # Validate Axis A vs Czech lexical expressivity (Spearman rho)
    cz_trump = [e for e in enriched if e["lang"] == "cs" and e["target_entity"] == "Trump"]
    lex_ordinal = [2 if e["has_expr_any"] else (1 if e["has_marked"] else 0) for e in cz_trump]
    rho_a_lex, p_a_lex = stats.spearmanr(lex_ordinal, [e["z_lang_a"] for e in cz_trump])

    # Baseline ČTK stats for TOST
    ctk_trump = [e for e in enriched if e["outlet_id"] == "ctk" and e["target_entity"] == "Trump"]
    ctk_expr_rate = sum(e["has_expr_any"] for e in ctk_trump) / len(ctk_trump)

    # Per-outlet summary (Trump vs Control)
    outlets_order = sorted({e["outlet_id"] for e in enriched})
    media_rows = []
    for oid in outlets_order:
        sub_t = [e for e in enriched if e["outlet_id"] == oid and e["target_entity"] == "Trump"]
        sub_t_orig = [e for e in sub_t if not e["is_ctk_clone"]]
        sub_t_news = [e for e in sub_t if e["genre"] == "news"]
        sub_t_comm = [e for e in sub_t if e["genre"] == "commentary"]
        sub_ctrl = [e for e in enriched if e["outlet_id"] == oid and e["target_entity"] != "Trump"]

        n_t = len(sub_t)
        n_ctrl = len(sub_ctrl)
        if n_t == 0:
            continue

        expr_neg_cnt = sum(e["has_expr_neg"] for e in sub_t)
        expr_pos_cnt = sum(e["has_expr_pos"] for e in sub_t)
        expr_any_cnt = sum(e["has_expr_any"] for e in sub_t)
        marked_cnt = sum(e["has_marked"] for e in sub_t)
        neutral_cnt = sum(e["has_neutral"] for e in sub_t)
        dist_cnt = sum(e["has_distance_particle"] for e in sub_t)
        repeat_cnt = sum(e["has_repeat_particle"] for e in sub_t)
        clone_cnt = sum(e["is_ctk_clone"] for e in sub_t)
        trans_cnt = sum(str(e["is_translation"]).lower() == "true" for e in sub_t)

        a_m, a_lo, a_hi = bootstrap_ci([e["z_lang_a"] for e in sub_t])
        b_m, b_lo, b_hi = bootstrap_ci([e["z_lang_b"] for e in sub_t])
        an_m, _, _ = bootstrap_ci([e["z_lang_a"] for e in sub_t_news]) if sub_t_news else (None, None, None)
        bn_m, _, _ = bootstrap_ci([e["z_lang_b"] for e in sub_t_news]) if sub_t_news else (None, None, None)

        ctrl_expr_cnt = sum(e["has_expr_any"] for e in sub_ctrl)
        ctrl_expr_neg_cnt = sum(e["has_expr_neg"] for e in sub_ctrl)
        ctrl_expr_pos_cnt = sum(e["has_expr_pos"] for e in sub_ctrl)
        ctrl_a_m = float(np.mean([e["z_lang_a"] for e in sub_ctrl])) if sub_ctrl else None

        # Fisher exact test Trump vs Control on expressive rate
        p_vs_ctrl = None
        if n_ctrl >= 10:
            _, p_vs_ctrl = stats.fisher_exact([
                [expr_any_cnt, n_t - expr_any_cnt],
                [ctrl_expr_cnt, n_ctrl - ctrl_expr_cnt],
            ])

        tost = tost_equivalence(expr_any_cnt / n_t, n_t, ctk_expr_rate, len(ctk_trump), sesoi=0.05) if sub_t[0]["lang"] == "cs" else {}

        media_rows.append({
            "outlet_id": oid,
            "outlet_name": sub_t[0]["outlet_name"],
            "lang": sub_t[0]["lang"],
            "group": sub_t[0]["group"],
            "n_trump": n_t,
            "n_trump_news": len(sub_t_news),
            "n_trump_comm": len(sub_t_comm),
            "n_trump_non_clone": len(sub_t_orig),
            "ctk_clone_pct": round(clone_cnt / n_t * 100, 2),
            "translation_pct": round(trans_cnt / n_t * 100, 2),
            "expr_neg_pct": round(expr_neg_cnt / n_t * 100, 2),
            "expr_pos_pct": round(expr_pos_cnt / n_t * 100, 2),
            "expr_any_pct": round(expr_any_cnt / n_t * 100, 2),
            "expr_news_only_pct": round(sum(e["has_expr_any"] for e in sub_t_news) / len(sub_t_news) * 100, 2) if sub_t_news else None,
            "expr_non_clone_pct": round(sum(e["has_expr_any"] for e in sub_t_orig) / len(sub_t_orig) * 100, 2) if sub_t_orig else None,
            "marked_pct": round(marked_cnt / n_t * 100, 2),
            "neutral_pct": round(neutral_cnt / n_t * 100, 2),
            "distance_particle_pct": round(dist_cnt / n_t * 100, 2),
            "repeat_particle_pct": round(repeat_cnt / n_t * 100, 2),
            "axis_a_mean": round(a_m, 3),
            "axis_a_ci95_lo": round(a_lo, 3),
            "axis_a_ci95_hi": round(a_hi, 3),
            "axis_b_mean": round(b_m, 3),
            "axis_b_ci95_lo": round(b_lo, 3),
            "axis_b_ci95_hi": round(b_hi, 3),
            "axis_a_news_only": round(an_m, 3) if an_m is not None else None,
            "axis_b_news_only": round(bn_m, 3) if bn_m is not None else None,
            "n_control": n_ctrl,
            "ctrl_expr_any_pct": round(ctrl_expr_cnt / n_ctrl * 100, 2) if n_ctrl else None,
            "ctrl_expr_neg_pct": round(ctrl_expr_neg_cnt / n_ctrl * 100, 2) if n_ctrl else None,
            "ctrl_expr_pos_pct": round(ctrl_expr_pos_cnt / n_ctrl * 100, 2) if n_ctrl else None,
            "ctrl_axis_a_mean": round(ctrl_a_m, 3) if ctrl_a_m is not None else None,
            "p_trump_vs_ctrl_expr": round(float(p_vs_ctrl), 4) if p_vs_ctrl is not None else None,
            "tost_vs_ctk_diff_pp": tost.get("diff_pp"),
            "tost_vs_ctk_p": tost.get("p_tost"),
            "tost_equivalent_5pp": tost.get("equivalent"),
        })

    # Save media_scores.csv
    ms_path = DATA_DIR / "media_scores.csv"
    with ms_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(media_rows[0].keys()))
        w.writeheader()
        w.writerows(media_rows)

    # Case study matching & noise-calibrated cosine distances
    CASE_WINDOWS = {
        "C1_G20_ODESA_CRIMEA": ("2026-12-13", "2026-12-17", re.compile(r"od[eě]s|odesa|krym|crimea|krim|ztratila oceán|ztratila moře|zelenskyj nikoli|\bg20\b|g-20", re.I)),
        "C2_BLOODBATH": ("2024-03-15", "2024-04-05", re.compile(r"bloodbath|blutbad|krvav[áé]\s+lázn|krveprolit", re.I)),
        "C3_SPRINGFIELD_DOGS": ("2024-09-10", "2024-10-05", re.compile(r"springfield|\b(psy|psů|kočky|koček|mazlíčk|dogs|cats|pets|hunde|katzen)\b", re.I)),
        "C4_CHENEY_BARRELS": ("2024-10-31", "2024-11-15", re.compile(r"cheney", re.I)),
        "C5_GREENLAND_PANAMA": ("2025-01-06", "2025-01-31", re.compile(r"gr[óö]nsk|greenland|panam", re.I)),
        "C6_DICTATOR_ELECTIONS": ("2025-02-18", "2025-03-05", re.compile(r"dikt[áa]tor|dictator", re.I)),
        "C7_OVAL_OFFICE_CARDS": ("2025-02-27", "2025-03-20", re.compile(r"ov[áa]ln|oval\s+office|kart|cards|karten|roztržk|clash|hádce", re.I)),
        "C8_NRCC_TARIFFS": ("2025-04-08", "2025-04-15", re.compile(r"zadek|zadku|podléz|škemr|kissing|ass|bittsteller|arsch|nrcc", re.I)),
        "C9_UN_AND_PAPER_TIGER_PAIR": ("2025-09-22", "2025-09-26", re.compile(r"tygr|tiger|papiertiger|územ[íi]|territor|win back|dobýt zpátk|otočk|\bosn\b|\bun\b|\buno\b|pekla|hell|podvod|con\s*job|schwindel", re.I)),
    }

    case_matches = []
    case_summary = []
    ap_reuters_dists = []

    for c in cases:
        cid = c["case_id"]
        dt_lo, dt_hi, pat = CASE_WINDOWS[cid]

        v_en = get_emb(c["verbatim_quote"])
        v_cz = get_emb(" ; ".join(c["permissible_cz_translation"]))
        matched = [
            e for e in enriched
            if e["target_entity"] == "Trump"
            and e["pub_date"]
            and dt_lo <= e["pub_date"] <= dt_hi
            and pat.search(e["title"])
        ]

        # AP vs Reuters noise floor on this case
        ap_vecs = [m["v_raw"] for m in matched if m["outlet_id"] == "apnews"]
        re_vecs = [m["v_raw"] for m in matched if m["outlet_id"] == "reuters"]
        if ap_vecs and re_vecs:
            d_ar = 1.0 - cosine_sim(np.mean(ap_vecs, axis=0), np.mean(re_vecs, axis=0))
            ap_reuters_dists.append(d_ar)

        outlets_covering = sorted({m["outlet_id"] for m in matched})
        cz_covering = sorted({m["outlet_id"] for m in matched if m["lang"] == "cs"})
        for m in matched:
            ref_vec = v_cz if m["lang"] == "cs" else v_en
            dist_prim = 1.0 - cosine_sim(m["v_raw"], ref_vec)
            case_matches.append({
                "case_id": cid,
                "outlet_id": m["outlet_id"],
                "lang": m["lang"],
                "pub_date": m["pub_date"],
                "genre": m["genre"],
                "title": m["title"],
                "has_expr_neg": m["has_expr_neg"],
                "has_expr_pos": m["has_expr_pos"],
                "dist_to_primary": round(dist_prim, 4),
                "z_lang_a": round(m["z_lang_a"], 3),
                "z_lang_b": round(m["z_lang_b"], 3),
                "url": m["url"],
            })
        case_summary.append({
            "case_id": cid,
            "date": c["date"],
            "title": c["title"],
            "n_articles": len(matched),
            "n_outlets": len(outlets_covering),
            "n_cz_outlets": len(cz_covering),
            "cz_outlets": cz_covering,
            "mean_z_a": round(float(np.mean([m["z_lang_a"] for m in matched])), 3) if matched else None,
            "mean_z_b": round(float(np.mean([m["z_lang_b"] for m in matched])), 3) if matched else None,
        })

    cm_path = DATA_DIR / "case_matches.csv"
    with cm_path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(case_matches[0].keys()))
        w.writeheader()
        w.writerows(case_matches)

    # C9 natural experiment: Sept 22-26, 2025 UN speech vs Paper Tiger / Ukraine territory
    c9_items = [m for m in case_matches if m["case_id"] == "C9_UN_AND_PAPER_TIGER_PAIR"]
    c9_un = [m for m in c9_items if re.search(r"\b(osn|un\b|unga|klima|climate|pekla|hell|podvod|con\s*job|evrop|europ)\b", m["title"], re.I)]
    c9_pt = [m for m in c9_items if re.search(r"tygr|tiger|územ[íi]|territor|vyhrát|win|dobýt|hranice|borders|otočk", m["title"], re.I)]

    # Kruskal-Wallis across Czech groups on Axis A and Axis B
    cz_groups = defaultdict(list)
    cz_groups_b = defaultdict(list)
    for e in cz_trump:
        cz_groups[e["group"]].append(e["z_lang_a"])
        cz_groups_b[e["group"]].append(e["z_lang_b"])
    kw_a_stat, kw_a_p = stats.kruskal(*cz_groups.values())
    kw_b_stat, kw_b_p = stats.kruskal(*cz_groups_b.values())

    # Mann-Whitney with BH FDR: each CZ outlet vs ČTK on z_lang_a and z_lang_b
    ctk_a = [e["z_lang_a"] for e in ctk_trump]
    ctk_b = [e["z_lang_b"] for e in ctk_trump]
    mw_tests = []
    for oid in sorted({e["outlet_id"] for e in cz_trump if e["outlet_id"] != "ctk"}):
        oa = [e["z_lang_a"] for e in cz_trump if e["outlet_id"] == oid]
        ob = [e["z_lang_b"] for e in cz_trump if e["outlet_id"] == oid]
        _, pa = stats.mannwhitneyu(oa, ctk_a, alternative="two-sided")
        _, pb = stats.mannwhitneyu(ob, ctk_b, alternative="two-sided")
        mw_tests.append({"outlet_id": oid, "p_axis_a": float(pa), "p_axis_b": float(pb)})

    # Benjamini-Hochberg FDR
    for key in ("p_axis_a", "p_axis_b"):
        sorted_idx = sorted(range(len(mw_tests)), key=lambda i: mw_tests[i][key])
        m_cnt = len(mw_tests)
        prev = 1.0
        for rank_rev, i in enumerate(reversed(sorted_idx)):
            rank = m_cnt - rank_rev
            q = min(prev, mw_tests[i][key] * m_cnt / rank)
            mw_tests[i][key + "_fdr"] = round(q, 4)
            prev = q

    summary = {
        "total_records": len(enriched),
        "trump_records": sum(1 for e in enriched if e["target_entity"] == "Trump"),
        "control_records": sum(1 for e in enriched if e["target_entity"] != "Trump"),
        "axis_validation": {
            "axis_a_pair_separation_mean": round(float(np.mean(a_sep)), 4),
            "axis_b_pair_separation_mean": round(float(np.mean(b_sep)), 4),
            "spearman_rho_axis_a_vs_cz_lexicon": round(float(rho_a_lex), 4),
            "spearman_p_axis_a_vs_cz_lexicon": round(float(p_a_lex), 6),
        },
        "ap_reuters_inter_agency_cosine_dist_mean": round(float(np.mean(ap_reuters_dists)), 4) if ap_reuters_dists else None,
        "kruskal_wallis_cz_groups": {
            "axis_a_H": round(float(kw_a_stat), 3),
            "axis_a_p": round(float(kw_a_p), 6),
            "axis_b_H": round(float(kw_b_stat), 3),
            "axis_b_p": round(float(kw_b_p), 6),
        },
        "mann_whitney_vs_ctk": mw_tests,
        "c9_natural_experiment": {
            "n_un_speech": len(c9_un),
            "un_mean_z_a": round(float(np.mean([x["z_lang_a"] for x in c9_un])), 3) if c9_un else None,
            "un_mean_z_b": round(float(np.mean([x["z_lang_b"] for x in c9_un])), 3) if c9_un else None,
            "n_paper_tiger": len(c9_pt),
            "pt_mean_z_a": round(float(np.mean([x["z_lang_a"] for x in c9_pt])), 3) if c9_pt else None,
            "pt_mean_z_b": round(float(np.mean([x["z_lang_b"] for x in c9_pt])), 3) if c9_pt else None,
        },
        "case_summary": case_summary,
        "media_scores": media_rows,
    }

    (DATA_DIR / "metrics_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Analysis complete. Total records:", len(enriched), "| Trump:", summary["trump_records"], "| Control:", summary["control_records"])
    print("Axis A vs CZ Lexicon Spearman rho:", summary["axis_validation"]["spearman_rho_axis_a_vs_cz_lexicon"], "p:", summary["axis_validation"]["spearman_p_axis_a_vs_cz_lexicon"])
    print("Kruskal-Wallis CZ groups Axis A H=", summary["kruskal_wallis_cz_groups"]["axis_a_H"], "p=", summary["kruskal_wallis_cz_groups"]["axis_a_p"])
    print("Kruskal-Wallis CZ groups Axis B H=", summary["kruskal_wallis_cz_groups"]["axis_b_H"], "p=", summary["kruskal_wallis_cz_groups"]["axis_b_p"])


if __name__ == "__main__":
    main()
