# Lot 3 — Support `DLL`, `DQS`, routage dédié et horloge rapide `HCLK` (`GW2A-18C`)

Compte rendu technique et méthodologique du **Lot 3**, couvrant les modifications dans `E:\apicula`, `~/nextpnr` (WSL2) et `E:\yosys` (sans aucun commit).

---

## 1. Objectif et blocages initiaux

Pour que le contrôleur DDR3 puisse compiler en open source (`yosys` -> `nextpnr-himbaechel` -> `gowin_pack`), il fallait prendre en charge :
1. **`DLL`** (génération de la phase `STEP[7:0]` et `LOCK`, paramètres `SCAL_EN`, `CODESCAL`, `DIV_SEL`, `DLL_FORCE`).
2. **`DQS`** (blocs DQS DDR3 par groupe d'octets : `G2,G3` = `DQS5`, `J5,K6` = `DQS6`, paramètres `DQS_MODE`, `HWL`, `GSREN`, `FIFO_MODE_SEL`, gestion du `RESET` statique vs dynamique).
3. **Les connexions matérielles dédiées** (sans PIPs généraux dans la matrice) :
   - `DLL.STEP[7:0]` -> `DQS.DLLSTEP[7:0]`
   - `IOB.O` (`ELVDS_IOBUF`) -> `DQS.DQSIN`
   - `DQS.DQSR90` -> `IDES8_MEM.ICLK`
   - `DQS.DQSW0` / `DQSW270` -> `OSER8_MEM.TCLK`
   - `DQS.WPOINT[2:0]` / `RPOINT[2:0]` -> `IDES8_MEM.WADDR[2:0]` / `RADDR[2:0]`
4. **Le routage rapide `DQS.FCLK` via `HCLK`** sur les deux moitiés du bord bas (`SECT0` à gauche et `SECT1` à droite pour les 2 octets DDR3 simultanés).

---

## 2. Découvertes par sondage différentiel `gw_sh.exe` et inspection chipdb

En croisant les bitstreams `gw_sh.exe` (`Gowin 1.9.11.03`) et les tables brutes de `GW2A-18C.msgpack.xz` / `GW2A-18C.dat` :

### A. `DLL` (4 coins : `(0,0)` TL, `(0,55)` TR, `(54,0)` BL, `(54,55)` BR)
- Les tables existaient déjà dans `GW2A-18C` : `db.logicinfo['DLL']` (index `0..20`) et `db.shortval[tt]['DLL0']` (4 tiletypes de coin `48, 49, 50, 51`, clés `(idx, 0)`), ainsi que `dat.portmap['DllIn']` / `['DllOut']` :
  - Entrées : `CLKIN -> CLK0`, `STOP -> D0`, `RESET -> LSR0`, `UPDNCNTL -> C0`.
  - Sorties : `STEP[0..3] -> F0..F3`, `STEP[4..7] -> Q0..Q3`, `LOCK -> Q6`.
- Fusibles `DLL0` (`(54, 55)` vérifié 1:1 contre `gw_sh`) :
  - Base active : `idx = 5` (`CLKSEL=SYSCLK`, `(10,67)`), `17` (`ROSC=ENABLE`, `(13,67)`), `18` (`ROUNDOFF=ENABLE`, `(14,67)`).
  - `SCAL_EN="true"` active `idx = 13` (`(3,67)`).
  - `CODESCAL` `"001".."111"` correspond à `idx = 6..12` (`"000"` = aucun bit).
  - `DIV_SEL=1'b1` active `idx = 14` (`(5,67)`).
  - `DLL_FORCE != 0` active `idx = 15`.
- Placement `gw_sh` : un `DQS` sur le bord bas (`Bank 4/5`) place automatiquement `DLL` au coin **BR `(54, 55)`** ; bord haut -> **TL `(0, 0)`** ; bord droit -> **TR `(0, 55)`** ; bord gauche -> **BL `(54, 0)`**.

### B. `DQS` (16 groupes `DQS0..15` sur les 4 bords)
- La table de fusibles `58` (`unknown_58`, renommée `'DQS'`) dans `db.longfuses[tt]` identifie exactement **16 tuiles vides** (4 par bord) :
  - Gauche (`0..3`) : `(9,0)`, `(18,0)`, `(36,0)`, `(45,0)`
  - Bas (`4..7`) : `(54,9)` (`DQS4`), `(54,10)` (`DQS5`, `G2,G3`), `(54,45)` (`DQS6`, `J5,K6`), `(54,46)` (`DQS7`)
  - Droit (`8..11`) : `(45,55)`, `(36,55)`, `(18,55)`, `(9,55)`
  - Haut (`12..15`) : `(0,46)`, `(0,45)`, `(0,10)`, `(0,9)`
- Brochage tissu vérifié sur `(54, 10)` :
  - Entrées : `RESET->LSR0`, `RDIR->A0`, `RLOADN->A1`, `RMOVE->A2`, `READ[0..3]->A3,A4,A5,A7`, `WDIR->B0`, `WLOADN->B1`, `WMOVE->B2`, `HOLD->B3`, `RCLKSEL[0..2]->C0..C2`, `WSTEP[0..7]->D3,D4,D5,D7,CLK2,LSR2,CE1,CE2`, `PCLK->CLK0`, `FCLK->FCLK`.
  - Sorties : `WPOINT[0..2]->F3,Q3,F5`, `RPOINT[0..2]->F2,Q2,F4`, `RBURST->F6`, `RVALID->Q5`.
  - Remarque `WPOINT`/`RPOINT` vs `IDES8_MEM` : `WADDR0..2`/`RADDR0..2` valent `-1` dans `GW2A-18C` `IologicAIn`, et sur un design à 2 octets (`b_dual_mem`), `dqs1_wpoint`/`dqs1_rpoint` reliés uniquement à `IDES8_MEM` ne génèrent **aucun PIP de routage général** (chemin interne dédié par groupe DQS). S'ils sont aussi lus en logique FPGA, ils sortent normalement par `F3/Q3/F5` et `F2/Q2/F4`.
- Fusibles `longfuses['DQS']` (`(54, 10)` / `(54, 45)`) :
  - Base active : `{8, 13, 14, 17, 18, 28}`.
  - Demi-bord éloigné du `DLL` (`is_far` : `DQS4/5` en bas, `DQS12/13` en haut, `DQS8/9` à droite, `DQS0/1` à gauche) : ajoute **`idx = 7`** (`(27, 8)` en bas).
  - `GSREN="false"` (défaut) : **`idx = 12`** (`(27, 7)`).
  - `RESET` absent ou constant (`0`/`1`, attribut `DQS_NO_RESET="1"`) : **`idx = 19`** (`(27, 12)`), absent quand `RESET` est un signal dynamique.
  - `HWL="true"` : **`idx = 29`** (`(27, 42)`).
  - `FIFO_MODE_SEL=1'b1` : **`idx = {6, 15}`**.
  - `DQS_MODE="X4"` : **`idx = {30, 31, 34, 35}`** (absents en `X2`).

### C. `HCLK` sur `DQS.FCLK`
- `DQS.FCLK` utilise les mêmes spines `HCLK_OUT0/2` (moitié gauche) et `HCLK_OUT1/3` (moitié droite) que `IOLOGICA`/`IOLOGICB`. Dans `b_dual_mem`, nextpnr route `BRPLL0CLK1 -> HCLK_IN0` vers **les deux** sections `HCLK0_SECT0_IN` et `HCLK0_SECT1_IN` sur `(54, 27)`.

---

## 3. Pièges rencontrés et résolus

1. **`DQS` dans `dat.compat_dict['Dqs']` et colonnes vides** :
   Aux coordonnées des tuiles `DQS` elles-mêmes (`(54, 10)`, `(54, 46)`, `(0, 10)`, `(0, 46)`), `compat_dict['Dqs']` vaut `-1` (car ces tuiles n'ont pas d'IOB), et `LA`/`RA` répètent la même valeur sur plusieurs lignes. Il ne faut pas indexer `compat_dict` sur la colonne de la tuile DQS : l'attribution des 16 groupes `0..15` doit se faire en triant les 4 tuiles de chaque bord (`L` croissant -> `0..3`, `B` croissant -> `4..7`, `R` décroissant -> `8..11`, `T` décroissant -> `12..15`), et `compat_dict['Dqs']` ne sert qu'à associer les coordonnées IO `(io_y, io_x)` à leur groupe.
2. **Déduplication `create_tiletype` dans `gowin_arch_gen.py`** :
   Les 4 tuiles `DQS` d'un même bord partagent le même `ttyp` (`73` en bas, `62` en haut). Si `extra_func[(y, x)]` était identique entre deux tuiles `DQS`, `gowin_arch_gen.py` réutiliserait le premier `TileType` sans exécuter `create_extra_funcs` pour les 3 autres. Stocker `dqs_group` (unique `0..15`) et `hclk_pips` dans `extra_func` évite cette collision ; en plus, `io_dqs_bels` est peuplé directement dans `create_extra_data` à partir de `db.extra_func`.
3. **Espace final ajouté par Yosys/nextpnr dans `pnr.json`** :
   Les chaînes composées uniquement de `0`/`1` comme `CODESCAL = "101"` ou l'attribut `DQS_NO_RESET = "1"` sont sérialisées par nextpnr avec un espace final (`"101 "`, `"1 "`) pour les distinguer des vecteurs de bits. Sans `.strip()` dans `gowin_pack.py`, les bits `CODESCAL` et `DQS_NO_RESET` étaient silencieusement ignorés.
4. **Reconstruction `chipdb_builder.py` sous Gowin Education** :
   `chipdb_builder.py GW2A-18C` échoue sur `KeyError: ('GW2A-18C', 'PBGA256S')` car l'édition Gowin Education locale ne contient que `PBGA256.json`. La logique ajoutée dans `apycula/chipdb.py` a donc été appliquée sur `GW2A-18C.msgpack.xz` tout en préservant l'ensemble des packages amont.
5. **Yosys (`E:\yosys`)** :
   `DQS` existait déjà dans `techlibs/gowin/cells_sim.v` (lignes 1040-1060), donc **seule** la blackbox `DLL` (commit `777a47b04` sur la branche PR `dev`, avec `tests/arch/gowin/dll.ys` allégé à `select -assert-count 1 t:DLL` suite au retour de review) est nécessaire côté Yosys.

---

## 4. Fichiers modifiés et vérifications

- **Apicula (`E:\apicula`, branche `ddr3-gw2a`, non commité)** :
  - [apycula/chipdb.py](file:///E:/apicula/apycula/chipdb.py) : table `58: 'DQS'`, `fse_create_dll`, `fse_create_dqs`, raccord `DQS.FCLK` dans `fse_create_hclk_nodes`.
  - [apycula/GW2A-18C.msgpack.xz](file:///E:/apicula/apycula/GW2A-18C.msgpack.xz) : régénéré/patché avec les 4 `DLL` et 16 `DQS`.
  - [apycula/gowin_pack.py](file:///E:/apicula/apycula/gowin_pack.py) : `belre`, `get_DLL_fuses`, `get_DQS_fuses`.
  - [tests/test_dll_dqs.py](file:///E:/apicula/tests/test_dll_dqs.py) : 3 tests unitaires (`GW2ADllDqsTests`).
- **nextpnr (`~/nextpnr` dans WSL2, non commité)** :
  - `himbaechel/uarch/gowin/constids.inc`, `gowin.h`, `gowin_arch_gen.py`, `gowin_utils.h`, `gowin_utils.cc`, `pack.h`, `pack.cc` (`pack_dqs`, `pack_dll`), `gowin.cc` (`is_hclk_user`, `get_nets`, `postRoute`).

### Résultats vérifiés
- Build `cmake --build ~/build-nextpnr --target nextpnr-himbaechel-gowin-chipdb nextpnr-himbaechel` : **13/13 OK** (code `0`).
- Validation end-to-end (`lot3_e2e.py` : `yosys` + `DQS` amont de `cells_sim.v` -> `nextpnr-himbaechel` -> `gowin_pack`) sur `b_g2g3_rst`, `b_g2g3_rst0`, `b_dual_mem` (`1x DLL + 2x DQS + 2x OSER8_MEM + 2x IDES8_MEM`) vs `gw_sh.exe` : **`only_ap=[], only_gw=[]`** sur `DLL @(54,55)`, `DQS5 @(54,10)` et `DQS6 @(54,45)`.
- `pytest E:\apicula\tests -k "not fuzz" -v` : **14 passed, 7 skipped, 3 deselected, 12 subtests passed**.
- `git diff --check` : code `0` dans `E:\apicula`, `~/nextpnr` et `E:\yosys`.
