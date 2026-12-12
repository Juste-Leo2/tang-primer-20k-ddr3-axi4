# LOT5 — Topologie interne des Long Wires (`LW` / `BUFS[0..7]`) sur GW2A-18C

> **Date** : 2026-12-03  
> **Portée** : Documentation complète vérifiée (FSE + DAT + `build_eda/impl/pnr/Ddr3TesterTop.fs` + 13 bitstreams différentiels contrôlés via `gw_sh.exe`) en vue du câblage dans `E:\apicula` et du routage global dans `~/nextpnr`.  
> **Statut** : Analyse en lecture seule terminée — prêt pour implémentation (aucun fichier d'Apicula ou de `nextpnr` n'a été modifié à ce stade).

---

## 1. Résumé exécutif & pourquoi modéliser les `LW`

Sur `GW2A-18C`, la ressource **`LW` (Long Wire)** offre **8 réseaux globaux rapides à faible skew** (`BUFS[0..7]`), utilisés massivement par l'IDE Gowin pour distribuer des signaux de contrôle ou d'horloge issus du fabric logique (`CLK resource LW: 7/8` dans `build_eda` pour `fclkRstArea_rst_{dqs0,dqs1,dq0a,dq0b,dq1a,cmd_a,cmd_b}`).

Dans la chaîne OSS actuelle (`Apicula` + `nextpnr-himbaechel`):
- **`GW2A-18C.msgpack.xz`** ne contient **aucun nœud (`db.nodes`)** reliant les épines horizontales `LW` aux entrées `CLK2` (`UNK154..169`) ni aux branches verticales `LT*`. Seuls des alias `PCLKL/R/T*` existent.
- **`db.segments`** ne contient que **130 segments** sur les **336** (`3 bandes × 8 canaux × 14 colonnes de tap`) réellement présents sur le silicium (`(18, 0..3)` sont absents, et `(0, 0..3)` / `(36, 0..7)` incomplets), car `create_segments` filtre selon des fils de routage général (`A6/B6/A7/B7`).
- **`nextpnr` (`cst.cc:261`)** parse déjà `CLOCK_LOC "<net>" BUFS[0..7];`, mais `allocate_longwire(...)` est commenté (`// if (!allocate_longwire(...))`).
- **`gowin_pack.py`** laisse les 16 verrous d'isolation des épines `(0,27), (17,27), (36,27), (54,27)` à **`0` (`ACTIVE`)** par défaut au lieu de **`1` (`ISOLATED`)** (`build_oss/Ddr3TesterTop.fs` a `[]` sur `(0,27)`).

---

## 2. Vue d'ensemble de la topologie matérielle (`GW2A-18C`)

La grille logique du `GW2A-18C` mesure **55 lignes (`y = 0..54`) × 56 colonnes (`x = 0..55`)** (coordonnées Apicula 0-based ; la colonne centrale se divise exactement entre **Left `x = 0..27`** et **Right `x = 28..55`**).

```
[Driver FF/LUT]
      │  (routage général)
      ▼
(r, c).CLK2 ─────── 16 entrées fixes (dat.cmux_ins[74..89] → UNK154..UNK169)
      │
      ▼
(27, 26..29) ────── Mux centraux : LWT0..6 @(27,27), LWT7 @(27,26)
      │                           LWB0..6 @(27,28), LWB7 @(27,29)
      │             (Chaque canal LWTi/LWBi accepte 2 PCLK* + 10/16 UNK15x)
      ├─────────────────────────────────────────┐
      ▼                                         ▼
 LWTi (bandes 0 et 1)                      LWBi (bande 2)
      ├──▶ (0, 27)  [y = 0..18]                 └──▶ (36, 27) [y = 37..54]
      └──▶ (17, 27) [y = 19..36]                     (54, 27 : toujours isolé à 1)
             │                                              │
             ▼  2 pass-gates ACTIVE-LOW (0=ON, 1=OFF)       ▼
      ┌──────┴──────┐                                ┌──────┴──────┐
      ▼             ▼                                ▼             ▼
  Left (0..27)  Right (28..55)                   Left (0..27)  Right (28..55)
      │                                              │
      ▼  Taps verticaux en ligne r_tap ∈ {0, 18, 36} à tap_x % 4 == (3 - (ch % 4)) % 4
  SS00 ──▶ LT02 (r=0) / LT00 (r=18,36)   [ch 0..3]
  SS40 ──▶ LT13 (r=0) / LT10 (r=18,36)   [ch 4..7]
      │
      ▼  Descente verticale sur la colonne tap_x (portée y_band)
  LT01 [ch 0..3] / LT04 [ch 4..7]
      │
      ▼  à chaque ligne cible y ∈ y_band, dans la seule tuile (y, tap_x)
  LBO0 <- LT01 [ch 0..3]   ou   LBO1 <- LT04 [ch 4..7]
      │
      ▼  Distribution horizontale locale sur 4 colonnes [tap_x-1 .. tap_x+2] ∩ [0..55]
  (y, x).LB{ch}1  ──▶  LSR0..2 / CE0..2 / CLK0..2 / X01..X08 (pips locaux du sink)
```

---

## 3. Détail vérifié étage par étage

### Étage 1 — Les 16 points d'entrée `CLK2` (`UNK154..UNK169`)

Dans `dat.cmux_ins` (`GW2A-18C.dat`), les index `74..89` (IDs `clknames_pre5a` `154..169`, `wire_idx = 126` = `CLK2`) définissent 16 tuiles uniques réparties autour de la croix centrale et des 4 bords I/O (attention : `dat.cmux_ins` est 1-based `(row, col)`, à convertir en `(row-1, col-1)` 0-based) :

| Wire ID | Nom Apicula | `dat.cmux_ins` (1-based) | Tuile `(y, x)` (0-based) | Position sur la puce | Observé actif dans |
|---:|---|---|---:|---|---|
| 154 | `UNK154` | `[19, 30, 126]` | `(18, 29)` | Colonne centrale R, bande 1 | — |
| 155 | `UNK155` | `[28, 30, 126]` | `(27, 29)` | Centre R | — |
| 156 | `UNK156` | `[19, 27, 126]` | `(18, 26)` | Colonne centrale L, bande 1 | — |
| 157 | `UNK157` | `[28, 27, 126]` | `(27, 26)` | Centre L | `build_eda` (`LWT5`, `LWB5`) |
| 158 | `UNK158` | `[37, 30, 126]` | `(36, 29)` | Colonne centrale R, bande 2 | `p_all_lw`, `p_ch4_all`, `p_c27_ch0`, `p_c54_ch1`, `build_eda` (`LWB3`) |
| 159 | `UNK159` | `[37, 27, 126]` | `(36, 26)` | Colonne centrale L, bande 2 | `build_eda` (`LWB1`) |
| 160 | `UNK160` | `[46, 30, 126]` | `(45, 29)` | Colonne centrale R, bande 2 | `build_eda` (`LWB2`) |
| 161 | `UNK161` | `[46, 27, 126]` | `(45, 26)` | Colonne centrale L, bande 2 | `build_eda` (`LWB0`) |
| 162 | `UNK162` | `[1, 31, 126]` | `(0, 30)` | Bord haut R | `p_b0r` (`LWT0`) |
| 163 | `UNK163` | `[26, 56, 126]` | `(25, 55)` | Bord droit haut | — |
| 164 | `UNK164` | `[26, 1, 126]` | `(25, 0)` | Bord gauche haut | `p_b1l` (`LWT0`) |
| 165 | `UNK165` | `[1, 26, 126]` | `(0, 25)` | Bord haut L | — |
| 166 | `UNK166` | `[55, 31, 126]` | `(54, 30)` | Bord bas R | — |
| 167 | `UNK167` | `[33, 56, 126]` | `(32, 55)` | Bord droit bas | — |
| 168 | `UNK168` | `[55, 26, 126]` | `(54, 25)` | Bord bas L | `build_eda` (`LWB7`) |
| 169 | `UNK169` | `[33, 1, 126]` | `(32, 0)` | Bord gauche bas | `p_b2l`, `p_b3l`, `build_eda` (`LWT4`, `LWB4`) |

> **Point de blocage actuel dans Apicula** (`chipdb.py:4077-4114`) : `get_logic_clock_ins` itère jusqu'à `TRMDCLK1` (`152`) et ignore `154..169`.

---

### Étage 2 — Multiplexeurs centraux `(27, 26..29)` et contrainte de connectivité partielle

Les 16 mux `LWT0..7` (demi-haut : bandes 0 et 1) et `LWB0..7` (demi-bas : bande 2) ne sont **pas** tous dans une seule tuile, et chaque canal ne voit que **10 des 16 `UNK15x`** + **2 `PCLK*`** (`db[y,x].clock_pips` les contient déjà intégralement) :

| Tuile (`ttyp`) | Mux présents | Sources `PCLK*` + `UNK154..169` exactes |
|---|---|---|
| `(27, 26)` `ttyp 81` | `LWT7` | `PCLKB1, PCLKT0` + `UNK{155,157,158,159,160,161,162,165,167,168}` |
| `(27, 27)` `ttyp 82` | `LWT0` | `PCLKR1, PCLKT0` + `UNK{154,156,158,159,160,161,162,164,166,168}` |
| `(27, 27)` `ttyp 82` | `LWT1` | `PCLKR0, PCLKT1` + `UNK{154,155,156,157,158,159,163,165,166,168}` |
| `(27, 27)` `ttyp 82` | `LWT2` | `PCLKB0, PCLKL0` + `UNK{154,155,156,157,160,161,163,164,167,168}` |
| `(27, 27)` `ttyp 82` | `LWT3` | `PCLKB1, PCLKL1` + `UNK{155,157,158,159,160,161,163,164,166,169}` |
| `(27, 27)` `ttyp 82` | `LWT4` | `PCLKL0, PCLKR1` + `UNK{154,156,158,159,160,161,163,165,167,169}` |
| `(27, 27)` `ttyp 82` | `LWT5` | `PCLKL1, PCLKR0` + `UNK{154,155,156,157,158,159,162,164,167,169}` |
| `(27, 27)` `ttyp 82` | `LWT6` | `PCLKB0, PCLKT1` + `UNK{154,155,156,157,160,161,162,165,166,169}` |
| `(27, 28)` `ttyp 83` | `LWB0..6` | Sources identiques deux à deux à `LWT0..6` (ex. `LWB0 == LWT0`, `LWB3 == LWT3`) |
| `(27, 29)` `ttyp 84` | `LWB7` | Sources identiques à `LWT7` (`PCLKB1, PCLKT0` + `UNK{155,157,158,159,160,161,162,165,167,168}`) |

> **Conséquence pour le routeur** : si un driver est envoyé vers `(32, 0)` (`UNK169`), il **ne peut pas** alimenter les canaux `0`, `1`, `2` ou `7` ; il doit passer par `3`, `4`, `5` ou `6` (exactement ce qu'a fait `gw_sh` sur `p_b2l`/`p_b3l` en choisissant `ch3` avec `u_drv -> (32,0).CLK2`).  
> À noter aussi : un même `UNK15x` peut entrer sur **la paire `LWTi` et `LWBi` du même canal `i`** quand le signal couvre à la fois les bandes `0..1` et `2` (ex. `ch4` et `ch5` dans `build_eda`, `ch0` dans `p_all_lw`, `ch4` dans `p_ch4_all`).

---

### Étage 3 — Splitters de bande (polarité *active-low*) & ponts HCLK

Quatre tuiles sur la colonne `x = 27` contrôlent l'injection depuis `LWTi`/`LWBi` vers les deux demi-épines horizontales (`Left = x ∈ [0..27]`, `Right = x ∈ [28..55]`) :

| Tuile (`ttyp`) | Bande de lignes couverte | Entrée | Fil Apicula **Left (`0..27`)** | Fil Apicula **Right (`28..55`)** | État au repos / Preuves différentielles |
|---|---|---|---|---|---|
| `(0, 27)` `ttyp 8` | Bande 0 : `y = 0..18` (tap `y = 0`) | `LWT0..7` | `LWSPINETR0..7` | `LWSPINEBL0..7` *(nom trompeur !)* | `1 = ISOLÉ`, `0 = ACTIF` (`p_b0r` sur cols 40..43 coupe uniquement `LWSPINEBL0` à `0`) |
| `(17, 27)` `ttyp 6` | Bande 1 : `y = 19..36` (tap `y = 18`) | `LWT0..7` | `LWSPINEB1R0..7` *(nom trompeur !)* | `UNK1049..1056` | `1 = ISOLÉ`, `0 = ACTIF` (`p_b1l`, `p_b2l`, `p_c27_ch0` coupent uniquement `LWSPINEB1R{0,3}` à `0`) |
| `(36, 27)` `ttyp 7` | Bande 2 : `y = 37..54` (tap `y = 36`) | `LWB0..7` | `UNK1073..1080` | `UNK1081..1088` | `1 = ISOLÉ`, `0 = ACTIF` (`p_b3l`, `p_c27_ch0` coupent `UNK1073/1076` à `0` ; `p_c54_ch1` coupe `UNK1082` à `0`) |
| `(54, 27)` `ttyp 11` | — *(inutilisé)* | `LWB0..7` | `UNK1105..1112` | `UNK1113..1120` | Toujours **`1` (`ISOLATED`)** dans toutes les sondes et dans `build_eda` (y compris pour les I/O en `y = 54`). |

**Pièges critiques vérifiés** :
1. **Frontière centrale entre Left et Right** : la colonne `x = 27` appartient à **Left** (`x <= 27`), et **`x = 28..55`** à **Right** (`x >= 28`). Prouvé directement par `p_c27_ch0` (FFs en `(40,27)` et `(42,27)`, `u_out` en `(35,27)` : seuls `UNK1073` et `LWSPINEB1R0` passent à `0`, tandis que `UNK1081` et `UNK1049` restent à `1`).
2. **Polarité inverse `wire[38]`** : dans la table `.fse` (`wire[38]`), chaque arc `LWTi/LWBi -> LWSPINE*` associe un fusible positif unique `+(fr, fc)` qui code l'état **ISOLÉ (`1`)** et **non** l'état actif (`0`). Une puce vide Gowin IDE (`p_all_no`) a les **64 bits = `1`** (`16 × 4`). Aujourd'hui `build_oss` les laisse à `0` !
3. **Ponts `wire[2]` en `(1,9), (1,45), (17,9), (17,45), (35,9), (35,45), (53,9), (53,45)` (`ttyp 117..124`)** : ils contiennent 8 pips `LWSPINE* <- LWSPINE*` dans `wire[2]`. L'inspection de `p_all_no`, `p_all_lw` et `build_eda` (qui utilise abondamment `x = 0..8` et `x = 46..54`) montre que **tous leurs fusibles sont à `0` (`False`) en permanence**. Ne jamais les activer à `1` lors du pack !

---

### Étage 4 — Taps verticaux (`y ∈ {0, 18, 36}`) et règle des 4 colonnes

Sur chaque demi-épine horizontale active, seules les colonnes de tap correspondant au canal s'activent dans la ligne d'entrée de la bande (`y = 0`, `y = 18` ou `y = 36`) :

- **Formule de colonne de tap (`tap_start = [3, 2, 1, 0]`)** :
  - Canal `ch ∈ {0, 4}` : **`tap_x % 4 == 3`** (`3, 7, 11, 15, 19, 23, 27 | 31, 35, 39, 43, 47, 51, 55`)
  - Canal `ch ∈ {1, 5}` : **`tap_x % 4 == 2`** (`2, 6, 10, 14, 18, 22, 26 | 30, 34, 38, 42, 46, 50, 54`)
  - Canal `ch ∈ {2, 6}` : **`tap_x % 4 == 1`** (`1, 5, 9, 13, 17, 21, 25 | 29, 33, 37, 41, 45, 49, 53`)
  - Canal `ch ∈ {3, 7}` : **`tap_x % 4 == 0`** (`0, 4, 8, 12, 16, 20, 24 | 28, 32, 36, 40, 44, 48, 52`)

- **Portée horizontale d'un tap `tap_x`** (prouvée par `db.segments`, `p_all_lw`, `p_b2l`, `p_b3l`, `p_c54_ch1`, `build_eda`) :
  - Cas général : **`[tap_x - 1, tap_x, tap_x + 1, tap_x + 2]`**, borné à `[0, 55]`.
  - Bord gauche (quand `tap_x < 4`, si `tap_x - 4 < 0`) : `tap_x = 3` couvre **`0..5`** (cas de `ch0/4`), `tap_x = 2` couvre **`0..4`** (`ch1/5`), `tap_x = 1` couvre **`0..3`** (`ch2/6`), `tap_x = 0` couvre **`0..2`** (`ch3/7`).
  - Bord droit (`54, 55`) : `tap_x = 55` couvre `54..55` (`ch0/4`), `tap_x = 54` couvre `53..55` (`ch1/5`), `tap_x = 53` couvre `52..55` (`ch2/6`), `tap_x = 52` couvre `51..54` (et `55`? À vérifier si un I/O en `c=55` sur `ch3/7` peut être servi — en pratique `col 55` n'a que `IOLOGICA/B`).

- **Pip FSE exact dans `(y_tap, tap_x)` (`wire[2]`, actif à `1`)** :
  - **`y_tap = 0`** (`ttyp 8, 50, 51, 59, 61, 62, 66`) :
    - `ch 0..3` : **`LT02 <- SS00`** (`(26, 44)` ; en col 0 `ttyp 50` : `(26, 52)`)
    - `ch 4..7` : **`LT13 <- SS40`** (`(26, 54)` ; en col 0 `ttyp 50` : `(26, 62)`)
  - **`y_tap = 18` et `y_tap = 36`** (`ttyp 7, 20..28, 33, 38`) :
    - `ch 0..3` : **`LT00 <- SS00`** (`(22, 23)` ; en col 0 `ttyp 33` : `(22, 31)`)
    - `ch 4..7` : **`LT10 <- SS40`** (`(22, 38)` ; en col 0 `ttyp 33` : `(22, 46)`)
  > **Note FSE** : Dans le `.fse` brut, ces arcs apparaissent sous forme `SS00 <- LT02` / `SS40 <- LT13` / `SS00 <- LT00` / `SS40 <- LT10` avec un **fusible positif unique**. Dans `GW2A-18C.msgpack.xz`, ils sont déjà dans `tile.pips['LT02']['SS00']`, etc.

---

### Étage 5 — Descente (`LT01`/`LT04`), distribution locale (`LBO0`/`LBO1` -> `LB{ch}1`) & partage `LT`

1. Dans la tuile de destination `(y_sink, tap_x)` (`y_sink ∈ bande`), la branche verticale se raccorde par **un seul fusible positif** :
   - `ch 0..3` : **`LBO0 <- LT01`** (`(22, 57)` dans les tuiles logiques standards `ttyp 12, 17`, etc.)
   - `ch 4..7` : **`LBO1 <- LT04`** (`(23, 57)` dans `ttyp 12, 17`, etc.)
2. De `(y_sink, tap_x).LBO0` (ou `LBO1`), le signal irrigue **`LB{ch}1`** dans toutes les colonnes servies `x ∈ [min_x .. max_x]` sur la même ligne `y_sink`.
3. Dans chaque tuile `sink` `(y_sink, x_sink)`, le routeur local connecte `LB{ch}1` directement à la broche cible (`LSR0..2 <- LB{ch}1`, `CE0..2 <- LB{ch}1`, `CLK0..2 <- LB{ch}1`, ou via `X01..X08 <- LB{ch}1` puis `LSR*/CE*`).
4. **Partage avec le routage général et `alonenode_6`** :
   - Les fils verticaux `LT00/LT10/LT02/LT13` et `LT01/LT04` servent **aussi** de segments verticaux longs pour le routage normal (`A6/B6 -> LT00`, `A7/B7 -> LT10`, etc. — observé dans `build_eda`). Dès qu'un `LW` occupe un triplet `(bande, tap_x, ch)`, `nextpnr` doit **réserver** ce segment `LT` pour empêcher un net normal d'y entrer.
   - Les fusibles d'isolation `alonenode_6` (`LT00, LT10, LT02, LT13`, ex. `[(20,19),(23,14)]` en `ttyp 21`) sont **`[False, False]` (`0`) dans 100 % des bitstreams Gowin IDE observés** (`p_all_no`, `p_all_lw`, `p_b1l_lw`, `p_b3l_lw`, `build_eda`).

---

## 4. Table Oracle complète sur `build_eda` (`Ddr3TesterTop.fs`, 7/8 `LW`)

État extrait bit-à-bit de `build_eda/impl/pnr/Ddr3TesterTop.fs` + `Ddr3TesterTop_tr_content.html` :

| Canal | Net Verilog identifié (si connu) | Entrée `CLK2` (`UNK15x`) | `(0,27)` | `(17,27)` (L / R) | `(36,27)` (L / R) | Taps actifs (`y=18` ; `y=36`) | Principaux sinks `Row 54` (`LBO*` / IOs DDR3) |
|---|---|---|---|---|---|---|---|
| **`ch0`** | *(non attribué nommément ; source près de `(45,26)`)* | `UNK161` @(45,26) via `LWB0` | Off | Off / Off | **L=0** / R=1 | `36`: `19, 23` | `LBO0`: `54,19`, `54,23` (cols `20, 23`) |
| **`ch1`** | **`rst_dqs1`** (`R43C27` -> `dQS_2` `R56C45`) | `UNK159` @(36,26) via `LWB1` | Off | Off / Off | L=1 / **R=0** | `36`: `34, 38, 46` | `LBO0`: `54,34`, `54,38`, `54,46` (cols `36, 39, 45`) |
| **`ch2`** | *(non attribué nommément ; source près de `(45,29)`)* | `UNK160` @(45,29) via `LWB2` | Off | Off / Off | **L=0** / R=1 | `36`: `17, 21` | `LBO0`: `54,17`, `54,21` (cols `17, 18, 19, 21`) |
| **`ch3`** | **`rst_dqs0`** (`R44C23` -> `dQS_1` `R56C12`) | `UNK158` @(36,29) via `LWB3` | Off | Off / Off | **L=0** / R=1 | `36`: `12, 16` | `LBO0`: `54,12`, `54,16` (cols `11, 12, 13, 15`) |
| **`ch4`** | *(haut fanout L+R + bord gauche)* | `UNK169` @(32,0) via `LWT4+LWB4` | Off | **L=0** / R=1 | **L=0 / R=0** | `18`: `3` ; `36`: `3, 7, 23, 35` | `LBO1`: `54,3`, `54,7`, `54,23`, `54,35` |
| **`ch5`** | *(haut fanout L+R + bord gauche)* | `UNK157` @(27,26) via `LWT5+LWB5` | Off | **L=0** / R=1 | **L=0 / R=0** | `18`: `2` ; `36`: `2, 6, 30, 50, 54` | `LBO1`: `54,2`, `54,6`, `54,30`, `54,50`, `54,54` |
| **`ch6`** | *(non utilisé)* | — | Off | Off / Off | Off / Off | — | *(1 tap `54,33` provient d'un routage général sur `LT04`)* |
| **`ch7`** | *(non attribué nommément ; source près de `(54,25)`)* | `UNK168` @(54,25) via `LWB7` | Off | Off / Off | L=1 / **R=0** | `36`: `36, 40` | `LBO1`: `54,36`, `54,40` (cols `37, 38, 40, 41`) |

---

## 5. Blueprint d'implémentation précis (`E:\apicula` & `~/nextpnr`)

### 5.1 Modifications requises dans `E:\apicula`

1. **`apycula/chipdb.py`** :
   - **Entrées `CLK2 -> UNK154..UNK169`** : étendre `get_logic_clock_ins` (lignes 4077–4114) ou ajouter une structure dédiée pour lire `dat.cmux_ins[74..89]` (`154..169`) et enregistrer les `16` liaisons `(row, col).CLK2 <-> center.UNK15x`.
   - **Segments verticaux complets (`create_segments`, lignes 3726–3840)** : aujourd'hui, `GW2A-18C` n'émet que 130 segments au lieu de `3 × 8 × 14 = 336` parce que la condition de création exige `top_gate_wire` / `bottom_gate_wire` (`A6/B6/A7/B7`). Pour `LW` (`SS00`/`SS40` existent dans **toutes** les colonnes des lignes `0, 18, 36`), générer tous les `(y, tap_x, i)` pour `y ∈ {0, 18, 36}`, `i ∈ 0..7`, `tap_x % 4 == (3 - (i % 4)) % 4`, avec `[min_x, max_x]` exact (clamped `[tap_x-1 .. tap_x+2]`, étendu à `0` si `tap_x < 4`, `55` si `tap_x >= 53`), `top_wire = LT02/LT13` (y=0) ou `LT00/LT10` (y=18,36), `bottom_wire = LT20/LT30` (y=0,18) ou `LT02/LT13` (y=36).
   - **Nœuds globaux (`db.nodes`)** :
     - `(r_in, c_in).CLK2 -> (27, 26..29).UNK15x`
     - `(27, 27).LWT0..6 / (27, 26).LWT7 -> (0, 27).LWT0..7` et `(17, 27).LWT0..7`
     - `(27, 28).LWB0..6 / (27, 29).LWB7 -> (36, 27).LWB0..7`
     - Demi-épines horizontales vers taps de colonne (`SS00` si `i<4`, `SS40` si `i>=4`) :
       - `(0,27).LWSPINETR{i}` -> `(0, tap_x <= 27).SS00/SS40` ; `(0,27).LWSPINEBL{i}` -> `(0, tap_x >= 28).SS00/SS40`
       - `(17,27).LWSPINEB1R{i}` -> `(18, tap_x <= 27).SS00/SS40` ; `(17,27).UNK{1049+i}` -> `(18, tap_x >= 28).SS00/SS40`
       - `(36,27).UNK{1073+i}` -> `(36, tap_x <= 27).SS00/SS40` ; `(36,27).UNK{1081+i}` -> `(36, tap_x >= 28).SS00/SS40`
     - Descente & branche locale : `(y_tap, tap_x).{top_wire}` <-> `(y_sink, tap_x).{LT01/LT04}`, et `(y_sink, tap_x).{LBO0/LBO1}` -> `(y_sink, x ∈ [min_x..max_x]).LB{i}1`.
   - **Neutraliser `wire[2]` sur `ttyp 117..124` (`(1,9), (1,45), ...`)** : ne pas laisser les arcs `LWSPINE* <- LWSPINE*` être packés à `1` (sur silicium ils valent toujours `0`).
2. **`apycula/gowin_pack.py`** :
   - Gérer la **polarité active-low** des `16 × 3` (et `16` à `(54,27)`) verrous `wire[38]` en `(0,27), (17,27), (36,27), (54,27)` : initialiser tous les `64` fusibles à **`1` (`ISOLATED`)**, puis effacer à **`0` (`ACTIVE`)** uniquement les `(src=LWTi/LWBi, dst=LWSPINE*/UNK10*)` effectivement empruntés par un pip routé dans le netlist.
   - Ne **pas** émettre `alonenode_6` (`1`) quand le comportement silicium Gowin IDE est à `0` (vérifier si `SEG_WIRES_TO_ISOLATE` est souhaité uniquement pour segments généraux ou à supprimer pour `LW`).

### 5.2 Modifications requises dans `~/nextpnr/himbaechel/uarch/gowin/`

1. **`gowin_arch_gen.py`** :
   - Construire les nœuds `LW` (ou consommer les nouveaux `db.nodes` / `db.segments` + `unk154..169`) dans `create_global_nodes` / `create_chip`. Conserver intact le workaround de collision d'ID `1001..1008` (`LWSPINETL0..7` vs `HCLK*_BANK_OUT*` aux lignes 558–566).
   - Veiller à ce que `is_global_pip` ou `is_segment_pip` (`gowin_utils.cc` + `gowin.cc:274,280`) exclue les pips `LWT/LWB` et `LWSPINE*` du routeur général tout en bloquant l'usage concurrent des fils `LT00/LT10/LT02/LT13/LT01/LT04` déjà réservés par un `LW`.
   - Modèle de timing : `db.wire_delay` a déjà les délais pour `LWSPINE*` (`chipdb.py:6900`) ; compléter/vérifier les délais `UNK15x -> LWT/LWB -> LT -> LBO -> LB{i}1`.
2. **`cst.cc`** (lignes 173, 255–263) :
   - Décommenter / activer `allocate_longwire(ni->second.get(), lw_idx)` lorsque la contrainte `.cst` contient `CLOCK_LOC "<net>" BUFS[0..7];` (et décider d'une politique de sélection automatique `BUFS` pour les resets/horloges haute fanout ou guidée par `.cst`).
3. **`globals.cc`** :
   - Ajouter `route_longwire(...)` appelé avant/avec `route_globals` et **avant** le routeur général :
     1. Choisir (ou lire de `BUFS[i]`) un canal `i ∈ 0..7` libre dont au moins un `UNK15x` compatible avec `LWTi`/`LWBi` est routable depuis le driver (idéalement le `CLK2` `(r, c)` le plus proche du driver sur ce sous-ensemble de 10 entrées).
     2. Router `driver -> (r_in, c_in).CLK2 -> UNK15x -> LWTi` (si besoin bandes 0 ou 1) et/ou `LWBi` (si besoin bande 2).
     3. Pour chaque bande `b ∈ {0, 1, 2}` et chaque côté `side ∈ {Left (x<=27), Right (x>=28)}` contenant au moins un sink, activer le splitter correspondant à `(0,27) / (17,27) / (36,27)` et calculer la liste des `(bande, tap_x)` nécessaires (`min_x <= x_sink <= max_x` et `tap_x % 4 == (3 - i%4)%4`).
     4. Activer `(y_tap, tap_x).LT* <- SS00/SS40`, descendre sur `LT01/LT04`, activer `(y_sink, tap_x).LBO{0/1} <- LT01/LT04`, puis router localement `(y_sink, x_sink).LB{i}1 -> pin_sink` (via `LSR*/CE*/CLK*/X0*`).
     5. Verrouiller tous les nœuds/pips `LW` et les segments `LT` occupés afin que `router1`/`router2` et `route_segmented` ne les écrasent pas.

---

## 6. Inventaire des artefacts & commandes reproductibles (`scratch/`)

Toutes les expériences sont reproduites dans `C:\Users\leona\.gemini\antigravity\brain\a37e8f0d-68f8-4ec1-a8a3-3540c48266b5\scratch\` :

- **Sondes `gw_sh.exe` générées (`scratch/lw_probes/`)** :
  - `p_all_no` / `p_all_lw` (48 DFFs sur 6 lignes × 8 cols, `BUFS` -> ch0)
  - `p_ch4_all` (`BUFS[4]` -> ch4)
  - `p_b3c10_no` / `p_b3c10_lw`, `p_b0r_no` / `p_b0r_lw`, `p_b1l_no` / `p_b1l_lw`, `p_b2l_no` / `p_b2l_lw`, `p_b3l_no` / `p_b3l_lw` (isolation bande par bande)
  - `p_c27_ch0` (`R41C28`, `R43C28` -> preuve `c=27 ∈ Left`) et `p_c54_ch1` (`R41C55`, `R43C55` -> preuve bord droit `tap_x=54`)
- **Scripts Python d'analyse (lecture seule)** :
  - `scratch/run_lw_probe2.py`, `scratch/run_lw_probe_c27.py`
  - `scratch/diff_lw_probes.py`, `scratch/diff_lw_probes2.py`, `scratch/diff_lw_c27.py`
  - `scratch/inspect_lw_fse_and_taps.py`, `scratch/inspect_lw_exact_eda.py`, `scratch/inspect_lw_c27_and_nets.py`, `scratch/inspect_lw_center_and_edge.py`, `scratch/check_eda_row_taps.py`
