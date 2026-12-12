# Lot 4 : Compilation open-source complète de `Ddr3TesterTop` (TERMINÉ)

Date de mise à jour : 2026-12-01  
Objectif du Lot 4 : compiler de bout en bout (`Yosys` -> `nextpnr-himbaechel` -> `Apicula gowin_pack`) le design complet `Ddr3TesterTop` (`GW2A-LV18PG256C8/I7`, `GW2A-18C`) avec le vrai fichier [tang20k.cst](file:///e:/tang-primer-20k-ddr3-axi4/src/tang20k.cst) non modifié, produire `Ddr3TesterTop_oss.fs` et comparer les tiles critiques au bitstream vendeur [Ddr3TesterTop.fs](file:///e:/tang-primer-20k-ddr3-axi4/build_eda/impl/pnr/Ddr3TesterTop.fs).

Note : aucun `git commit` ni `git push` n'a été effectué. Les modifications restent en working tree dans `~/nextpnr` (`8` fichiers modifiés), `E:\apicula` (`tests/test_sstl_bank.py`) et `E:\yosys` (Lot 3 déjà fusionné en amont, working tree propre).

---

## 1. Travaux réalisés

### `~/nextpnr` (compilé dans `/home/leonard/build-nextpnr/nextpnr-himbaechel`)

Diff global : `8` fichiers modifiés (`common/route/router2.cc`, `himbaechel/uarch/gowin/constids.inc`, `cst.cc`, `globals.cc`, `gowin.cc`, `pack.cc`, `pack_io.cc`, `pack_iologic.cc`).

1. **Options et contraintes CST (`constids.inc`, `gowin.cc`, `cst.cc`)** :
   - Ajout de `DIFF_N_BEL` dans `constids.inc` et de `--vopt allow-unconstrained` dans `gowin.cc`.
   - `cst.cc` : ajout de `resolvePinBel` et `findCellsForConstraint` (wildcards `*`/`?`, correspondance `/` vs `.` Yosys comme `*pll/rpll_inst`), correction de `IO_LOC "port" P,N;` pour les ports différentiels sans cellule `_n`, et implémentation de `pllloc` (`PLL_L[n]` / `PLL_R[n]`) et `insloc` (`R#C#[#[AB]]`).
2. **Packing PLL, IOs différentiels / non contraints et IOLOGIC (`pack.cc`, `pack_io.cc`, `pack_iologic.cc`)** :
   - `pack.cc` : `pack_pll()` respecte `id_BEL` en `STRENGTH_LOCKED` avant le matching direct `CLKIN`.
   - `pack_io.cc` : `pack_iobs()` en deux passes avec support `--vopt allow-unconstrained` (`DDR3_nCS_OBUF_O` placé automatiquement en `X0Y14/IOBA`) et `pack_diff_iobs()` pour synthétiser la broche `N` compagne.
   - `pack_iologic.cc` : `pack_ides_iol()` ne supprime plus `in_iob.O` / `d_net` quand d'autres utilisateurs fabric lisent encore le même signal d'entrée.
3. **Correction cause racine `router2` `archfail=2` (`globals.cc` & `router2.cc`)** :
   - **Cause racine identifiée** : sur le design complet, `globals.cc` (`route_segmented`) choisissait aveuglément le fil de porte `bottom_gate_wire` d'indice `0` (`A7`) en `STRENGTH_LOCKED` sur les tuiles `(54, 10)` (`X10Y54`) et `(54, 45)` (`X45Y54`), entrant en collision avec l'unique fil puits `READ3 -> A7` des cellules `DQS` (`dQS_1` et `dQS_2`), alors que `B7` était libre.
   - **Correction dans `globals.cc`** : construction de `reserved_bel_wires` à partir des fils source et puits des cellules déjà placées (`ctx->getNetinfoSourceWire` / `ctx->getNetinfoSinkWires`), sélection d'un fil de porte disponible hors `reserved_bel_wires` (`is_gate_usable` / `pick_gate_wire`, filtrage `valid_segs`) et garde équivalent dans les BFS de routage segmenté.
   - **Nettoyage dans `router2.cc`** : conservation dans `bind_and_check()` de l'arrêt sur `existing->second.strength > STRENGTH_STRONG` et sur `ctx->getBoundWireNet(cursor) == net` quand `ctx->getBoundPipNet(p) == nullptr`, avec les logs de diagnostic remis sous `if (ctx->verbose)`.

### `E:\apicula`

- [test_sstl_bank.py](file:///e:/apicula/tests/test_sstl_bank.py) : ajout de `test_sstl15_and_elvds_iobuf_sstl15d_coexist_in_bank`.

---

## 2. Résultats du flux open-source complet `Ddr3TesterTop`

Commande exécutée (`nextpnr-himbaechel` + `gowin_pack`) :
- `nextpnr-himbaechel --device GW2A-LV18PG256C8/I7 --vopt family=GW2A-18C --vopt cst=/mnt/e/tang-primer-20k-ddr3-axi4/src/tang20k.cst --vopt allow-unconstrained --router router2 --json .../synth.json --write .../pnr_lot4.json`
- `gowin_pack -d GW2A-18C --mspi_as_gpio -o .../Ddr3TesterTop_oss.fs .../pnr_lot4.json`

Résultats observés (journal [r2_clean.log](file:///C:/Users/leona/.gemini/antigravity/brain/a37e8f0d-68f8-4ec1-a8a3-3540c48266b5/scratch/lot4_ddr3/r2_clean.log)) :
- Placement / utilisation : `IOB: 47/207`, `LUT4: 7505/20736`, `DFF: 2876/15552`, `IOLOGICI: 16/384`, `IOLOGICO: 40/384`, `rPLL: 1/2`, `DLL: 1/4`, `DQS: 2/16`. Un seul warning attendu (`DDR3_nCS_OBUF_O` non contraint placé à `X0Y14/IOBA`), `0 errors`.
- Routage `router2` : convergence en `16` itérations (`iter=16 wires=87847 overused=0 overuse=0 archfail=0`, `Router2 time 21.28s`).
- Timing :
  - `ddr3.ddr3.area_ctrl.io_fclk` : `382.85 MHz (PASS at 12.00 MHz)`
  - `ddr3.clkoutd` : `54.85 MHz (PASS at 12.00 MHz)`
- Bitstream généré : `Ddr3TesterTop_oss.fs` (`4618824` octets, code de sortie `0`).

---

## 3. Comparaison avec le bitstream vendeur (`Ddr3TesterTop.fs`)

Analyse par tuile (`compare_lot4_fs.py`, `decode_lot4_diffs.py`, `inspect_diffs_detail.py`, `check_hclk_bits.py`) :
- **Banks** : `Bank 1/2 (0,55)` (`2/2` cfg) et `Bank 5/6 (54,0)` (`10/10` cfg) exacts bit à bit. `Bank 3/4 (54,55)` identiques au décodage (`BANK3: BANK_VCCIO=3.3`, `BANK4: IO_TYPE=SSTL, IO_BANK=I50, BANK_VCCIO=1.8`).
- **Horloge DDR3 `CK` et IOBs ligne 54** : `(54, 26)` (`21/21` cfg) et `23` autres tuiles IOB de la ligne `54` sont exactes bit à bit (`EXACT`).
- **DQS & DQ IOBs (`(54,20)`, `(54,36)`, `(54,11..13,15,17..19,21,31,37,38,40..44)`, `(54,33)`)** : décodage `gowin_unpack.parse_tile_` identique (`OSER8`, `IOBUF`, `OBUF`/`IBUF`), écarts limités à quelques bits d'attributs défaut/interne vendeur (`longval.IOB` `43/45` et `87/90/92`, `shortval.IOLOGICA` sur `(54,33)`).
- **`DLL (54,55)`** : bits actifs alignés (`GSR`, `ROSC`, `CLKMUX_SYSCLK`, `HCLKSEL`, `S0_HCLKSEL`, `S0_DIVSEL`, `S0_FORCE`), 1 seul bit différent côté vendeur : `(12, 67)` = `DLL0.S0_GSR`.
- **`DQS5 (54,10)` & `DQS6 (54,45)`** : `1` seul bit cfg différent sur chaque groupe (`longfuses.DQS.(19,)` = `(27, 12)`, lié à `DQS_NO_RESET`).
- **`rPLL` (`(45,1)/(45,2)` OSS vs `(9,1)/(9,2)` vendeur)** : paramètres décodés identiques (`FBDIV_SEL=44`, `IDIV_SEL=3`, `ODIV_SEL=2`, `DYN_SDIV_SEL=104`, `FBSEL="CLKFB3"`, `INSEL="CLKIN1"`).
- **`HCLK (54,27)/(54,28)`** : choix de pips/routage différents entre `router2` et l'IDE vendeur.

---

## 4. Non-régression et propreté Git (Lot 4)

- **Tests isolés `nextpnr --router router2` + `gowin_pack`** (`scratch/run_lot4_isolated_tests.py`) : `test_dqs_read2` et `test_lot4_cst` -> `rc=0` (`ISOLATED_TESTS_PASS`).
- **Suite Apicula (`pytest tests -k 'not fuzz' -v`)** : `15 passed, 7 skipped, 3 deselected, 12 subtests passed in 102.69s`, incluant `test_sstl15_and_elvds_iobuf_sstl15d_coexist_in_bank`.
- **Propreté Git (`git diff --check`)** : sortie `0` sur `E:\apicula`, `E:\yosys` et `~/nextpnr`.

---

## 5. Prochaine étape (Lot 5, en attente de reprise utilisateur)

Lot 4 arrêté ici à la demande de l'utilisateur avant de passer aux tests DDR3 complets sur le matériel / simulation complète (`Lot 5`).
