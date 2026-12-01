# Lot 5 : Journal technique timing, PLL0 et routage HCLK (2026-12-01)

Complément à [LOT5_ROADMAP.md](file:///e:/tang-primer-20k-ddr3-axi4/doc/LOT5_ROADMAP.md) résumant les diagnostics et avancées réalisées depuis le dernier état connu (`Ddr3TesterTop_rstfix_no33.fs`), pendant l'exécution du P&R `HCLK0` unifié.

---

## 1. Sommes-nous proches de la fin ?

**Oui sur l'investigation, avec encore 2 verrous matériels ciblés à fermer avant le `[PASS]` complet :**

- **Verrou déjà levé côté P&R / architecture** :
  - Placement des 8 bascules `fclkRstArea_rst_*_s1` (`nextpnr`, déjà commité).
  - Fermeture timing (`CLEAR/PRESET -> Q` faux arc supprimé dans [gowin.cc](file:///wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin.cc), `clkoutd > 82 MHz` PASS).
  - Réactivation du PLL réel utilisé par l'IDE Gowin (`X0Y9/PLL` en `(9, 0)` dans [gowin_arch_gen.py](file:///wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin_arch_gen.py)).
  - Identification des **deux bugs racine** qui empêchaient `nextpnr` + `Apicula` d'utiliser le chemin direct `PLL -> HCLK_IN1 -> HCLK_BANK_OUT0 -> HCLKMUX0 -> (54, 27) HCLK0` utilisé par la référence Gowin `PASS`.
- **Ce qu'il reste concrètement** :
  1. Finir de valider sur `COM8` l'alignement HCLK complet (sans split vers `(54, 28)` / `HCLK_OUT2`) et identifier pourquoi le write-leveling OSS verrouille autour de `wstep ≈ 0x0B` (replié à `W=05` quand `C < 8`) au lieu de `W=1A` sur le bitstream Gowin (`io_ck` / phase `HCLK` ou fuse `inter_hclk`).
  2. Une fois `[PASS]` stable sur `COM8`, reporter proprement les correctifs dans `E:\apicula`, `~/nextpnr` et `ddr3/src/ddr3/phy/GowinDdr3Phy.scala`, puis rejouer `mill.bat` + `pytest` + `fpga_run.py`.

---

## 2. Étapes réalisées depuis le dernier rapport

### 2.1 Isolement des fuses `(54, 33)` (`CKE`) et effet du placement (`seed 2`)

- Ajout des bits `(54, 33)` `[(26,22),(26,24),(26,26)]` dans `with33` : **régression** au démarrage à froid (`W=05 P=0 S=1 R=1 C=2`, `G=89AB456789AB4567`). L'exclusion `no33` est conservée.
- Test `--seed 2` (`Ddr3TesterTop_rstfix_s2_no33.fs`, toujours sur `X0Y45/PLL`) : **Phase 1 et Phase 1b (`DDR3_DM`) PASSED**, échec uniquement en Phase 3 (`sBulkReadR` : `E=5AA55AA500000001`, `G=5AA5555500000FF1`), confirmant une sensibilité timing / phase horloge et non un bug fonctionnel de `DQ[0..14]`.

### 2.2 Correction du faux chemin critique timing `CLEAR/PRESET -> Q` (`nextpnr`)

- **Cause** : `gowin_arch_gen.py` ajoutait des arcs combinatoires `CLEAR -> Q` / `PRESET -> Q` sur les bascules `DFFC`/`DFFP`, créant des faux chemins à `-6.7 ns` (`clkoutd` reporté à `50-58 MHz` alors que la cible est `75.94 MHz`).
- **Correctif expérimental** ([gowin.cc](file:///wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin.cc)) : `GowinImpl::getCellDelay()` rejette les arcs `CLEAR/PRESET -> Q`.
- **Résultat STA (`r2_tmg.log`)** : `io_fclk: 629.72 MHz` (PASS), `ddr3.clkoutd: 88.07 MHz` (PASS à `75.94 MHz`, slack min `+852 ps`).
- **Verdict `COM8`** (`tmg_no33`) : `W=05 P=0 S=0 R=2 C=4`, `G=40070443092B4D6F` -> le timing interne seul ne suffit pas ; la calibration reste décalée sur `W=05`.

### 2.3 Réactivation de `X0Y9/PLL` (`(9, 0)`) et comparaison avec la référence Gowin `PASS`

- **Constat** : Apicula marquait `(9, 0)` (`X0Y9/PLL`, `PLL_L[0]`) comme désactivé, forçant `nextpnr` sur `X0Y45/PLL`, alors que le bitstream Gowin `PASS` place le `rPLL` en `(9, 0)`.
- **Test `pll0`** ([gowin_arch_gen.py](file:///wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin_arch_gen.py) débloqué pour `(9, 0)`) : zéro différence de config PLL sur `(9, 0..3)` vs Gowin, mais `COM8` reste à `W=05 P=2 S=1 R=2 C=6` (`G=A101A000A101A000`).

### 2.4 Diagnostic des 3 ruptures du chemin direct `PLL -> HCLK -> HCLKMUX0`

La comparaison bit à bit de `build_eda\impl\pnr\Ddr3TesterTop.fs` (`PASS`) vs OSS a montré comment Gowin distribue `io_fclk` :

`TLPLL0CLK0 (9, 0) -> HCLK_IN1 (27, 0) -> HCLK_BANK_OUT0 (27, 0) -> HCLKMUX0 (27, 26) -> HCLK_BANK_IN0 (54, 27) -> HCLK0_SECT0_IN & HCLK0_SECT1_IN` (`(54, 28)` inutilisée).

Ce chemin était cassé à 3 niveaux dans la chaîne OSS :

1. **Collision de noms de fils dans Apicula** ([wirenames.py](file:///E:/apicula/apycula/wirenames.py)) : dans `clknames_pre5a`, les IDs `1001..1008` (`HCLKMUX1` et `HCLK0_BANK_OUT0..HCLK3_BANK_OUT0`) sont écrasés par `LWSPINETL0..7`. En `(27, 26)`, le pip matériel `HCLKMUX0 <- HCLK2_BANK_OUT0` s'appelle donc `HCLKMUX0 <- LWSPINETL5`, ce qui casse la construction des nœuds inter-banques (`HCLK2_BANK_OUT0` reste isolé).
2. **Filtre `global_pip_filter` dans `nextpnr`** ([globals.cc](file:///wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/globals.cc#L83-L86)) : interdisait `PLL_O -> id_HCLK` depuis `src_wire`, forçant `io_fclk` à passer par `SPINE -> GT -> GB -> LBDHCLK0/BBDHCLK0/BBDHCLK1` (latence élevée et séparation de la ligne 54 entre `(54, 27)` et `(54, 28)`).
3. **Stub manquant dans Apicula** ([gowin_pack.py](file:///E:/apicula/apycula/gowin_pack.py#L1294-L1301)) : `get_inter_hclk_fuses()` lève `Exception("HCLK")` sur `HCLK_BANK_OUT0/1`. En `(27, 0)`, le bitstream Gowin `PASS` active `(12, 6)` en plus du pip `(12, 5)` (`HCLK_BANK_OUT0 <- HCLK_IN1`).

### 2.5 Premiers essais HCLK directs sur `COM8` et explication de `W=05`

- **Essai `hclk_no33`** (`HCLK0_BANK_OUT0` en `(0, 27)` sans fuse `inter_hclk`) : `R=0 C=0`, `G=0000000000000000` (aucune capture en ligne 54).
- **Essai `test_27_0`** (patch des fusibles exacts Gowin en `(27, 0)` incluant `(12, 6)` et bascule de `(27, 26)` sur `LWSPINETL5`, mais avec `X10Y54/DQS` resté routé sur `(54, 28)` via `LWSPINETL0`) : `G=5283572C02202002 H=42A41FA544000404`, **`W=05 P=0 S=0 R=0 C=0`**.
  - Cela prouve que `(27, 0)` + `(12, 6)` alimente bien `HCLKMUX0 -> (54, 27)`, mais `X10Y54/DQS` (`DQS0`) restait déporté sur `(54, 28)` (`HCLK_OUT2`) via `LWSPINETL0`.
- **Explication de `W=05`** dans [Ddr3ControllerCore.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3ControllerCore.scala#L1218-L1235) : quand la calibration de lecture échoue à atteindre `score >= 8`, le contrôleur re-teste `wstep - 6` et `wstep + 6` ; le verrouillage initial du write-leveling OSS se fait donc vers `wstep ≈ 0x0B` (`11 - 6 = 0x05`) au lieu de `0x1A` sur Gowin.

---

## 3. Tâche actuellement en cours

- Limitation temporaire de `lw_hclk_map` dans [gowin_arch_gen.py](file:///wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin_arch_gen.py) à `HCLK2_BANK_OUT0 -> LWSPINETL5` uniquement (sans `LWSPINETL0`/`HCLKMUX1`), avec le fuse `(12, 6)` en `(27, 0)` injecté au packing.
- Objectif du run en cours (`task-7188`) : forcer **tous** les `IOLOGIC` et les **deux** `DQS` (`X10Y54` et `X45Y54`) sur `(54, 27) HCLK0` (ligne `(54, 28)` vide comme sur Gowin) puis tester immédiatement sur `COM8`.
