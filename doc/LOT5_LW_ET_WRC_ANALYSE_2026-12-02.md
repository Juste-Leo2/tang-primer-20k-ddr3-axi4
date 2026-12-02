# Lot 5 — Analyse `LW` (`LB41`/`LB51`) et diagnostic `W, R, C`

Date : 2026-12-02  
Cible : `GW2A-18C` (Tang Primer 20K), oracle Gowin IDE (`build_eda`) vs flow OSS (`oss-flow.py`).  
État au moment de la pause :
- Repo `tang-primer-20k-ddr3-axi4` : propre (`src/ddr3_nextpnr.sdc`, `oss-flow.py` committés).
- `~/nextpnr` : correctif `globals.cc` (`HCLK` symétrique) committé ; ajout des cellules de timing `IOLOGIC` / `DQS` dans [gowin_arch_gen.py](file:///\\wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin_arch_gen.py#L2169-L2210) en local (validé sur seed 1, `io_fclk` `547.35 MHz`, `clkoutd` `90.19 MHz`).
- `E:\apicula` : aucune modification non committée.

---

## 1. Résumé des mesures matérielles comparées

| Run / Build | HCLK bridge | Timing `IOLOGIC`/`DQS` | UART `[DDR3-OK]` | Memtest |
| :--- | :--- | :--- | :--- | :--- |
| Oracle Gowin IDE (`build_eda`) | `X0Y27` | Complet | `W=1A P=0 S=0 R=4 C=8` | **`[PASS]`** |
| OSS `task-10536` | `X27Y0` | Non | `W=0E P=0 S=0 R=2 C=2` | `[FAIL]` |
| OSS `task-10576` | `X0Y27` | Non | `W=05 P=0 S=0 R=0 C=0` | `[FAIL]` |
| OSS `task-10712` | `X0Y27` | Oui | `W=05 P=0 S=0 R=0 C=0` | `[FAIL]` |

---

## 2. Pourquoi `LB41` / `LB51` (et le réseau `LW`) ne sont pas utilisés par `nextpnr`

Gowin utilise les fils longs (`LW`, `Long Wires`) à deux échelles distinctes :

### A. Segments locaux de colonne (`db.segments`) — déjà dans Apicula & `nextpnr`
- Dans [chipdb.py](file:///E:/apicula/apycula/chipdb.py#L3698-L3816), Apicula définit `130` segments locaux sur `GW2A-18C` (`18` lignes × `3–4` colonnes : `LT02/13/00/10/20/30 -> LT01/04 -> LBO0/1 -> LB*1`).
- Dans `nextpnr`, [`route_segmented`](file:///\\wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/globals.cc#L756-L1310) ne sait router **que** sur ces `db.segments` en entrant via une broche de LUT locale (`A6/A7/B6/B7`). `build_oss` utilise déjà ces segments au centre de la puce (lignes `17..44`).
- **Pourquoi ils ne couvrent pas nos resets DDR3 :**
  1. Pour le tiers bas `(37, 54)`, `_segment_data['GW2A-18C']` n’a de portes d’entrée qu’en `bottom_row = 54` (`A6/A7/B6/B7`). Or [`remove_iologic_segment_ends`](file:///E:/apicula/apycula/chipdb.py#L3820-L3830) supprime tout segment dont une porte entre en collision avec `IOLOGICA.SETN='A6'` ou `IOLOGICA.SDTAP='B6'`. Pour `idx 4/5` (`LB41`/`LB51`) sur `y=37..54`, il ne reste plus que **3 colonnes sur 56** : `(36, 10, 5)` (`x=9..12`), `(36, 46, 5)` (`x=45..48`) et `(36, 55, 4)` (`x=54..55`) — c’est-à-dire uniquement les colonnes sans `IOLOGICA` (`DQS`/`BANK`).
  2. Les nets `rst_cmd_a/b` ont chacun `20` sinks répartis à la fois sur la colonne `0` (`y=28..52`) et sur la rangée `54` (`x=1..53`), hors de portée d’un segment local 18×4.

### B. Arbre `LW` global (`LWT/LWB -> LWSPINE*`) — manquant dans `db.nodes` d’Apicula
- Dans `build_eda` ([Ddr3TesterTop.rpt.txt](file:///E:/tang-primer-20k-ddr3-axi4/build_eda/impl/pnr/Ddr3TesterTop.rpt.txt#L85-L115)), **7/8 canaux `LW`** portent les resets PHY (`rst_cmd_a`, `rst_cmd_b`, `rst_dq0a`, `rst_dq0b`, `rst_dq1a`, `rst_dqs0`, `rst_dqs1`).
- L’inspection du bitstream `build_eda` montre le chemin exact utilisé par Gowin IDE :
  - **Entrée au centre** `(27, 27..29)` : `UNK157..169 -> LWT4/5` et `LWB0..5/7`.
  - **Spines verticaux / jonctions** : `(0, 27) LWSPINETR/BL0..7 <- LWT0..7`, `(17, 27) LWSPINEB1R*/UNK1049..1056 <- LWT*`, `(36, 27) UNK1074..1087 <- LWB*`, `(54, 27) UNK1105..1120 <- LWB0..7`.
  - **Sortie aux tuiles cibles (`row 54` et `col 0`)** : `LBO1 <- LT04 -> LB41/LB51 -> X05/X08 -> LSR0/1` pour `rst_cmd_a/b`, et `LSR0/1 <- LB01/LB11/LB21/LB31/LB71` direct pour `rst_dq*`/`rst_dqs*`.
- **État dans Apicula :** les PIPs/clkpips unitaires dans chaque tuile **sont déjà dans `GW2A-18C.msgpack.xz`**, mais **`db.nodes` ne contient pas le câblage topologique reliant ces fils entre tuiles** (cf. [chipdb.py](file:///E:/apicula/apycula/chipdb.py#L6902-L6904) : `# possibly LW wires for large chips, for now assign dummy value`). Tant que ces nœuds globaux ne sont pas construits dans Apicula et routés dans `nextpnr`, `nextpnr` ne peut pas utiliser `LW`/`LB41`/`LB51` sur les bords I/O.

---

## 3. Explication vérifiée pour `W`, `R`, `C`

### A. Preuve que `W=05, C=0` = échec complet (timeout) du Write Leveling
- Dans [`Ddr3ControllerCore.scala`](file:///E:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3ControllerCore.scala#L550-L568), le Write Leveling interdit tout verrouillage si `wstep.asUInt < 8`. En l’absence d’écho avant `wlevel_tries === 511`, il sort avec la sentinelle **`wstep = 8'hFF` (`255`)**.
- Ensuite dans [`READ_CALIB`](file:///E:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3ControllerCore.scala#L1218-L1259), comme `C=0` (`bestCnt === 0 < 8`), la boucle `wTry` sauvegarde `wBase = wstep` (`0xFF`), teste `wTry=1` (`wBase - 6 = 0xF9`, score `0`), puis `wTry=2` (`wBase + 6 = 0x05` mod `256`, score `0`). À la fin de `wTry=2`, `bestCnt < bestWCnt` (`0 < 0`) est faux : **`wstep` reste bloqué à `0x05`** (`0xFF + 6`), et `best_rot` reste à `0`.
- Inversement, `task-10536` (`W=0E, R=2, C=2`) avait **réellement verrouillé** WL (`wstep = 0x0E`, ~`14 × 25 ps`) et obtenu un début de fenêtre de lecture (`C=2/8` à `R=2`).

### B. Pourquoi cet échec et ce décalage malgré un `HCLK` identique à `build_eda`
Les bitstreams montrent que `build_eda` (`W=1A, R=4, C=8`) et `build_oss` `task-10712` (`W=05, R=0, C=0`) ont des fuses **100 % identiques** sur `HCLK` (`(27,0)`, `(27,26)`, `(54,27)`), sur `DQS_1`/`DQS_2` et sur le `rPLL`. Deux écarts expliquent le comportement observé :

1. **Skew et latence des resets `OSER8`/`OSER8_MEM`/`DQS` routés en fabric général (cause critique de `W=05, C=0`) :**
   - Dans `build_eda` ([Ddr3TesterTop_tr_content.html](file:///E:/tang-primer-20k-ddr3-axi4/build_eda/impl/pnr/Ddr3TesterTop_tr_content.html)), grâce au réseau `LW`, `rst_cmd_a` arrive sur ses 10 `OSER8` avec un délai uniforme de **`2.016 ns`**, `rst_cmd_b` sur ses 10 `OSER8` avec **`2.453 ns`** uniforme (0 ps de skew entre broches), et `rst_dq*`/`rst_dqs*` entre **`1.054 ns` et `1.234 ns`**.
   - Dans `build_oss`, tous ces resets passent par **`53` à `57` sauts généraux** (`W211/E271/S272/...`) étalés de `(0,28)` à `(54,53)` : dans `task-10712`, `rst_cmd_b` atteint `2.85 ns` max (`3.58 ns` en `task-10576`, pour `tCK = 3.292 ns`). Un relâchement de `OSER8.RESET` décalé entre bits d’adresse/commande (`A[13:0]`, `BA`, `nRAS`, `nCAS`, `nWE`) ou `DQ`/`DQS` corrompt les commandes `MR` (dont `MR1` d’entrée Write Leveling) et casse l’alignement écriture/lecture (`W=05`, `C=0`).

2. **Chemin différent pour `DDR3_CK` (`io_ck`) vs `io_fclk` (explique le décalage `W=1A, R=4` vs `W=0E, R=2`) :**
   - `DDR3_CK` (`(54,26)/A0`) passe dans `build_eda` par `P36A <- TLPLL0CLK1 -> ... -> GB60 -> SN10 -> N111 -> A0`, alors que dans `build_oss` il passe par `SPINE17 <- TLPLL0CLK1 -> GT00 -> GBO0 -> GB10 -> EW10 -> E111 -> A0`. Ce changement de chemin décale la phase `CK` vs `DQS`/`io_fclk` et modifie donc `W` et `R`. Entre `task-10536` (`X27Y0`) et `task-10576`/`10712` (`X0Y27`), le changement d’entrée `HCLK` + le re-routage général de `rst_cmd` fait basculer WL du verrouillage (`W=0E`) au timeout (`0xFF -> 0x05`).

---

## 4. Commandes d’analyse utiles (boîte à outils)

Toutes ces analyses sont en lecture seule. Pour exécuter les scripts Python qui importent `apycula` (`msgspec`/`msgpack` installés dans le venv WSL), utiliser l’interpréteur `/home/leonard/venv-apicula/bin/python` via `wsl` depuis PowerShell.

### A. Build / Flash / Test matériel (`oss-flow.py`)
```powershell
# Synthèse + PnR + pack + flash + capture UART (sans recompiler SpinalHDL ni Yosys)
python oss-flow.py --skip-compile --skip-synth --seeds 1,2,3 --flash --timeout 8 --pass-target 5 --no-fail-fast
```

### B. Inspecter `GW2A-18C.msgpack.xz` (PIPs, nœuds, segments)
```powershell
wsl /home/leonard/venv-apicula/bin/python -c "
import sys; sys.path.insert(0, '/mnt/e/apicula')
from apycula import chipdb
db = chipdb.load_chipdb('/mnt/e/apicula/apycula/GW2A-18C.msgpack.xz')
print('segments:', len(db.segments))
print('nodes LW/UNK:', [k for k in db.nodes if 'LW' in k or 'UNK' in k])
print('(54,27) clkpips:', list(db[54,27].clock_pips.keys()))
"
```
*(Astuce PowerShell : pour les snippets multi-lignes ou avec `[...]`, préférer un fichier `.py` lancé via `wsl /home/leonard/venv-apicula/bin/python /mnt/.../script.py` afin d’éviter l’expansion PowerShell.)*

### C. Décompiler et comparer les PIPs/BELs de `build_eda` vs `build_oss`
Patron Python minimal réutilisable (à placer dans un `.py`) :
```python
import sys
sys.path.insert(0, "/mnt/e/apicula")
from apycula import chipdb, bslib, gowin_unpack

db = chipdb.load_chipdb("/mnt/e/apicula/apycula/GW2A-18C.msgpack.xz")
gowin_unpack._device = "GW2A-18C"
bm_gw = chipdb.tile_bitmap(db, bslib.read_bitstream("/mnt/e/tang-primer-20k-ddr3-axi4/build_eda/impl/pnr/Ddr3TesterTop.fs")[0])
bm_oss = chipdb.tile_bitmap(db, bslib.read_bitstream("/mnt/e/tang-primer-20k-ddr3-axi4/build_oss/Ddr3TesterTop.fs")[0])

for rc in [(0, 27), (17, 27), (27, 26), (27, 27), (27, 28), (54, 26), (54, 27)]:
    bg, pg, cg = gowin_unpack.parse_tile_(db, *rc, bm_gw[rc], default=False) if rc in bm_gw else ({}, {}, {})
    bo, po, co = gowin_unpack.parse_tile_(db, *rc, bm_oss[rc], default=False) if rc in bm_oss else ({}, {}, {})
    print(rc, "clk_diff:", {k: (cg.get(k), co.get(k)) for k in set(cg) | set(co) if cg.get(k) != co.get(k)})
```

### D. Vérifier le routage exact d’un net dans `build_oss/Ddr3TesterTop_pnr.json` et le log `nextpnr`
```powershell
Select-String -Path 'E:\tang-primer-20k-ddr3-axi4\build_oss\Ddr3TesterTop_nextpnr.log' -Pattern 'Max frequency|Max delay|fclkRstArea'
```
Et côté JSON (`python` natif Windows) pour compter sauts / `LSR` / usage `LB` sur un net :
```python
import json
pnr = json.load(open(r"E:\tang-primer-20k-ddr3-axi4\build_oss\Ddr3TesterTop_pnr.json"))
routing = pnr["modules"]["top"]["netnames"]["ddr3.ddr3.area_ctrl.phy.fclkRstArea_rst_cmd_a"]["attributes"]["ROUTING"]
triples = routing.split(";")
print("triples:", len(triples) // 3, "LB used:", any("LB" in t for t in triples))
```

### E. Extraire les délais réels de l’oracle (`Ddr3TesterTop_tr_content.html`)
```python
import re
html = open(r"E:\tang-primer-20k-ddr3-axi4\build_eda\impl\pnr\Ddr3TesterTop_tr_content.html", encoding="utf-8", errors="replace").read()
for r in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
    cols = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
    if len(cols) >= 7 and "fclkRstArea_rst_" in cols[2]:
        print(" | ".join(cols[:9]))
```

---

## 5. Suite logique à la reprise

1. **Modéliser l’arbre `LW` global dans `E:\apicula`** (`UNK154..169 -> LWT/LWB -> LWSPINE* -> UNK1049..1120 -> LT01/LT04 -> LBO0/1 -> LB*1`) via `gw_sh` si nécessaire pour confirmer le mapping complet sur les 4 côtés/colonnes (notamment `P36A`/`TRMDCLK`/connexions exactes `LWB/LWT -> LT01/LT04` sur chaque colonne).
2. **Router les `LW` globaux dans `~/nextpnr`** (extension de `route_segmented` ou nouveau passage dédié aux nets `LSR`/`IOLOGIC` à fort fanout).
3. *(Validation finale du `gowin_arch_gen.py` déjà en attente dans `~/nextpnr`)* : dès que `LW` + `IOLOGIC` timing fonctionnent ensemble, revalider `[DDR3-OK]` et le memtest UART, puis nettoyer/committer côté `E:\apicula` et `~/nextpnr`.
