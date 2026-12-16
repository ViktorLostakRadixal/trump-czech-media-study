# Předregistrace a publikované predikce (zapsáno před sběrem a vyhodnocením korpusu)

**Datum zápisu:** 2026-12-16  
**Autor studie:** Mikuláš Vlach (Kreativum Teletník)  
**Metodologická revize:** Zapracována oponentura z `01_claude_methodology_review.md`

## 1. Dvě oddělené výzkumné otázky
1. **Primární otázka studie:** Neposuzujeme, zda měl Donald Trump v konkrétních výrocích pravdu; měříme, jakým způsobem a v jakém rozsahu se mediální výstupy (titulky, perexy a kazuistické přenosy) odchylují od primárního znění a agenturního etalonu — a zda se tyto odchylky dějí jedním směrem, nebo obousměrně.
2. **Kontrolní otázka („styl domu“):** Jsou případné expresivní či hodnoticí formulace v českých titulcích specifické pro Donalda Trumpa, nebo jde o obecný redakční styl daného média i u jiných politiků (Petr Fiala, Andrej Babiš, Vladimir Putin, Joe Biden)?

## 2. Výzkumný panel
- **Referenční agenturní vrstva (4 zdroje):** `ČTK (ceskenoviny.cz)`, `Reuters`, `AP News`, `AFP (via France 24)`.
- **Český redakční panel (12 médií):**
  - Zpravodajské portály a veřejnoprávní média: `ČT24`, `iROZHLAS.cz`, `iDNES.cz`, `Novinky.cz`, `Seznam Zprávy`, `Hospodářské noviny`, `Deník N`
  - Převážně komentářové / názorové a alternativní weby (hodnoceny s explicitní stratifikací žánru a příznakem překladu `is_translation`): `Britské listy`, `Alarm`, `Deník Referendum`, `Echo24.cz`, `Parlamentní listy`
- **Zahraniční redakční panel (7 médií):** `BBC News`, `The Guardian`, `New York Times`, `Der Spiegel`, `Wall Street Journal`, `Neue Zürcher Zeitung (NZZ)`, `Fox News`.

## 3. Předem stanovené prahy a metriky
- **Jednotka srovnání napříč médii:** Kde je dostupná, čistý titulek (`headline`) a samostatně `headline + og:description` (u Deníku N, HN, NYT, WSJ bez jakéhokoli obcházení paywallu).
- **Bidirekcionální lexikon českých uvozovacích sloves a hodnoticích signálů (lemmatizováno / kořenově kontrolováno):**
  - *Úroveň 0 (neutrální):* `říct/řekl`, `uvést/uvedl`, `prohlásit`, `sdělit`, `oznámit`, `napsat`, `dodat`, `odpovědět`, `zopakovat`, `konstatovat`, `komentovat`, `popsat`, `označit`
  - *Úroveň 1 (příznakové / situačně popisné či distancující):* `tvrdit`, `pohrozit/hrozit`, `varovat`, `obvinit`, `kritizovat`, `vyzvat`, `odmítnout`, `připustit`, `přiznat`, `naznačit`, `nevyloučit`, `ujistit`, `slíbit`, `pochlubit se`, `uvažovat`
  - *Úroveň 2a (expresivní nepříznivé / ironické):* `perlit`, `šokovat`, `vyrukovat`, `vysmát se`, `blábolit`, `plácnout`, `utrousit`, `rýpnout si`, `opřít se do`, `pustit se do`, `obořit se`, `hřímat`, `láteřit`, `vychloubat se`, `ztrapnit`, `vypálit`, `třeštit`, `tepat`, `napálit`
  - *Úroveň 2b (expresivní příznivé / souhlasně-razantní):* `usadit`, `nandat`, `sejmout`, `rozdrtit`, `smést`, `vytřít zrak`, `rázně vzkázat`, `jasně vzkázat`, `nekompromisně`, `tvrdě odpovědět`, `zatočit s`, `uhodit hřebíček`, `natvrdo říct`, `rozsekat`
  - *Modální/frekvenční částice distance a vzorce:* `prý`, `údajně`, `opět`, `znovu`, `už zase`, `dokonce`
- **Test ekvivalence (TOST) vůči ČTK:** SESOI = `±5,0` procentních bodů podílu expresivních titulků (úroveň 2a + 2b). Pokud 90% CI rozdílu média oproti ČTK leží uvnitř `[-5, +5]` p. b., je výsledek pozitivně prokázanou ekvivalencí (nulový efekt).
- **Sémantické osy embeddingů (`gemini-embedding-001`, 3072 dimenzí, maskování `[POLITIK]` a `[CITACE]`):**
  - *Osa A (stylová expresivita, valenčně vyvážená):* rozdíl průměrných vektorů 12 párů minimálních vět `[neutrální]` vs. `[expresivní nepříznivá + expresivní příznivá]`.
  - *Osa B (směr rámování při neutrálním stylu):* rozdíl průměrných vektorů 10 párů minimálních vět `[kritický rámec]` vs. `[racionalizující/vstřícný rámec]`.
  - *Šumový etalon:* Průměrná kosinová vzdálenost `AP News ↔ Reuters` na stejných událostech.
  - *Validace os:* Pokud korelace embeddingové Osy A/B s lidským/lexikálním kódováním nedosáhne alespoň `ρ ≥ 0,45`, bude tato skutečnost v textu výslovně přiznána jako limit embeddingového měření titulků!

## 4. Publikované predikce (zapsáno před výpočty)
1. **Veřejnoprávní jádro (`ČT24`, `iROZHLAS`) a `ČTK`:** Očekáváme nízký podíl expresivních sloves (`< 4 %` u úrovně 2a+2b) a statistickou ekvivalenci s ČTK.
2. **`iDNES.cz` a `Novinky.cz`:** Očekáváme zvýšený podíl expresivních sloves úrovně 2a oproti ČTK, ale zároveň testujeme hypotézu, zda nejde spíše o obecný bulvarizační styl domu viditelný i u jiných politiků (Babiš, Fiala, Putin).
3. **`Seznam Zprávy`, `Hospodářské noviny`, `Deník N`:** Očekáváme vyšší podíl příznakových sloves úrovně 1 (*tvrdit, varovat, obvinit*) a kritické rámování na Ose B u názorových textů, ale věrnější zpravodajské jádro než u čistě komentářových portálů.
4. **`Britské listy`, `Alarm`, `Deník Referendum`:** Očekáváme silný posun ke kritickému pólu Osy B, ale u `Britských listů` nutno oddělit převzaté překlady (`is_translation`) od původních komentářů.
5. **`Echo24.cz` a `Parlamentní listy`:** Očekáváme posun k racionalizujícímu pólu Osy B a vyšší výskyt příznivých expresiv úrovně 2b (`Parlamentní listy`).
6. **Zahraniční protipóly (`Fox News` vs. `The Guardian`):** Očekáváme zrcadlovou asymetrii — silně kritické rámování v `Guardianu` a racionalizující / *sanewashing* posun u `Fox News`, zatímco `Reuters`, `AP` a `BBC News` zůstanou blízko nuly na obou osách.
7. **Kazuistika 9 (párový přirozený experiment 23. 9. 2025):** U příspěvku „Rusko jako papírový tygr“ (příznivého pro Ukrajinu) očekáváme u českých mainstreamových médií výrazně nižší míru ironie než u projevů kritických k Ukrajině či Evropě.
