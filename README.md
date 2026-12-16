# How Czech and International Media Frame Donald Trump (2024–2026)

Empirical media-framing study accompanying the article by **Mikuláš Vlach** published in *Kreativum Teletník* (`https://runarov.cz/teletnik/`).

## Overview

This repository contains the reproducible collection scripts, pre-registration record, case-study primary transcripts, anonymized/metadata corpus records (`5,544` headlines across `23` outlets), embedding-based semantic-axis projections (`gemini-embedding-001`, 3072 dims), bidirectional Czech lexical diagnostics, house-style control comparisons (`Babiš`, `Fiala`, `Putin`, `Biden`), and publication figures.

**Core epistemological rule:** This study does *not* adjudicate whether Donald Trump was right or wrong in a given statement. It measures whether the reader received what Trump actually said, how headline reporting verbs and framing differ across outlets, and whether observed patterns are specific to Trump or reflect a broader editorial house style.

## Pre-Registration

Written and SHA-256 hashed **prior** to corpus collection and statistical evaluation:
- `SHA-256`: `1ea22876dcc52357646322b94061c57ef911ce25fb10aa1a0d28d0dd74aa7dc2`

## Media Panel (23 Outlets, `n = 5,544` articles)

- **Reference Agencies (4):** ČTK (`ceskenoviny.cz`), Reuters, AP News, AFP / France 24
- **Czech Editorial Panel (12):** ČT24, iROZHLAS.cz, iDNES.cz, Novinky.cz, Seznam Zprávy, Hospodářské noviny, Deník N, Britské listy, Alarm (`a2larm.cz`), Deník Referendum, Echo24.cz, Parlamentní listy
- **International Editorial Panel (7):** BBC News, The Guardian, New York Times, Der Spiegel, Wall Street Journal, Neue Zürcher Zeitung (NZZ), Fox News
- **House-Style Control (`n = 1,886`):** Petr Fiala, Andrej Babiš, Vladimir Putin, Joe Biden across Czech outlets.

## Key Empirical Findings (Including Null & Methodological Results)

1. **Null / Equivalence Result on Czech News Headline Verbs:** Using a bidirectional reporting-verb lexicon and a Two One-Sided Tests (TOST) equivalence procedure (`SESOI = ±5.0 pp` vs. ČTK baseline `1.21%`), nine Czech outlets (`ČT24 0.91%`, `iROZHLAS 0.00%`, `Seznam Zprávy 0.00%`, `iDNES 0.74%`, `HN 1.28%`, `Deník N 1.64%`, `Novinky 2.56%`, `Echo24 2.00%`, `Parlamentní listy 2.17%`) are statistically equivalent to ČTK. Only `Britské listy (8.00%)` and `Deník Referendum (4.76%, n=21)` fall outside the equivalence band.
2. **House-Style Control Holds:** Across every Czech outlet, expressive-verb rates for Donald Trump do not differ significantly from control politicians (`Babiš, Fiala, Putin, Biden`, all Fisher's exact `p > 0.15`; e.g., iDNES `0.74%` for Trump vs. `1.99%` for controls; Britské listy `8.00%` vs. `9.09%`).
3. **Real-Time A/B Headline Forensics (iDNES, Dec 16, 2026):** Archiving `A261216_105445_zahranicni_pluh` captured four distinct headline versions within a single morning (`og:title`: *„…perlil opět Trump“*; Google News RSS: *„…uvažoval Trump“* in `oceán` / `moře` variants; live `<title>`: *„Trump označil Oděsu za městečko, jež je snadné dobýt“*).
4. **Embedding Axes & Honest Methodological Limit:** While Czech outlet groups separate significantly on masked embedding Axis A (`Kruskal-Wallis H = 52.25, p < 0.0001`) and Axis B (`H = 48.52, p < 0.0001`), Axis A correlates poorly with the Czech reporting-verb lexicon (`Spearman ρ = 0.0358, p = 0.149`), falling below our pre-registered validation threshold (`ρ ≥ 0.45`). Diagnostic inspection reveals why: on 10-word headlines, dense embeddings conflate (a) wire fact-checks (*„false claims“* in Reuters/AP) and (b) ironic quotation of opponents' outrage (*„Zděšení české opozice“* in Parlamentní listy, *„Furious Dems“* in Fox News) with editorial attack.
5. **Same-Day Natural Experiment (`2025-09-23`):** On the exact same day, headlines covering Trump's UN speech criticizing Europe and climate policy (`n = 18`) scored `Axis A = +1.19, Axis B = -1.50`, whereas headlines covering his Truth Social post calling Russia a *"paper tiger"* (`n = 6`) scored `Axis A = -0.47, Axis B = +0.45`.

## Repository Structure

```
├── data/
│   ├── cases.json               # 9 primary verbatim case transcripts & contextual minima
│   ├── articles_metadata.csv    # 5,544 collected article titles, outlets, genres, URLs
│   ├── media_scores.csv         # Per-outlet lexical, TOST, control & embedding metrics
│   ├── case_matches.csv         # Matched headlines across Cases C1-C9
│   └── metrics_summary.json     # Aggregate statistics & hypothesis tests
├── figures/
│   ├── fig1_embedding_map.png
│   ├── fig2_headline_verbs_cz.png
│   └── fig3_case_fidelity_matrix.png
└── scripts/
    ├── collect_corpus.py
    ├── compute_embeddings.py
    ├── analyze_framing.py
    └── generate_charts.py
```

## Reproducing the Analysis

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-api-key"

python scripts/collect_corpus.py
python scripts/compute_embeddings.py
python scripts/analyze_framing.py
python scripts/generate_charts.py
```

## Ethics & Copyright

Only public RSS metadata, headlines, URLs, and short fair-dealing citations are included. Paywalled articles (`Deník N`, `HN`, `NYT`, `WSJ`) were never bypassed; their analysis uses public headlines and OpenGraph metadata only.

## License

Code: MIT License. Data & figures: CC BY 4.0.
