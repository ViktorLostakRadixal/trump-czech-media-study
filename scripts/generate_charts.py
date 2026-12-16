# -*- coding: utf-8 -*-
"""
Generates 3 high-resolution (300 DPI) data visualization figures in the
Kreativum Teletník visual palette (#faf8f5 background, #1c1c1c ink, #b59a57 accent):
  1. figures/fig1_embedding_map.png
  2. figures/fig2_headline_verbs_cz.png
  3. figures/fig3_case_fidelity_matrix.png
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
FIG_DIR = REPO_ROOT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

BG_COLOR = "#faf8f5"
INK_COLOR = "#1c1c1c"
MUTED_INK = "#55524c"
GOLD_ACCENT = "#b59a57"
GRID_COLOR = "#e2ddd3"

plt.rcParams.update({
    "figure.facecolor": BG_COLOR,
    "axes.facecolor": BG_COLOR,
    "axes.edgecolor": "#c8c2b6",
    "axes.labelcolor": INK_COLOR,
    "xtick.color": INK_COLOR,
    "ytick.color": INK_COLOR,
    "text.color": INK_COLOR,
    "font.family": "DejaVu Sans",
    "axes.grid": True,
    "grid.color": GRID_COLOR,
    "grid.linestyle": "--",
    "grid.linewidth": 0.6,
})

GROUP_META = {
    "agency_cz": ("Agentura (ČTK)", "#4b5563", "s"),
    "agency_intl": ("Zahraniční agentura", "#6b7280", "D"),
    "cz_public": ("ČR veřejnoprávní", "#1d4ed8", "o"),
    "cz_mainstream": ("ČR zpravodajské portály", "#b45309", "o"),
    "cz_quality_sub": ("ČR předplatitelské deníky", "#0f766e", "o"),
    "cz_opinion_left": ("ČR levicově-názorové weby", "#991b1b", "^"),
    "cz_opinion_right": ("ČR konzervativní web", "#7c2d12", "^"),
    "cz_alt_right": ("ČR alternativní / bulvární", "#6d28d9", "^"),
    "intl_public": ("Zahraniční veřejnoprávní", "#2563eb", "P"),
    "intl_left_center": ("Zahraniční středolevé", "#dc2626", "P"),
    "intl_de_center_left": ("Německé středolevé", "#ea580c", "P"),
    "intl_right_center": ("Zahraniční středopravé", "#0d9488", "P"),
    "intl_de_center_right": ("Švýcarské středopravé", "#047857", "P"),
    "intl_right": ("Zahraniční konzervativní TV", "#7e22ce", "P"),
}


def make_fig1(media_rows: list[dict], summary: dict):
    fig, ax = plt.subplots(figsize=(11.5, 7.6), dpi=300)

    ax.axhline(0, color="#9e988e", lw=1.0, zorder=1)
    ax.axvline(0, color="#9e988e", lw=1.0, zorder=1)

    plotted_labels = set()
    pts = []
    for r in media_rows:
        x = float(r["axis_b_mean"])
        x_lo = float(r["axis_b_ci95_lo"])
        x_hi = float(r["axis_b_ci95_hi"])
        y = float(r["axis_a_mean"])
        y_lo = float(r["axis_a_ci95_lo"])
        y_hi = float(r["axis_a_ci95_hi"])
        grp = r["group"]
        glabel, color, marker = GROUP_META.get(grp, ("Ostatní", "#333333", "o"))

        ax.errorbar(
            x, y,
            xerr=[[max(0.0, x - x_lo)], [max(0.0, x_hi - x)]],
            yerr=[[max(0.0, y - y_lo)], [max(0.0, y_hi - y)]],
            fmt=marker, color=color, ecolor=color, elinewidth=1.0, capsize=2.5,
            markersize=8.5, alpha=0.9, zorder=3,
            label=glabel if glabel not in plotted_labels else None,
        )
        plotted_labels.add(glabel)
        pts.append((x, y, r["outlet_name"], int(r["n_trump"]), color))

    # Iterative force-directed label placement so all 23 labels are crisp with zero overlap
    pts.sort(key=lambda t: (t[1], t[0]))
    lx = np.array([p[0] for p in pts], dtype=float)
    ly = np.array([p[1] for p in pts], dtype=float)
    # Initial deterministic nudge outward from dense cluster center (-0.1, 0.1)
    tx = lx.copy()
    ty = ly.copy()
    for i in range(len(pts)):
        if -0.26 <= lx[i] <= 0.10 and -0.10 <= ly[i] <= 0.40:
            ang = (i * 2.39996)  # golden angle spread
            tx[i] += 0.14 * np.cos(ang)
            ty[i] += 0.085 * np.sin(ang)
        else:
            tx[i] += 0.025
            ty[i] += 0.025

    # Repulsion iterations in normalized data units
    for _ in range(350):
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                dx = tx[i] - tx[j]
                dy = ty[i] - ty[j]
                # Elliptical box threshold (~0.24 x 0.068 in data coords)
                nx, ny = dx / 0.25, dy / 0.072
                dist2 = nx * nx + ny * ny
                if dist2 < 1.0:
                    if dist2 < 1e-6:
                        nx, ny = 0.5, 0.5
                    push = (1.0 - np.sqrt(dist2)) * 0.15
                    tx[i] += nx * push * 0.25
                    ty[i] += ny * push * 0.072
                    tx[j] -= nx * push * 0.25
                    ty[j] -= ny * push * 0.072
            # Gentle spring back to anchor point
            tx[i] += (lx[i] - tx[i]) * 0.03
            ty[i] += (ly[i] - ty[i]) * 0.03

    ax.set_xlim(-1.05, 0.58)
    ax.set_ylim(-0.60, 1.18)

    for i, (x, y, name, n, color) in enumerate(pts):
        short_name = (
            name.replace(" (a2larm.cz)", "")
            .replace(" (České noviny)", "")
            .replace("Neue Zürcher Zeitung", "NZZ")
            .replace("Hospodářské noviny", "HN")
            .replace("Wall Street Journal", "WSJ")
            .replace("New York Times", "NYT")
            .replace("Parlamentní listy", "Parlamentní l.")
            .replace("Deník Referendum", "D. Referendum")
        )
        cx = float(np.clip(tx[i], -1.00, 0.36))
        cy = float(np.clip(ty[i], -0.55, 1.12))
        ax.annotate(
            f"{short_name} (n={n})",
            (x, y),
            xytext=(cx, cy),
            fontsize=8.0,
            color=INK_COLOR,
            fontweight="medium",
            bbox=dict(boxstyle="round,pad=0.14", fc=BG_COLOR, ec="none", alpha=0.82),
            arrowprops=dict(arrowstyle="-", color="#9e988e", lw=0.7),
            zorder=4,
        )

    ax.set_xlabel("Osa B: Směr rámování (← kriticko-alarmistické  |  racionalizující / vstřícné →)\n[z-skóre relativně k jazykovému etalonu, 95% CI; pozor: zahrnuje i ironické citování paniky oponentů]", fontsize=9.6, labelpad=8)
    ax.set_ylabel("Osa A: Stylová expresivita titulku (← věcný  |  expresivní →)\n[z-skóre při maskování jmen a citací]", fontsize=10, labelpad=8)
    ax.set_title("Sémantická mapa 23 médií při referování o Donaldu Trumpovi (2024–2026)", fontsize=13.5, fontweight="bold", pad=14, loc="left")
    ax.text(0.0, 1.01, "Kotevní vektory gemini-embedding-001 (3072 dim.) s maskováním [POLITIK] a [CITACE]; nulové linie odpovídají agenturní / veřejnoprávní základně", transform=ax.transAxes, fontsize=8.8, color=MUTED_INK)

    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=True, facecolor=BG_COLOR, edgecolor="#d4cec2", fontsize=8.3, title="Typ média", title_fontsize=9)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_embedding_map.png", dpi=300, facecolor=BG_COLOR)
    plt.close(fig)


def make_fig2(media_rows: list[dict]):
    cz = [r for r in media_rows if r["lang"] == "cs"]
    cz.sort(key=lambda r: float(r["expr_any_pct"]))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 6.8), dpi=300, sharey=True)

    names = [f"{r['outlet_name'].replace(' (a2larm.cz)', '').replace(' (České noviny)', '')}\n(T={r['n_trump']} / K={r['n_control']})" for r in cz]
    y = np.arange(len(cz))
    neg_pct = np.array([float(r["expr_neg_pct"]) for r in cz])
    pos_pct = np.array([float(r["expr_pos_pct"]) for r in cz])

    ctk_row = next(r for r in cz if r["outlet_id"] == "ctk")
    ctk_val = float(ctk_row["expr_any_pct"])

    # Left panel: Expressive negative vs expressive positive + TOST equivalence band around CTK
    ax1.axvspan(max(0, ctk_val - 5.0), ctk_val + 5.0, color=GOLD_ACCENT, alpha=0.16, label=f"Pásmo ekvivalence ČTK (±5 p. b., ČTK={ctk_val:.1f} %)")
    ax1.axvline(ctk_val, color=GOLD_ACCENT, lw=1.4, ls="--")

    ax1.barh(y, neg_pct, height=0.58, color="#991b1b", alpha=0.88, label="Expresivní nepříznivé (úroveň 2a)")
    ax1.barh(y, pos_pct, left=neg_pct, height=0.58, color="#0f766e", alpha=0.88, label="Expresivní příznivé (úroveň 2b)")

    for i, r in enumerate(cz):
        tot = float(r["expr_any_pct"])
        eq_tag = " [≡ČTK]" if str(r.get("tost_equivalent_5pp", "")).lower() == "true" and r["outlet_id"] != "ctk" else ""
        ax1.text(tot + 0.4, i, f"{tot:.1f} %{eq_tag}", va="center", fontsize=8.3, color=INK_COLOR)

    ax1.set_yticks(y)
    ax1.set_yticklabels(names, fontsize=8.8)
    ax1.set_xlabel("Podíl expresivních titulků o Trumpovi (%)", fontsize=9.8)
    ax1.set_title("A) Bidirekcionální expresivita v titulcích o Trumpovi", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax1.set_xlim(0, max(neg_pct + pos_pct) * 1.28 + 3)
    ax1.legend(loc="lower right", fontsize=8.0, frameon=True, facecolor=BG_COLOR, edgecolor="#d4cec2")

    # Right panel: House style control (Trump vs Babiš/Fiala/Putin/Biden)
    ctrl_vals = np.array([float(r["ctrl_expr_any_pct"]) if r["ctrl_expr_any_pct"] not in ("", None) else 0.0 for r in cz])
    trump_vals = neg_pct + pos_pct
    h = 0.34
    ax2.barh(y + h / 2, trump_vals, height=h, color="#1d4ed8", alpha=0.86, label="Donald Trump")
    ax2.barh(y - h / 2, ctrl_vals, height=h, color="#9ca3af", alpha=0.90, label="Kontrola (Babiš, Fiala, Putin, Biden)")

    for i, (tv, cv, r) in enumerate(zip(trump_vals, ctrl_vals, cz)):
        if int(r["n_control"]) > 0:
            p_raw = r.get("p_trump_vs_ctrl_expr", "")
            star = " *" if p_raw not in ("", None) and float(p_raw) < 0.05 else ""
            ax2.text(max(tv, cv) + 0.4, i, f"{tv:.1f}% vs {cv:.1f}%{star}", va="center", fontsize=8.0, color=MUTED_INK)
        else:
            ax2.text(tv + 0.4, i, f"{tv:.1f}% (bez kontroly)", va="center", fontsize=8.0, color=MUTED_INK)

    ax2.set_xlabel("Expresivní titulky (%): Trump vs. ostatní politici („styl domu“)", fontsize=9.8)
    ax2.set_title("B) Kontrola stylu redakce (* p < 0,05 Fisherův test)", fontsize=11, fontweight="bold", loc="left", pad=8)
    ax2.set_xlim(0, max(np.max(trump_vals), np.max(ctrl_vals)) * 1.32 + 4)
    ax2.legend(loc="lower right", fontsize=8.0, frameon=True, facecolor=BG_COLOR, edgecolor="#d4cec2")

    fig.suptitle("Česká média (n = 13 včetně ČTK): expresivní slovesa v titulcích a kontrola stylu domu", fontsize=13.2, fontweight="bold", x=0.02, ha="left", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(FIG_DIR / "fig2_headline_verbs_cz.png", dpi=300, facecolor=BG_COLOR)
    plt.close(fig)


def make_fig3(case_matches: list[dict], summary: dict):
    cases_order = [c["case_id"] for c in summary["case_summary"]]
    case_labels = {
        "C1_G20_ODESA_CRIMEA": "C1: G20 Oděsa & Krym (12/2026)",
        "C2_BLOODBATH": "C2: Bloodbath / auta (03/2024)",
        "C3_SPRINGFIELD_DOGS": "C3: Springfield / psi (09/2024)",
        "C4_CHENEY_BARRELS": "C4: Liz Cheney / hlavně (10/2024)",
        "C5_GREENLAND_PANAMA": "C5: Grónsko & Panama (01/2025)",
        "C6_DICTATOR_ELECTIONS": "C6: Diktátor bez voleb (02/2025)",
        "C7_OVAL_OFFICE_CARDS": "C7: Oválná pracovna (02/2025)",
        "C8_NRCC_TARIFFS": "C8: Cla / NRCC večeře (04/2025)",
        "C9_UN_AND_PAPER_TIGER_PAIR": "C9: Pár OSN vs. Papírový tygr (09/2025)",
    }
    key_outlets = ["ctk", "ct24", "irozhlas", "idnes", "novinky", "seznamzpravy", "hn", "denikn", "blisty", "echo24", "parlamentnilisty", "reuters", "apnews", "bbc", "guardian", "foxnews", "nyt", "spiegel"]
    outlet_short = {
        "ctk": "ČTK", "ct24": "ČT24", "irozhlas": "iROZHLAS", "idnes": "iDNES",
        "novinky": "Novinky", "seznamzpravy": "Seznam Z.", "hn": "HN", "denikn": "Deník N",
        "blisty": "Blisty", "echo24": "Echo24", "parlamentnilisty": "PL",
        "reuters": "Reuters", "apnews": "AP", "bbc": "BBC", "guardian": "Guardian",
        "foxnews": "Fox News", "nyt": "NYT", "spiegel": "Spiegel",
    }

    mat_z = np.full((len(cases_order), len(key_outlets)), np.nan)
    mat_n = np.zeros((len(cases_order), len(key_outlets)), dtype=int)

    for i, cid in enumerate(cases_order):
        for j, oid in enumerate(key_outlets):
            sub = [m for m in case_matches if m["case_id"] == cid and m["outlet_id"] == oid]
            if sub:
                mat_n[i, j] = len(sub)
                mat_z[i, j] = float(np.mean([float(m["z_lang_a"]) for m in sub]))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 6.4), dpi=300, gridspec_kw={"width_ratios": [2.2, 1.0]})

    cmap = plt.cm.RdYlBu_r.copy()
    cmap.set_bad(color="#ece7dd")
    im = ax1.imshow(mat_z, cmap=cmap, vmin=-1.5, vmax=2.2, aspect="auto")

    for i in range(len(cases_order)):
        for j in range(len(key_outlets)):
            n = mat_n[i, j]
            if n > 0:
                val = mat_z[i, j]
                txt_col = "white" if val > 1.3 or val < -1.0 else INK_COLOR
                ax1.text(j, i, f"{val:+.1f}\n({n})", ha="center", va="center", fontsize=6.9, color=txt_col)
            else:
                ax1.text(j, i, "·", ha="center", va="center", fontsize=9, color="#b0a99d")

    ax1.set_xticks(np.arange(len(key_outlets)))
    ax1.set_xticklabels([outlet_short[o] for o in key_outlets], rotation=40, ha="right", fontsize=8.4)
    ax1.set_yticks(np.arange(len(cases_order)))
    ax1.set_yticklabels([case_labels.get(c, c) for c in cases_order], fontsize=8.6)
    ax1.set_title("A) Pokrytí a stylová expresivita (z-skóre Osy A) u 9 kazuistik", fontsize=10.8, fontweight="bold", loc="left", pad=8)
    ax1.grid(False)
    cbar = fig.colorbar(im, ax=ax1, fraction=0.028, pad=0.02)
    cbar.set_label("Osa A (expresivita titulku)", fontsize=8.5)

    # Right panel: Same-day C9 natural experiment comparison + C1-C9 total coverage
    c9 = summary["c9_natural_experiment"]
    bars_lbl = [
        f"OSN projev (23. 9. 2025)\nkritika Evropy/klimatu\n(n={c9['n_un_speech']})",
        f"Truth Social (23. 9. 2025)\nRusko ‚papírový tygr‘\n(n={c9['n_paper_tiger']})",
    ]
    vals_a = [c9["un_mean_z_a"] or 0.0, c9["pt_mean_z_a"] or 0.0]
    vals_b = [c9["un_mean_z_b"] or 0.0, c9["pt_mean_z_b"] or 0.0]

    x_pos = np.arange(2)
    w = 0.32
    ax2.axhline(0, color="#888278", lw=0.9)
    ax2.bar(x_pos - w / 2, vals_a, width=w, color="#b45309", label="Osa A (stylová expresivita)")
    ax2.bar(x_pos + w / 2, vals_b, width=w, color="#0f766e", label="Osa B (racionalizující + / kritický −)")

    for idx, (va, vb) in enumerate(zip(vals_a, vals_b)):
        ax2.text(idx - w / 2, va + (0.06 if va >= 0 else -0.10), f"{va:+.2f}", ha="center", fontsize=8.5, fontweight="bold")
        ax2.text(idx + w / 2, vb + (0.06 if vb >= 0 else -0.10), f"{vb:+.2f}", ha="center", fontsize=8.5, fontweight="bold")

    ax2.set_xticks(x_pos)
    ax2.set_xticklabels(bars_lbl, fontsize=8.4)
    ax2.set_ylabel("Průměrné z-skóre (jazykově centrované)", fontsize=9.0)
    ax2.set_title("B) Párový test téhož dne (23. 9. 2025)", fontsize=10.8, fontweight="bold", loc="left", pad=8)
    ax2.set_ylim(-1.82, 1.58)
    ax2.legend(loc="upper right", fontsize=8.0, frameon=True, facecolor=BG_COLOR, edgecolor="#d4cec2")

    fig.suptitle("Kazuistiky oproti primárním přepisům: výběr témat, odchylka tónu a párový test 23. 9. 2025", fontsize=12.8, fontweight="bold", x=0.02, ha="left", y=0.98)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(FIG_DIR / "fig3_case_fidelity_matrix.png", dpi=300, facecolor=BG_COLOR)
    plt.close(fig)


def main():
    media_rows = list(csv.DictReader((DATA_DIR / "media_scores.csv").open("r", encoding="utf-8-sig")))
    case_matches = list(csv.DictReader((DATA_DIR / "case_matches.csv").open("r", encoding="utf-8-sig")))
    summary = json.loads((DATA_DIR / "metrics_summary.json").read_text(encoding="utf-8"))

    make_fig1(media_rows, summary)
    make_fig2(media_rows)
    make_fig3(case_matches, summary)
    print("Generated all 3 figures in", FIG_DIR)


if __name__ == "__main__":
    main()
