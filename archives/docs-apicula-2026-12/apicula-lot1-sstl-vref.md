# Lot 1 — Déblocage `VREF=INTERNAL`, `IO_BANK=I50` et cohabitation `SSTL15` / `SSTL15D` dans Apicula (`GW2A-18C`)

Compte rendu méthodologique du **Lot 1**, réalisé sur la branche `ddr3-gw2a` de `E:\apicula` sans modifier `nextpnr` et sans commit pour le moment.

---

## 1. Problèmes initiaux constatés

En passant de simples broches DDR3 `GW2A-18C` (`GW2A-LV18PG256C8/I7`) dans `gowin_pack.py`, quatre blocages apparaissaient :
1. **Avertissement `VREF`** sur toute entrée `SSTL15` (`DDR3_DQ`) : `VREF is not supported: the input has no reference voltage`.
2. **Crash `IO_TYPE conflict`** dès qu'une banque 1.5 V combinait du `SSTL15` (`DQ`/`A`/`BA`) et du `SSTL15D` (`CK`/`DQS`).
3. **Crash `BANK_VCCIO conflict` (`1.5` vs `2.5`)** quand une banque combinait un `IOBUF` `SSTL15` et un `ELVDS_OBUF` `SSTL15D`.
4. **Écart de fusibles** par rapport à Gowin IDE (`gw_sh.exe`) dans la tuile de banque (`Bank 5` = `R55C1`).

---

## 2. Méthode d'investigation (fuzzing différentiel ciblé)

Au lieu d'analyser le contrôleur DDR3 complet (trop bruyant), on a utilisé de **minuscules circuits Verilog de 2 à 5 lignes** compilés en headless avec `gw_sh.exe` (Gowin `1.9.11.03`), en ne changeant **qu'un seul paramètre à la fois** :

1. **Isolation de `VREF=INTERNAL` et `SSTL15`** (broche `G5`, Bank 5) :
   - `p1e_lvcmos15` (`IBUF` `LVCMOS15`, `BANK_VCCIO=1.5`)
   - `p1a_novref` (`IBUF` `SSTL15`, sans attribut `VREF`)
   - `p1b_vref` (`IBUF` `SSTL15`, avec `VREF=INTERNAL`)
   - `p1f_sstl15_out` (`OBUF` `SSTL15`)
   - Contrôle croisé sur d'autres banques (`M2` = Bank 6) et d'autres standards (`SSTL18_I`, `HSTL15_I`).
2. **Isolation de `SSTL15D` et du mélange `SSTL15` + `SSTL15D`** (`G5` + `J1,J3` + `G2,G3`) :
   - `p2c_only_sstl15d` (`OBUF` `SSTL15D` seul sur `J1,J3`)
   - `p2d_mix_obuf_only` (`OBUF` `SSTL15` + `OBUF` `SSTL15D`)
   - `p2_mix_sstl` (`IOBUF` `SSTL15` + `IOBUF`/`OBUF` `SSTL15D`)
   - `p3_elvds_mix` (`IOBUF` `SSTL15` + `ELVDS_OBUF` `SSTL15D` sur `J1,J3`)

Pour chaque paire de bitstreams `.fs`, un script Python dans `E:\apicula\env` (`apycula.bslib.read_bitstream` + `chipdb.tile_bitmap`) a extrait le diff bit-à-bit, puis a fait correspondre chaque coordonnée modifiée aux tables `db.longval[48]['BANK']`, `db.longval[52]['IOBA'/'IOBB']` et `db.logicinfo['IOB']` de `GW2A-18C.msgpack.xz`.

---

## 3. Ce que les bitstreams `gw_sh.exe` ont démontré

### Dans la tuile de banque (`Bank 5`, tuile `R55C1` = `y=54, x=0`, `ttyp=48`)
- `LVCMOS15` (`p1e_lvcmos15`, `p3_lvcmos15_out`) :
  - `{(0,5), (2,5)}` = `PULL_STRENGTH = MEDIUM`
  - `{(14,5), (16,5)}` = `BANK_VCCIO = 1.5`
- `SSTL15D` seul (`p2c_only_sstl15d`) ajoute :
  - `(18,5)` = `IO_TYPE = SSTL_D`
  - **`(20,5)` = `IO_BANK = I50`**
- `SSTL15` (entrée ou sortie, **avec ou sans `VREF=INTERNAL`** : `p1a_novref` et `p1b_vref` sont **identiques octet pour octet**), `SSTL18_I`, `HSTL15_I`, ainsi que le mix `SSTL15` + `SSTL15D` (`p2_mix_sstl`, `p3_elvds_mix`) donnent tous exactement :
  - `{(0,5), (2,5), (14,5), (16,5), (18,5), (20,5), (26,5)}`
  - où `IO_TYPE = SSTL` dans `GW2A-18C.msgpack.xz` active déjà `(18,5)` **et `(26,5)`** (le générateur `VREF=INTERNAL` de la banque), tandis que **`(20,5)`** vient de `IO_BANK = I50`.

*(Vérification croisée sur `GW1N-9C`, `GW2A-18`, `GW2A-18C` vs `GW5A-25A` : `GW1N` et `GW2A` encodent le VREF interne directement dans `IO_TYPE = SSTL` + `IO_BANK = I50` sans attribut `VREF` séparé dans `logicinfo`, contrairement à `GW5A` qui a des entrées `VREF` dédiées.)*

### Bugs identifiés dans `E:\apicula\apycula\gowin_pack.py`
1. **Conflit artificiel `SSTL` / `SSTL_D` dans `BankDesc`** :
   `check_or_set_attr` exigeait une égalité stricte des `IO_TYPE` dans une banque, et `process_OBUF`/`IBUF`/`TBUF`/`IOBUF` utilisaient ensuite `bank_desc.io_type` au lieu de l'`IO_TYPE` propre à l'IOB.
2. **`IO_BANK = I50` absent** : non émis sur les banques `SSTL` / `SSTL_D` / `HSTL` / `HSTL_D` pour GW1N/GW2A.
3. **Banques `IBUF`-only à `1.2 V`** : `add_io_bel` ignorait `BANK_VCCIO` si `'IS_OUTPUT'` était absent, et `check_io_banks` retombait alors sur `LVCMOS12` (`1.2 V`), cassant la tension des entrées `SSTL15` / `LVCMOS15`.
4. **Bug `if bel.is_mipi:` sans parenthèses** dans `BankDesc.add_io_bel` :
   Une méthode Python liée étant toujours *truthy*, toute broche `DIFF="N"` sans attribut `IO_TYPE` (comme `ck_n` d'un `ELVDS_OBUF`) prenait `LVDS25` (`2.5 V`), déclenchant `BANK_VCCIO conflict: ... set 1.5 but LVDS set 2.5`. De plus, `process_ELVDS_OBUF` forçait `BANK_VCCIO` à `"1.2"` via `get_lvds_bank_vccio()` même pour `SSTL_D`/`HSTL_D`/`LVCMOS_D`.
5. **Faux warning `VREF is not supported`** sur `GW1N`/`GW2A` quand `VREF` vaut `INTERNAL` ou est omis.

---

## 4. Corrections et validation dans `E:\apicula`

- **`apycula/gowin_pack.py`** (branche `ddr3-gw2a`) :
  - Promotion compatible `SSTL` + `SSTL_D` → `SSTL` (et `HSTL` + `HSTL_D` → `HSTL`) dans `BankDesc.check_or_set_attr` uniquement si les tensions requises coïncident, tout en conservant `SSTL` vs `SSTL_D` sur chaque IOB dans `process_OBUF`/`IBUF`/`TBUF`/`IOBUF`.
  - Respect de `BANK_VCCIO` sur les entrées et des banques `IBUF`-only en `SSTL`/`HSTL`.
  - Émission de `IO_BANK = I50` sur les banques `SSTL`/`HSTL` hors `GW5A`.
  - Correction de `bel.is_mipi()`, héritage de `IO_TYPE` depuis la broche `A` pour `DIFF="N"`, et utilisation de `bank_desc.bank_vccio` dans `process_ELVDS_OBUF` pour `SSTL_D`/`HSTL_D`/`LVCMOS_D`.
  - Suppression du warning `VREF` sur `GW1N`/`GW2A` lorsque `VREF` est `INTERNAL` ou non spécifié.
- **`tests/test_sstl_bank.py`** : 4 tests unitaires basés sur les fusibles réels observés de `gw_sh.exe` (`GW2A-18C`).

### Résultats vérifiés après la dernière édition
- `pytest E:\apicula\tests\test_sstl_bank.py -v` : **4 passed**.
- `pytest E:\apicula\tests -k "not fuzz"` : **8 passed, 7 skipped** (tests GW5A/GW1N sans `.msgpack.xz` locaux), **3 deselected** (`fuzz`).
- `git -C E:\apicula diff --check` : **OK** (`M apycula/gowin_pack.py`, `?? tests/test_sstl_bank.py`).
- Comparaison complète `yosys` → `nextpnr-himbaechel` (WSL2) → `gowin_pack` vs `gw_sh.exe` : correspondance bit-à-bit de `BANK R55C1` sur les 7 cas de test, et correspondance des fusibles IOB pour `ELVDS_OBUF SSTL15D` (`p3_elvds_mix`).

---

## 5. Point noté pour la suite (`nextpnr`)

Dans `Ddr3TesterTop.v` + [src/tang20k.cst](file:///e:/tang-primer-20k-ddr3-axi4/src/tang20k.cst), `DDR3_CK` et `DDR3_DQS` sont instanciés en `OBUF`/`IOBUF` simples avec une contrainte `IO_LOC "..." J1,J3;` / `G2,G3;` en `SSTL15D`. Alors que `gw_sh.exe` infère automatiquement la paire différentielle `IOBA`+`IOBB`, `nextpnr-himbaechel` (`cst.cc` + `pack_io.cc`) ne le fait aujourd'hui que pour des primitives `ELVDS_*`/`TLVDS_*` ou des paires nommées `*_p`/`*_n`. Ce point sera traité côté `nextpnr` lors des lots suivants.
