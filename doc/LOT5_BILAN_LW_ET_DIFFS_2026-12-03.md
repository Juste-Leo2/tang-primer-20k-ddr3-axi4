# Bilan Lot 5 — Long Wires nextpnr, diffs bitstream vs Gowin & pistes temporelles (2026-12-03)

## 1. État de la chaîne OSS au 3 décembre 2026

1. **Apicula (`E:\apicula`, tests `pytest`)** : modèle `GW2A-18C` LW (`CLK2 <-> UNK154..169`, `LWT/LWB`, splitters actifs à `0`, nœuds verticaux et `LBO*`, suppression des arcs parasites) validé (`28 passed, 7 skipped`).
2. **`nextpnr-himbaechel` (`/home/leonard/nextpnr`)** : support `CLOCK_LOC ... BUFS|BUFS[0..7]` + promotion auto haut-fanout + correction `backwards_bfs_route` commité et validé par **5/5 tests E2E** (`test_lw_nextpnr_e2e.py`).
3. **Build & test matériel sur FPGA physique (`COM8`)** :
   - Premier run sans `LW` sur les resets IO ([src/tang20k.cst](file:///E:/tang-primer-20k-ddr3-axi4/src/tang20k.cst)) : aucun net en `LW` (`13` nets en `route_segmented`), calibration `[DDR3-OK] W=05 P=0 S=0 R=0 C=0` suivie d'un `[FAIL] A=00000000` immédiat.
   - Run avec [src/tang20k_nextpnr.cst](file:///E:/tang-primer-20k-ddr3-axi4/src/tang20k_nextpnr.cst) (`CLOCK_LOC` `BUFS` sur les 8 `fclkRstArea_rst_*`) :
     - **8/8 canaux `LW` utilisés** (`dq1b -> LB01`, `dq1a -> LB11`, `dq0b -> LB21`, `dq0a -> LB31`, `cmd_a -> X05`, `dqs1 -> LB51->X05`, `dqs0 -> LB61->X05`, `cmd_b -> LB71`).
     - `nextpnr` `seed=1` PASS (`io_fclk: 575.04 MHz`, `clkoutd: 91.62 MHz`), pack `4511 KiB`, flash SRAM OK (`2.81s`).
     - UART `COM8` (fenêtre `20s`) :
       ```text
       [BOOT] DDR3 Core
       [DDR3-OK] W=02 P=0 S=0 R=2 C=6
       [uart] Summary: boot=True passes=0 fails=0
       ```
     - La calibration PHY progresse (`R=2 C=6`, 0 `[FAIL]` immédiat), mais aucun `[PASS]` ni `[FAIL]` n'arrive en `20 s`, ce qui indique très probablement un **blocage (stall AXI)** en Phase 1 ou Phase 2 de `Ddr3MemtestEngine` (`testBursts = 1024` prendrait autrement quelques ms à `75.94 MHz`).

---

## 2. Différences restantes (`build_oss/Ddr3TesterTop.fs` vs `build_eda/impl/pnr/Ddr3TesterTop.fs`)

Comparaison effectuée via Apicula (`chipdb.tile_bitmap`, `gowin_unpack.parse_tile_`) :

### 2.1 Ligne PHY DDR3 (`row 54`, 56 tuiles)
- **0 différence de BELs décodées** sur l'ensemble des 56 tuiles de `row 54` (`IOB`, `IOLOGIC`, `DQS`, `DLL`, `CLKDIV`, `BANK`).
- **1 seule tuile** présente 3 fusibles hors-pip différents : `(54, 33)` (`gw-os = [(26, 22), (26, 24), (26, 26)]`, `os-gw = []`).
  - Sur `(54, 33)`, `build_eda` et `build_oss` décodent exactement les mêmes BELs (`{'IOBA': {'OBUF'}, 'IOBB': {'IBUF'}}`, soit `DDR3_CKE`).
  - La différence vient du routage de traversée dans `(54, 33)` : `build_eda` y route `CLK0<-GB20`, `GBO0<-GT00`, `LBO1<-LT04`, `X01<-LB61`, ce que `build_oss` n'utilise pas.

> **Faut-il retourner dans Apicula pour les 56 tuiles de `row 54` ?**
> **Non.** Toutes les BELs PHY DDR3 (`DQS`, `DLL`, `IOLOGIC`, `IOB`, `BANK`, `CLKDIV`) et leurs fusibles de configuration sur `row 54` sont alignés à l'identique (à l'exception de ces 3 bits de traversée/horloge sur `(54, 33)` sans impact BEL sur `DDR3_CKE`).

### 2.2 Autres tuiles non-LOGIC
- **`DDR3_nCS` non contraint dans le `.cst`** : placé automatiquement en `(26, 0)` par Gowin vs `(14, 0)` par OSS (`Warning: IO 'DDR3_nCS_OBUF_O' is unconstrained`).
- **Banque top (`row 0`)** : `(0, 0)` diffère sur `BANK0`/`BANK7` non utilisées (`3.3/1.8` en Gowin vs `1.2` en OSS) ; OSS configure `IBUF` par défaut sur les I/O top inutilisés `(0, 1..26)` + quelques bits `(26, 30)/(27, 28)`.
- **Tuiles `RPLLB`** : le `rPLL` principal `(9, 0)` concorde, mais les tuiles voisines `RPLLB` diffèrent (`(9, 53)`, `(45, 2)` côté OSS vs `(45, 53)` côté Gowin).
- **Bandes `DSP` (`row 18`, `(36, 10)`), `DQS (36, 0)`, `BSRAM (9, 37..38) / (27, 50)`** : écarts réguliers de 1 à 6 bits (horloges/nœuds horizontaux de traversée et ressources non-DDR3).

### 2.3 Infrastructure Long Wires et mux central `(0/17/27/36, 25..29)`
- Les deux flux passent par `UNK154..169 -> LWT/LWB -> splitters` :
  - `build_eda` active 7 canaux LW (en `(36, 27)` : `LWB0..5, 7`, avec `UNK1073` sur `LWB0` ; en `(17, 27)` : seulement `LWT4/5`).
  - `build_oss` active les 8 canaux `0..7` (avec branches en `(17, 27)` et `(0, 27)`).
- Au mux central `(27, 25..29)`, les horloges utilisent des index `SPINE*` différents, et `build_eda` emprunte aussi `P27A/P36A/P37A/P47A` (`TRMDCLK0` / `TLPLL0CLK1`).

---

## 3. Facteurs ayant une influence temporelle pour la suite

1. **`--ignore-rel-clk` et périmètre de [src/ddr3_nextpnr.sdc](file:///E:/tang-primer-20k-ddr3-axi4/src/ddr3_nextpnr.sdc)** :
   - Le SDC contraint les 4 horloges (`sys_clk`, `ddr3.clkoutd`, `io_fclk`, `io_ck`) séparément, mais `oss-flow.py` passe `--ignore-rel-clk`.
   - Conséquence : les chemins inter-domaines (`clkoutd <-> io_ck <-> io_fclk`, rapportés à `6.31 ns / 5.57 ns / 2.61 ns / 1.82 ns` dans `Ddr3TesterTop_nextpnr_seed1.log`) ainsi que les contraintes I/O DDR3 (`DQ`/`DQS`/`CK`/commandes) ne guident pas le placement-routage de `nextpnr`.
2. **Latence asymétrique des canaux LW (`1 hop` vs `2 hops` via `X05`)** :
   - Les canaux `0..3` et `7` atteignent `LSR*` en **1 hop** (`LB*1 -> LSR*`), alors que `4..6` passent en **2 hops** (`LB*1 -> X05 -> LSR*`).
   - Dans le run actuel, `cmd_a` (`ch4`), `dqs1` (`ch5`) et `dqs0` (`ch6`) sont tombés sur les canaux à 2 hops. Or ces signaux sont cadencés sur `io_fclk` (`303.77 MHz`), où la phase exacte de relâchement de `RESET` sur `DQS` / `OSER8` est critique.
3. **Arbre d'horloge central (`SPINE*` vs `P27A/P36A/P37A/P47A`)** :
   - Des branches d'horloges globales différentes changent le skew relatif entre `io_fclk` (`IOLOGIC`/`DQS`), `io_ck` et `clkoutd` (domaine du contrôleur/bridge).
4. **Placement de `DDR3_nCS` et des bascules critiques (`clkoutd`)** :
   - `DDR3_nCS` laissé libre (`(14, 0)` vs `(26, 0)`), plus la dispersion HeAP/SA sur les chemins `clkoutd` et le `bridge` CDC (`cmdQueue` / `wFifo`).

---

## 4. Suite recommandée

1. **Diagnostiquer le blocage après `[DDR3-OK]`** : vérifier dans `Ddr3MemtestEngine` / `Ddr3TesterTop` quel état ou handshake AXI reste bloqué (Phase 1 vs Phase 2, `aw.ready` / `b.valid` / `ar.ready` / `r.valid`).
2. **Optimiser l'assignation `BUFS[0..7]` dans [src/tang20k_nextpnr.cst](file:///E:/tang-primer-20k-ddr3-axi4/src/tang20k_nextpnr.cst)** :
   - Placer prioritairement les resets critiques `fclkRstArea_rst_dqs0`, `dqs1` et `cmd_*` sur les canaux 1-hop (`BUFS[0..3]`, `BUFS[7]`), voire n'assigner en `LW` que les nets pertinents.
   - Contraindre `DDR3_nCS` dans [src/tang20k_nextpnr.cst](file:///E:/tang-primer-20k-ddr3-axi4/src/tang20k_nextpnr.cst) si sa position impacte les commandes DDR3.
3. **Vérifier le timing inter-domaines et I/O** : comparer les rapports de timing Gowin (`build_eda/impl/pnr/Ddr3TesterTop.tr.html` / `.rpt.txt`) avec `Ddr3TesterTop_nextpnr.log` pour identifier d'éventuels chemins CDC ou I/O trop longs sans contrainte sous `--ignore-rel-clk`.
