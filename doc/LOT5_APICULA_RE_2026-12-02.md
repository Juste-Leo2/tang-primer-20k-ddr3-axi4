# Lot 5 — Rétro-ingénierie Apicula / nextpnr (`GW2A-18C` / Tang Primer 20K)

Date : 2026-12-02  
Cible : `GW2A-18C` / `GW2A-LV18PG256C8/I7` (oracle Gowin IDE `1.9.11.03` via [gw_probe.py](file:///E:/tang-primer-20k-ddr3-axi4/tests/gw_probe.py)).  
État : **Étapes 1, 2 et 3 terminées** — prêt pour l'implémentation des correctifs dans `E:\apicula` et `~/nextpnr`.

---

## Étape 1 — Ponts `HCLK` inter-banques (`HCLK_IN* -> HCLK_BANK_OUT* -> HCLKMUX* -> HCLK_BANK_IN*`)

### 1. Problème observé dans Apicula / nextpnr
- Dans [gowin_pack.py](file:///E:/apicula/apycula/gowin_pack.py#L1294-L1301), `get_inter_hclk_fuses()` lève `raise Exception("HCLK")` dès qu'un routage emprunte `HCLK_BANK_OUT0` ou `HCLK_BANK_OUT1`.
- Dans la table `wire[48]` du `.fse` (`db.hclk_pips` dans [chipdb.py](file:///E:/apicula/apycula/chipdb.py)), seules les connexions avec fusible actif (`HCLK_BANK_OUT0 <- HCLK_IN1` et `HCLK_BANK_OUT1 <- HCLK_IN3`) sont listées ; les entrées par défaut (`HCLK_IN0` et `HCLK_IN2`) ainsi que l'entrée `000` de `HCLKMUX0/1` sont absentes.
- Dans [wirenames.py](file:///E:/apicula/apycula/wirenames.py), les IDs `1001..1008` ont une collision pré-5A : `HCLKMUX1` et les sorties `HCLK*_BANK_OUT*` sont écrasés par `LWSPINETL0..7` (`nextpnr` contourne temporairement uniquement `HCLK2_BANK_OUT0 -> LWSPINETL5` via `lw_hclk_map` dans [gowin_arch_gen.py](file://wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin_arch_gen.py)).

### 2. Décodage vérifié via `gw_sh.exe` (`BRGMUX0_INSEL` / `BRGMUX1_INSEL` et PIPs)
Chaque tuile `HCLK` dispose de deux mux inter-banques (`BRGMUX0` sur `HCLK_IN0/1 -> HCLK_BANK_OUT0`, `BRGMUX1` sur `HCLK_IN2/3 -> HCLK_BANK_OUT1`) :
- **`BRGMUX0_INSEL`** (`shortval['HCLK']` id `9`) active le pont 0 avec **`HCLK_IN0` par défaut**, et le fusible de PIP FSE `HCLK_BANK_OUT0 <- HCLK_IN1` bascule sur `HCLK_IN1`.
- **`BRGMUX1_INSEL`** (`shortval['HCLK']` id `11`) active le pont 1 avec **`HCLK_IN2` par défaut**, et le fusible de PIP FSE `HCLK_BANK_OUT1 <- HCLK_IN3` bascule sur `HCLK_IN3`.

| Tuile `HCLK` | Pont | `IN0` / `IN2` -> `BANK_OUT*` (sondes `gw_sh`) | `IN1` / `IN3` -> `BANK_OUT*` (sondes `gw_sh`) | PIP FSE `w48` |
| :--- | :--- | :--- | :--- | :--- |
| `(0, 27)` Top | `OUT0` | `(0, 16)` seul *(symétrie)* | **`(0, 16)` + `(0, 18)`** | `(0, 18)` |
| `(0, 28)` Top | `OUT1` | **`(0, 41)` seul** | **`(0, 41)` + `(0, 42)`** | `(0, 42)` |
| `(54, 27)` Bottom | `OUT0` | `(27, 16)` seul *(symétrie)* | **`(27, 16)` + `(27, 18)`** | `(27, 18)` |
| `(54, 28)` Bottom | `OUT1` | **`(27, 41)` seul** | **`(27, 41)` + `(27, 42)`** | `(27, 42)` |
| `(27, 0)` Left | `OUT0` | **`(12, 6)` seul** | **`(12, 6)` + `(12, 5)`** | `(12, 5)` |
| `(27, 0)` Left | `OUT1` | **`(12, 3)` seul** | `(12, 3)` + `(12, 4)` *(symétrie)* | `(12, 4)` |
| `(27, 55)` Right | `OUT0` | `(12, 61)` seul *(symétrie)* | **`(12, 61)` + `(12, 62)`** | `(12, 62)` |
| `(27, 55)` Right | `OUT1` | **`(12, 64)` seul** | **`(12, 64)` + `(12, 63)`** | `(12, 63)` |

*(Note : en présence d'un `DHCEN` sur le chemin de pont sur `(27, 0)`, le bit `(17, 7)` = `BRGMUX1_BRGSTOP` a aussi été observé, mais le contrôleur DDR3 n'utilise pas `DHCEN`.)*

### 3. Correspondance complète dans la tuile centrale `(27, 26)`
Dans `(27, 26)` (`clk_pip` / table `wire[38]`), les 2 multiplexeurs 8-vers-1 :
- **`HCLKMUX0`** (ID `1000`, fusibles `(24, 30), (24, 31), (25, 30)`) -> distribue vers `HCLK_BANK_IN0` des 4 bords,
- **`HCLKMUX1`** (ID `1001`, écrasé en `LWSPINETL0` dans Apicula, fusibles `(24, 48), (24, 49), (25, 49)`) -> distribue vers `HCLK_BANK_IN1` des 4 bords,

partagent exactement les 8 entrées suivantes :

| ID / Nom Apicula actuel | Bits `HCLKMUX0` / `HCLKMUX1` | Source physique réelle (vérifiée par `gw_sh`) |
| :--- | :--- | :--- |
| `1002` / `LWSPINETL1` | `111` | `(0, 27)` Top `HCLK0_BANK_OUT0` |
| `1003` / `LWSPINETL2` | `110` | `(0, 28)` Top `HCLK0_BANK_OUT1` |
| `1004` / `LWSPINETL3` | `101` | `(54, 28)` Bottom `HCLK1_BANK_OUT1` |
| `1005` / `LWSPINETL4` | `100` | `(54, 27)` Bottom `HCLK1_BANK_OUT0` |
| `1006` / `LWSPINETL5` | `011` | `(27, 0)` Left `HCLK2_BANK_OUT0` |
| `1007` / `LWSPINETL6` | `010` | `(27, 0)` Left `HCLK2_BANK_OUT1` |
| `1008` / `LWSPINETL7` | `001` | `(27, 55)` Right `HCLK3_BANK_OUT0` |
| *(absent du FSE)* | `000` (aucun bit à 1) | `(27, 55)` Right `HCLK3_BANK_OUT1` |

---

## Référence historique — `disable_plls` (`(9, 0)` et `(9, 55)` dans Apicula, commit de 2023)

Dans [chipdb.py](file:///E:/apicula/apycula/chipdb.py#L4707-L4712) :
```python
def disable_plls(dev, device):
    if device in {'GW2A-18C'}:
        # (9, 0) and (9, 55) are the coordinates of cells when trying to place
        # a PLL in which the IDE gives an error.
        dev.extra_func.setdefault((9, 0), {}).setdefault('disabled', {}).update({'PLL': True})
        dev.extra_func.setdefault((9, 55), {}).setdefault('disabled', {}).update({'PLL': True})
```

- **Origine git** : commit upstream Apicula `39c7601df9a73768df3139ad8067a9a24ccba232` (*« Adapting the packer to the alternative P&R (#184) »*, YRabbit, **31 août 2023**), dont le message précise : *« And also added very crude support for Tangnano20k, which is not working yet. »*
- **Signification** : lors du portage initial/expérimental de `GW2A-18C` pour la Tang Nano 20K, l'auteur a rencontré une erreur de l'IDE Gowin en essayant de placer une PLL en `(9, 0)` ou `(9, 55)` et a ajouté ce blocage volontaire (lu ensuite par [gowin_arch_gen.py](file://wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin_arch_gen.py#L1852-L1858) pour renommer ces tuiles en `*_disabled`).
- **Constat sur notre carte (`GW2A-LV18PG256C8/I7`, Tang Primer 20K)** : le build Gowin IDE `1.9.11.03` ([Ddr3TesterTop.fs](file:///E:/tang-primer-20k-ddr3-axi4/build_eda/impl/pnr/Ddr3TesterTop.fs)) ainsi que les sondes `gw_probe.py` placent `PLL_L[0]` précisément en `(9, 0..3)` avec `0` erreur. *(Inférence probable à vérifier à l'étape 3 : le blocage de 2023 venait soit du boîtier `QN88` de la Tang Nano 20K, soit d'une version antérieure de l'IDE, appliqué à tout `GW2A-18C` sans filtrer par boîtier.)*

---

## Étape 2 — Déclencheur de `UNK1105..1120 <- LWB0..7` dans `(54, 27)`

### 1. Constat expérimental (`gw_sh.exe`) : présent même sur `assign b = a;`
Sur un design combinatoire trivial sans horloge, sans `PLL`, sans `OSER8` et sans `HCLK` (`module top(input wire a, output wire b); assign b = a; endmodule`), `gw_sh.exe` active déjà par défaut **64 fusibles** (`16 × 4` tuiles) dans l'arbre `LW` (`LWT0..7` / `LWB0..7`) :
- `(0, 27)` : 16 bits (`LWSPINETR0..7 <- LWT0..7` et `LWSPINEBL0..7 <- LWT0..7`)
- `(17, 27)` : 16 bits (`LWSPINEB1R0..7 <- LWT0..7` et `UNK1049..1056 <- LWT0..7`)
- `(36, 27)` : 16 bits (`UNK1073..1080 <- LWB0..7` et `UNK1081..1088 <- LWB0..7`)
- `(54, 27)` : 16 bits (`UNK1105..1112 <- LWB0..7` et `UNK1113..1120 <- LWB0..7`)

*(Note sur `(27, 26..28)` : les `12 + 6 + 6` bits observés dans nos sondes en lignes `24..25` proviennent simplement de la table `const[4]` du `.fse`, déjà gérée par `db.const` dans Apicula et présente dans `build_oss`.)*

### 2. Rôle réel : réseau global `LW` (Long Wire) et polarité active à `0`
L'inspection de [Ddr3TesterTop.rpt.txt](file:///E:/tang-primer-20k-ddr3-axi4/build_eda/impl/pnr/Ddr3TesterTop.rpt.txt#L83-L115), de `GW2A-18C.dat` (`cmux_ins[74..89]` = `UNK154..169`) et des bitstreams `gw_sh` prouve la fonction exacte de ces 64 bits :
- Dans Gowin, les **8 lignes `LW`** (`LWT0..7` vers le haut depuis `(27, 27)`, `LWB0..7` vers le bas depuis `(27, 28..29)`) servent au routage global faible skew de signaux de contrôle à fort fanout (par ex. les **7 resets `fclkRstArea_rst_*`** dans `build_eda` : `LW | 7/8`).
- Ces 16 interrupteurs par tuile sont **actifs à l'état bas (`1` = branche coupée/isolée par défaut, `0` = branche connectée)** :
  - Sondes `C1` (`OSER8` en `C16`, reset `B7` via `LWT3 <- UNK169` en `(27, 27)`) : seul `(20, 58)` (`LWSPINETR3 <- LWT3`) passe à **`0`** dans `(0, 27)` (`15/16` à `1`).
  - Sonde `C2` (`OSER8` en `P15`, reset `B7` via `LWT3 <- UNK169`) : seul `(22, 59)` (`LWSPINEBL3 <- LWT3`) passe à **`0`** dans `(0, 27)` (`15/16` à `1`).
  - `build_eda` (`LWT4/5` et `LWB0..5, LWB7` actifs dans `(27, 27..29)` pour les 7 resets `LW`) :
    - dans `(17, 27)` : seuls `LWSPINEB1R4 <- LWT4` `(21, 59)` et `LWSPINEB1R5 <- LWT5` `(6, 59)` passent à **`0`** ;
    - dans `(36, 27)` : les branches utilisées de `LWB0..5, LWB7` passent à **`0`**, tandis que `LWB6` (inutilisé, `8e` ligne `LW` libre) reste à **`1`** sur ses 2 bits ;
    - dans `(54, 27)` : les 16 bits restent tous à **`1`**.

### 3. Conséquence pour Apicula / `build_oss`
`UNK1105..1120 <- LWB0..7` dans `(54, 27)` est **un faux positif** : ce n'est ni lié au DDR3 ni lié à `HCLK`, mais simplement l'état par défaut (`1` = isolé) des 8 lignes `LW` que `nextpnr`/Apicula n'exposent pas sur `GW2A-18C` (dans `build_oss`, les resets passent par du routage général normal et `LWB0..7` restent inutilisés). Aucune modification spécifique DDR3/HCLK n'est nécessaire sur ce point (sauf si l'on voulait un jour implémenter `LW` ou ces bits par défaut dans `db.const` pour zéro diff cosmétique, au risque de casser les tests non-feature d'Apicula).

## Étape 3 — Vérification des sites `PLL` sur `PBGA256` vs `QN88`

### 1. Résultats oracle `gw_sh.exe`
Test sur `GW2A-18C` / `GW2A-LV18PG256C8/I7` (Tang Primer 20K) et sur `GW2AR-18C` / `GW2AR-LV18QN88C8/I7` (Tang Nano 20K) via `INS_LOC "u_pll" ...` :

| Site / Coordonnées Apicula | `GW2A-LV18PG256C8/I7` (`gw_sh`) | `GW2AR-LV18QN88C8/I7` (`gw_sh`) |
| :--- | :--- | :--- |
| `PLL_L[0]` (`(9, 0..3)`) | **PASS** (`(9,1)=13`, `(9,2)=54`, `(9,3)=34` bits) | **FAIL** : `ERROR (CT1130) : Illegal PLL location 'PLL_L[0]'` |
| `PLL_R[0]` (`(9, 52..55)`) | **PASS** (`(9,52)=34`, `(9,53)=54`, `(9,54)=13` bits) | **FAIL** : `ERROR (CT1130) : Illegal PLL location 'PLL_R[0]'` |
| `PLL_L[1]` (`(45, 0..3)`) | **PASS** (`(45,1)=13`, `(45,2)=54`, `(45,3)=34` bits) | **PASS** |
| `PLL_R[1]` (`(45, 52..55)`) | **PASS** (`(45,52)=34`, `(45,53)=54`, `(45,54)=13` bits) | **PASS** |

*(Note sur `(9, 0)` dans `build_eda` : le seul bit `(22, 22)` détecté par `diff_fs.py` est simplement `pip: GBO0 <- GT00` du réseau d'horloge global `clkoutd`, pas un fusible `PLL` manquant.)*

### 2. Diagnostic complet dans Apicula / `nextpnr`
- **Pourquoi l'IDE échouait en 2023** : sur Tang Nano 20K (`GW2AR-LV18QN88C8/I7`), seuls 2 emplacements PLL (`PLL_L[1]` et `PLL_R[1]`) existent/sont routables, et l'IDE rejette `PLL_L[0]` et `PLL_R[0]` (`CT1130`). Comme [chipdb.py](file:///E:/apicula/apycula/chipdb.py#L5010-L5022) mutualise la même base `GW2A-18C.msgpack.xz` pour `GW2A-18C` et `GW2AR-18C`, `disable_plls()` ([chipdb.py](file:///E:/apicula/apycula/chipdb.py#L4707-L4712)) a bloqué `(9, 0)` et `(9, 55)` globalement pour toute la puce `GW2A-18C`.
- **Ce qui existe déjà dans Apicula** : dans `GW2A-18C.msgpack.xz`, les 4 nœuds de sortie `TLPLL0CLK0..3`, `TRPLL0CLK0..3`, `BLPLL0CLK0..3`, `BRPLL0CLK0..3` ainsi que les tables `shortval['PLL']` et `get_pll_bels()` ([gowin_pack.py](file:///E:/apicula/apycula/gowin_pack.py#L5481-L5487)) sont **déjà complets** pour `(9, 0)` et `(9, 55)`.
- **Pistes de correctif propre** : ne plus désactiver `(9, 0)` / `(9, 55)` au niveau global du silicium `GW2A-18C`, mais n'appliquer la restriction qu'à `GW2AR-18C` / boîtier `QFN88` (côté `nextpnr` ou selon la variante de part), tout en laissant les 4 PLL disponibles sur `GW2A-LV18PG256C8/I7` (`Tang Primer 20K`).

---

## Synthèse des correctifs à implémenter (prochaine étape)
1. **`HCLK` inter-banques (`E:\apicula` + `~/nextpnr`)** :
   - implémenter `get_inter_hclk_fuses()` dans [gowin_pack.py](file:///E:/apicula/apycula/gowin_pack.py#L1294-L1301) (`BRGMUX0_INSEL` / `BRGMUX1_INSEL`) ;
   - ajouter les arcs sans fusible `HCLK_IN0 -> HCLK_BANK_OUT0`, `HCLK_IN2 -> HCLK_BANK_OUT1`, `HCLKMUX0/1 <- HCLK3_BANK_OUT1` et résoudre la collision d'IDs `1001..1008` dans [chipdb.py](file:///E:/apicula/apycula/chipdb.py) / [wirenames.py](file:///E:/apicula/apycula/wirenames.py) / [gowin_arch_gen.py](file://wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin_arch_gen.py).
2. **`UNK1105..1120`** : rien à patcher (état par défaut actif-bas `1` du réseau `LW` non routé en OSS).
3. **Sites `PLL` `(9, 0)` / `(9, 55)`** : lever le blocage global `disable_plls` pour `GW2A-18C` / `PBGA256` tout en gardant `(9, 0)` / `(9, 55)` bloqués pour `GW2AR-18C` (`QN88` Tang Nano 20K).
