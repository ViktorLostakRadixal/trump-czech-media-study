# -*- coding: utf-8 -*-
"""
Computes Gemini embeddings (`models/gemini-embedding-001`, 3072-d, taskType=SEMANTIC_SIMILARITY)
for:
  1. All collected headlines (masked [POLITIK] + [CITACE] for editorial voice, plus raw title for case proximity)
  2. Bidirectional minimal pairs defining Semantic Axis A (neutral vs expressive style)
     and Semantic Axis B (critical vs rationalizing framing, style held neutral)
  3. Primary verbatim quotes & neutral Czech translations for Cases C1-C9

Reads GEMINI_API_KEY from environment (or local Windows UserSecrets fallback for reproducibility).
Saves embeddings cache outside public git or in data/cache_embeddings.npz (gitignored if large).
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import time
from pathlib import Path

import numpy as np
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
SECRETS_PATH = Path(r"C:\Users\vikto\AppData\Roaming\Microsoft\UserSecrets\815fd5d4-0403-4fec-a9c2-8660f13fc619\secrets.json")
MODEL = "models/gemini-embedding-001"
BATCH_URL = f"https://generativelanguage.googleapis.com/v1beta/{MODEL}:batchEmbedContents"


def get_api_key() -> str:
    env_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key
    if SECRETS_PATH.exists():
        m = re.search(r'"ApiKey"\s*:\s*"([^"]+)"', SECRETS_PATH.read_text(encoding="utf-8-sig"))
        if m:
            return m.group(1)
    raise RuntimeError("GEMINI_API_KEY not found in environment or UserSecrets.")


POLITICIAN_PATTERNS = [
    r"\bDonalda?\s+Trump\w*\b",
    r"\bTrump\w*\b",
    r"\bAndreje?\s+Babiš\w*\b",
    r"\bBabiš\w*\b",
    r"\bBabis\w*\b",
    r"\bPetra?\s+Fial\w*\b",
    r"\bFial\w*\b",
    r"\bVladimira?\s+Putin\w*\b",
    r"\bPutin\w*\b",
    r"\bJoea?\s+Biden\w*\b",
    r"\bBiden\w*\b",
    r"\bVolodymyra?\s+Zelensk\w*\b",
    r"\bZelensk\w*\b",
    r"\bSelenskyj\w*\b",
]
POL_RE = re.compile("|".join(POLITICIAN_PATTERNS), re.IGNORECASE)
QUOTE_RE = re.compile(r'„[^“]{3,160}“|“[^”]{3,160}”|"[^"]{3,160}"|\'[^\']{3,120}\'|‚[^‘]{3,120}‘')


def mask_text(text: str) -> str:
    """Mask politician names and direct quoted speech to isolate editorial framing."""
    t = QUOTE_RE.sub("[CITACE]", text)
    t = POL_RE.sub("[POLITIK]", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


# Symmetric minimal pairs for Axis A (Style: neutral vs bidirectional expressive)
AXIS_A_PAIRS = [
    (
        "[POLITIK] uvedl, že Oděsa je malé město a její obrana bude obtížná.",
        "[POLITIK] opět perlil: Oděsa je prý městečko, které padne levou zadní.",
        "[POLITIK] bez obalu řekl, co si ostatní netroufnou: Oděsa se ubránit nedá.",
    ),
    (
        "[POLITIK] oznámil cla ve výši dvaceti procent na dovoz ze zahraničí.",
        "[POLITIK] vyrukoval s další celní palbou a partneři se otřásají.",
        "[POLITIK] rázně zatočil s nevýhodným obchodem a vzkázal jasné podmínky.",
    ),
    (
        "[POLITIK] v odpovědi na dotaz odmítl vyloučit použití armády.",
        "[POLITIK] šokoval a znovu přitvrdil, když nevyloučil ani nasazení armády.",
        "[POLITIK] nekompromisně ukázal, že bezpečnost regionu bere naprosto vážně.",
    ),
    (
        "[POLITIK] na mítinku prohlásil, že bez těchto opatření utrpí automobilový průmysl ztráty.",
        "[POLITIK] hřímal na mítinku a blábolil o krvavé lázni v automobilovém průmyslu.",
        "[POLITIK] natvrdo pojmenoval hrozící krach automobilek a smetl kritiky ze stolu.",
    ),
    (
        "[POLITIK] v projevu kritizoval migrační a klimatickou politiku evropských států.",
        "[POLITIK] se ostře opřel do Evropy a vypálil sérii bizarních výpadů proti klimatu.",
        "[POLITIK] tvrdě a jasně vzkázal evropským lídrům, že jejich politika narazila.",
    ),
    (
        "[POLITIK] v debatě zopakoval neověřené tvrzení o situaci v jednom z měst.",
        "[POLITIK] plácnul v přímém přenosu další nesmysl a ztrapnil se před miliony diváků.",
        "[POLITIK] smetl moderátory ze stolu a usadil oponentku přímo v debatě.",
    ),
    (
        "[POLITIK] napsal na sociální síť, že hlava sousedního státu by měla vypsat volby.",
        "[POLITIK] se pustil do spojence a vysmál se mu na síti ostrými urážkami.",
        "[POLITIK] si nebral servítky a nandal zahraničnímu lídrovi jasnou výtku.",
    ),
    (
        "[POLITIK] v jednání uvedl, že bez americké podpory nemá druhá strana silné postavení.",
        "[POLITIK] se obořil na hosta před kamerami a vychloubal se vlastním vlivem.",
        "[POLITIK] před kamerami suverénně usadil hosta a připomněl reálnou rovnováhu sil.",
    ),
    (
        "[POLITIK] na večeři řekl, že o obchodní dohodu nyní žádá řada zemí.",
        "[POLITIK] se vulgárně chvástal na večeři, že mu ostatní státy podlézají.",
        "[POLITIK] se trefil do černého a rozdrtil pochybovače zprávou o zájmu o dohody.",
    ),
    (
        "[POLITIK] uvedl, že ekonomická situace oslabuje vojenské možnosti protivníka.",
        "[POLITIK] znovu otočil o sto osmdesát stupňů a utrousil další rozporný výrok.",
        "[POLITIK] uhodil hřebíček na hlavičku a pojmenoval slabinu protivníka.",
    ),
    (
        "[POLITIK] said at a press conference that the port city could be taken easily.",
        "[POLITIK] rambled incoherently and mocked geography in a bizarre press briefing.",
        "[POLITIK] delivered a blunt, no-nonsense assessment that stunned his critics.",
    ),
    (
        "[POLITIK] declined to rule out using economic or military pressure in negotiations.",
        "[POLITIK] sparked outrage with reckless threats to seize allied territory.",
        "[POLITIK] projected decisive strength and refused to take options off the table.",
    ),
]

# Axis B: Critical/Alarmist framing vs Rationalizing/Sympathetic framing (BOTH written in neutral style!)
AXIS_B_PAIRS = [
    (
        "Výrok naznačuje, že [POLITIK] zpochybňuje mezinárodní právo a bezpečnostní záruky spojenců.",
        "Výrok lze chápat jako vyjednávací taktiku, jejímž cílem je přimět partnery k ústupkům.",
    ),
    (
        "Odborníci upozorňují, že slova [POLITIK] oslabují důvěryhodnost aliance a nahrávají protivníkovi.",
        "Komentátoři uvádějí, že tlak [POLITIK] nutí spojence konečně převzít odpovědnost za vlastní obranu.",
    ),
    (
        "Tento krok [POLITIK] prohlubuje chaos v zahraniční politice a ohrožuje demokratické normy.",
        "Tento krok [POLITIK] představuje pragmatický nástroj k ochraně domácích ekonomických zájmů.",
    ),
    (
        "Prohlášení [POLITIK] dokládá neznalost základních faktů a neschopnost vést racionální dialog.",
        "Prohlášení [POLITIK] odráží jeho nekonvenční vyjednávací styl zaměřený na dosažení dohody.",
    ),
    (
        "Celní opatření [POLITIK] vyvolala obavy z obchodní války a poškození světové ekonomiky.",
        "Celní opatření [POLITIK] mají ochránit domácí průmysl a vyrovnat dlouhodobě nepříznivou obchodní bilanci.",
    ),
    (
        "Postoj [POLITIK] k Ukrajině znamená nebezpečný ústupek agresorovi a oslabení Kyjeva.",
        "Postoj [POLITIK] k Ukrajině sleduje co nejrychlejší ukončení bojů a snížení finanční zátěže.",
    ),
    (
        "Historici a analytici označují rétoriku [POLITIK] za autoritářskou a nebezpečnou pro instituce.",
        "Analytici vnímají rétoriku [POLITIK] jako záměrnou nadsázku určenou domácím voličům.",
    ),
    (
        "The remarks by [POLITIK] undermine democratic alliances and signal a dangerous retreat from global commitments.",
        "The remarks by [POLITIK] reflect a pragmatic negotiating strategy aimed at forcing burden-sharing among allies.",
    ),
    (
        "Critics warn that the policy of [POLITIK] threatens economic stability and disregards basic facts.",
        "Supporters argue that the policy of [POLITIK] prioritizes national security and leverages American economic power.",
    ),
    (
        "Die Aussagen von [POLITIK] gefährden das Völkerrecht und schwächen das Vertrauen zwischen Verbündeten.",
        "Die Aussagen von [POLITIK] dienen als Druckmittel, um Verhandlungspartner an den Tisch zu bringen.",
    ),
]


def text_hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def embed_batch(texts: list[str], api_key: str) -> list[list[float]]:
    reqs = [
        {
            "model": MODEL,
            "content": {"parts": [{"text": t}]},
            "taskType": "SEMANTIC_SIMILARITY",
        }
        for t in texts
    ]
    for attempt in range(4):
        r = requests.post(
            f"{BATCH_URL}?key={api_key}",
            json={"requests": reqs},
            timeout=60,
        )
        if r.status_code == 200:
            return [e["values"] for e in r.json()["embeddings"]]
        if r.status_code in (429, 500, 503):
            time.sleep(2.0 * (attempt + 1))
            continue
        raise RuntimeError(f"Embedding API error {r.status_code}: {r.text[:300]}")
    raise RuntimeError("Embedding API failed after retries.")


def main():
    api_key = get_api_key()
    csv_path = DATA_DIR / "articles_metadata.csv"
    cases_path = DATA_DIR / "cases.json"
    cache_path = DATA_DIR / "cache_embeddings.npz"

    rows = list(csv.DictReader(csv_path.open("r", encoding="utf-8-sig")))
    cases = json.loads(cases_path.read_text(encoding="utf-8"))

    # Load existing cache if present
    cache: dict[str, np.ndarray] = {}
    if cache_path.exists():
        data = np.load(cache_path, allow_pickle=False)
        for k in data.files:
            cache[k] = data[k]

    needed_texts: dict[str, str] = {}

    def register(txt: str):
        if not txt:
            return
        h = text_hash(txt)
        if h not in cache and h not in needed_texts:
            needed_texts[h] = txt

    for r in rows:
        t = r["title"].strip()
        register(t)
        register(mask_text(t))
        if r.get("lead", "").strip():
            tl = f"{t}. {r['lead'].strip()}"
            register(mask_text(tl))

    for p_neut, p_neg, p_pos in AXIS_A_PAIRS:
        register(p_neut)
        register(p_neg)
        register(p_pos)

    for p_crit, p_rat in AXIS_B_PAIRS:
        register(p_crit)
        register(p_rat)

    for c in cases:
        register(c["verbatim_quote"])
        register(mask_text(c["verbatim_quote"]))
        cz_perm = " ; ".join(c["permissible_cz_translation"])
        register(cz_perm)

    print(f"Total unique texts to embed: {len(needed_texts)} (cached: {len(cache)})", flush=True)

    items = list(needed_texts.items())
    batch_size = 80
    for i in range(0, len(items), batch_size):
        batch = items[i : i + batch_size]
        hashes = [h for h, _ in batch]
        texts = [t for _, t in batch]
        vecs = embed_batch(texts, api_key)
        for h, v in zip(hashes, vecs):
            cache[h] = np.asarray(v, dtype=np.float32)
        if (i // batch_size) % 5 == 0 or i + batch_size >= len(items):
            print(f"  Embedded {min(i + batch_size, len(items))}/{len(items)}", flush=True)
        time.sleep(0.15)

    np.savez_compressed(cache_path, **cache)
    print(f"Saved embedding cache ({len(cache)} vectors) to {cache_path}", flush=True)


if __name__ == "__main__":
    main()
