# Bilan Lot 5 DDR3 sur Tang Primer 20K (02/12/2026)

Ce document fait le point factuel après l'arrêt de la recherche de calibration, explique pourquoi les résultats open-source ont régressé depuis le meilleur point (`C=8`), et présente les options pour décider de la suite du projet.

## 1. Résumé de la situation actuelle

| Flux | Meilleur résultat atteint | Résultat actuel sur carte (`COM8`) |
| --- | --- | --- |
| **Gowin IDE** (`build_eda_calib2`) | `PASS` complet (Phase 1, 1b, 2, 3) | `[DDR3-OK] W=4A P=0 S=0 R=4 C=8`, `[PASS] 0000`..`0004` (`5/5`), zéro régression |
| **Open-Source** (`Yosys` + `nextpnr` + `gowin_pack`) | **`W=10 P=0 S=0 R=4 C=8`** (Phase 1, 1b et 2 `PASS`, échec Phase 3 `sBulkReadR`) | `[DDR3-OK] W=1E P=0 S=0 R=2 C=2`, `[WDBG] B=00 W1=00 M=0 B0=8888888888888888 B1=2222222222222222`, échec Phase 1 |

Constat important : **le meilleur avancement open-source (`C=8`, Phase 1 + 1b + 2 `PASS`) a été obtenu quand le design était plus léger (`clkoutd` à `91.36 MHz`), avant l'ajout des mécanismes de centrage et d'instrumentation.**

## 2. Pourquoi on galère et pourquoi `C` a baissé de `8` à `2`

Le diagnostic `[WDBG]` et l'inspection des netlists (`synth_psda_calib.json` et `pnr_psda_calib.json`) ont révélé deux causes concrètes qui expliquent à la fois les échecs et la perte de performance entre builds.

### A. Découverte majeure : Yosys fusionne les 6 bascules du reset rapide (`303.75 MHz`)

Dans [GowinDdr3Phy.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/phy/GowinDdr3Phy.scala#L117-L127), 6 registres `rst_dqs0`, `rst_dqs1`, `rst_dq0a`, `rst_dq0b`, `rst_dq1a`, `rst_dq1b` (cadencés sur front descendant de `fclk` à `303.75 MHz`, période `3.29 ns`) sont répliqués avec `(* syn_keep = 1 *)` pour que les 58 primitives (`DQS`, `OSER8_MEM`, `IDES8_MEM`) réparties tout en haut du FPGA (`X10Y54` à `X45Y54`) relâchent leur `RESET` sur le même cycle `fclk`.

Ce qui s'est réellement passé dans la toolchain OSS :
1. **Yosys ignore `syn_keep = 1`** (et fusionne même des registres RTL `(* keep = 1 *) reg` s'ils partagent la même entrée et horloge).
2. Dans `pnr_psda_calib.json`, **les 6 registres ont été fusionnés en une seule bascule `DFFNP` (`X40Y32/DFF2`)**, placée 22 lignes plus bas que la rangée `Y54` des pins DDR3.
3. Son signal `net 22427` part de `X40Y32` et traverse le FPGA sur 33 colonnes jusqu'à `X11Y54..X45Y54`, sans contrainte de timing sur la broche `RESET` des primitives I/O.
4. Sur `seed 2` (`task-8717`), le résultat `[WDBG]` montre :
   - `B0=8888888888888888` : l'octet bas (`DQ[7:0]`) passe `8/8` sur les 16 valeurs de `wstep` (`0x00..0x3C`).
   - `B1=2222222222222222` : l'octet haut (`DQ[15:8]`) reste **bloqué exactement à `2/8` sur tous les 16 points de `wstep`**, avec uniquement `DQ[15]` et `DQ[14]` décalés dans `G=8123C56748AB8DEF`.

Autrement dit : tant que le relâchement de `RESET` sur `FCLK` (`303.75 MHz`) dérive entre les tuiles I/O selon le seed `nextpnr`, **aucun algorithme de calibration `wstep` en Scala ne peut réparer l'octet cassé**, parce que ce n'est pas un problème de délai `WSTEP`.

(Test vérifié sous Yosys `synth_gowin` : remplacer les registres RTL par des instances explicites `(* keep = 1 *) DFFNP` empêche Yosys de les fusionner et conserve `2 DFFNP` au lieu de `1 DFFN`.)

### B. Alourdir la logique dégrade le placement et `clkoutd`

- Avant le centrage (`psda_calib` léger) : `nextpnr` passait sur seed 1 avec `clkoutd = 91.36 MHz`, et le placement aléatoire du reset/horloge tombait suffisamment bien pour passer `C=8` (Phase 1, 1b et 2 `PASS`).
- Après ajout du centrage, des trackers par octet et de `[WDBG]` :
  - `clkoutd` est descendu successivement à `82.60 MHz`, `84.36 MHz`, `81.81 MHz`, puis `77.33 MHz` (avec échec de `seed 1` sur le dernier build, passant seulement sur `seed 2`).
  - Chaque modification de netlist déplace la bascule unique `net 22427` et le routage de `PCLK` / `BBDHCLK`, faisant basculer `Byte 0` ou `Byte 1` hors de sa fenêtre.

### C. L'empilement de contournements masque le vrai problème et ralentit les itérations

Chaque test complet en OSS (`Ddr3Gen` + `Yosys` + `nextpnr` multi-seed + `gowin_pack` + flash) prend environ 4 à 8 minutes. À force d'ajuster `wstep` à l'aveugle sans avoir identifié la fusion du reset par Yosys ni l'absence de `B1`, on a ajouté de la complexité (centrage + double `wstep` + instrumentation UART) qui a alourdi le P&R au lieu de se rapprocher du `C=8` initial.

## 3. État exact du dépôt en ce moment

Aucun commit ni push n'a été fait. Les modifications locales actuelles sont :

- **Modifications fonctionnelles** :
  - [gowin_rpll.v](file:///e:/tang-primer-20k-ddr3-axi4/src/gowin_rpll/gowin_rpll.v) : `PSDA_SEL = "0111"`.
  - [GowinDdr3Phy.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/phy/GowinDdr3Phy.scala) : ajout de `wstep1` par octet.
  - [Ddr3ControllerCore.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3ControllerCore.scala), [Ddr3Calibration.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3Calibration.scala) : warmup `wstep < 8`, `trainPat` alterné, scan/centrage `wstep` / `wstep1` avec `WstepWindowTracker`.
  - [Ddr3WlNoiseTest.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/test/src/ddr3/Ddr3WlNoiseTest.scala) : `trainPatRef` aligné.
- **Instrumentation temporaire `[WDBG]`** (à nettoyer selon décision) :
  - [Ddr3Types.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/config/Ddr3Types.scala), [Ddr3Controller.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3Controller.scala), [Ddr3Axi4.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/axi/Ddr3Axi4.scala), [TangPrimer20kDdr3.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/board/TangPrimer20kDdr3.scala), [Ddr3TesterTop.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/examples/Ddr3TesterTop.scala), [Ddr3MemtestEngine.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/examples/Ddr3MemtestEngine.scala).
- **Verilog généré et builds locaux** : `hw/gen/*.v` régénérés ; dossiers `build_eda_calib/`, `build_eda_calib2/`, `build_eda_oserck/` présents localement.

## 4. Options pour décider de la suite

1. **Option 1 : Retirer `[WDBG]` + alléger, puis faire un seul test ciblé sur le vrai bug (`DFFNP` + retour au RTL léger `C=8`)**
   - On enlève l'instrumentation `[WDBG]` (et le double `wstep1` si on revient au schéma simple qui faisait `91.36 MHz` / `C=8`), et on corrige uniquement la réplication `rst_dqs*`/`rst_dq*` (pour que Yosys ne fusionne plus les 6 bascules `303.75 MHz`).
   - Avantage : on reste fidèle à ce qui marchait le mieux (`C=8`, léger), tout en corrigeant la cause racine physique identifiée.
   - Règle d'arrêt : 1 seul essai propre ; si `nextpnr` ne valide toujours pas la Phase 3, on acte la limite actuelle de la chaîne OSS.

2. **Option 2 : Stabiliser et s'arrêter sur le flow Gowin IDE (sans forcer l'open-source sur la DDR3 à `303 MHz`)**
   - On nettoie `[WDBG]` (et les expériences superflues), on garde les améliorations propres (`PSDA_SEL = "0111"` ou retour propre, warmup WL, centrage léger validé à `W=49`/`W=4A` `PASS`), et on valide l'ensemble (Gowin IDE `5/5`, tests unitaires + formel).
   - Avantage : zéro dette technique, contrôleur propre et fiable avec le flow officiel, plus de temps perdu contre les limites `HCLK`/`IOLOGIC` non modélisées de `nextpnr`/Apicula.

3. **Option 3 : Nettoyage complet et retour à l'état de référence pré-Lot5 (`git checkout` ciblé)**
   - Si le centrage lui-même n'apporte pas assez de valeur même sous Gowin IDE par rapport au code d'origine déjà fonctionnel, on ne garde que ce qui est vérifié et propre.
