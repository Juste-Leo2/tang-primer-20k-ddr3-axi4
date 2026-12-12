# Lot 5 : Bring-up matériel DDR3 sur Tang Primer 20K (flux open-source)

Date : 2026-12-01  
Objectif : faire passer le contrôleur DDR3 complet (`Ddr3TesterTop`) compilé via `Yosys` -> `nextpnr-himbaechel` -> `Apicula gowin_pack` sur la vraie carte Tang Primer 20K (`COM8` UART : `[DDR3-OK]` puis `[PASS]`).

---

## 1. Références matérielles validées (`COM8`)

- **Démo UART (`demo/Ddr3UartDemoTop.fs`)** : `PASS` (`demo_ddr3.py`, `580.0 MB/s` WR / `547.1 MB/s` RD).
- **IDE Gowin sur le exact Verilog courant ([Ddr3TesterTop.v](file:///e:/tang-primer-20k-ddr3-axi4/hw/gen/Ddr3TesterTop.v))** via [eda-flow.py](file:///e:/tang-primer-20k-ddr3-axi4/eda-flow.py) :
  - `[BOOT] DDR3 Core`
  - `[DDR3-OK] W=1A P=0 S=0 R=4 C=8`
  - `[PASS] 0000 W=000008E7 R=00000967`
  Cela fournit une référence propriétaire 100 % alignée sur le même top-level et le même `.cst`.

---

## 2. Progression déjà accomplie côté OSS

1. **Déblocage du `DLL` (`(54, 55)`)** : fuse manquant `(12, 67)` = `DLL0.S0_GSR` identifié et validé sur `COM8` (`[DDR3-OK] W=05`, sortie de `s=0` `RST_WAIT`).
2. **Activation de la capture `DQS` (`(54, 10)` et `(54, 45)`)** : fuse manquant `(27, 12)` = `longfuses.DQS.(19,)` identifié et validé (`C=0 -> C=4`).
3. **Complément `IOB` rangée DDR3 (`row 54`, hors col `33` et HCLK `27/28`)** : fuses `IOBA/IOBB.(92,)` sur `DQ`/`DQS` et `IOBUF_STDBY_LVDS_MODE` (`(45,)`) sur `DQS` validés sur `COM8` (`C=4 -> C=8`, lecture mémoire réelle).
4. **Préservation et placement exact des 8 bascules `fclkRstArea_rst_*_s1`** :
   - Cause identifiée dans Yosys (`opt_merge` ne protège pas `(* keep = 1 *)` sur un `reg` Verilog).
   - Validé dans `scratch/lot5_ddr3/` en instanciant 8 cellules `(* keep = 1 *) DFFNP`/`DFFP`.
   - Correctif intégré et commité dans `nextpnr` ([gowin.cc](file:///wsl.localhost/Ubuntu/home/leonard/nextpnr/himbaechel/uarch/gowin/gowin.cc)) : pré-placement `STRENGTH_FIXED` des contraintes `INS_LOC R#C#` mono-tuile dans `GowinImpl::prePlace()` + garde `notifyBelChange()` + priorité région HeAP.
   - Avec les contraintes SDC (`io_fclk: 629.72 MHz` PASS), le test `COM8` de `Ddr3TesterTop_rstfix_no33.fs` atteint de façon 100 % déterministe :
     - `[DDR3-OK] W=05 P=0 S=0 R=2 C=8`
     - `[FAIL] A=00000000 E=0123456789ABCDEF G=0123456709AB4DEF H=FEDCBA98F654B210` (tous les bits `DQ[0..14]` passent ; seul `DQ[15]` dévie sur la rafale).

---

## 3. Ce qu'il reste à faire

1. **Corriger le dernier bit `DQ[15]` pour obtenir `[PASS]` sur `COM8`** :
   - Comparer `build_eda\impl\pnr\Ddr3TesterTop.fs` (nouvelle référence `PASS`) vs `Ddr3TesterTop_rstfix_no33.fs` (notamment `row 54`, `HCLK` `(54, 27..28)`, `IOLOGIC` / `WADDR`/`RADDR` / `Q2..Q9`, et le chemin critique `ddr3.clkoutd` actuellement à `57.99 MHz` vs `75.94 MHz` requis).
2. **Porter les correctifs propres dans les dépôts** :
   - **Apicula** (`E:\apicula\apycula\gowin_pack.py`, `attrids.py`, tests) : `DLL0.S0_GSR`, `DQS.(19,)`, attributs `IOBUF`/`ELVDS_IOBUF` manquants (+ éventuel fuse trouvé sur `DQ[15]` / `HCLK`).
   - **RTL SpinalHDL** (`e:\tang-primer-20k-ddr3-axi4\ddr3\src\ddr3\phy\GowinDdr3Phy.scala`) : préservation propre des 8 bascules `fclkRstArea_rst_*_s1` sans fusion Yosys + régénération `hw/gen/Ddr3TesterTop.v`.
3. **Validation finale** :
   - Rejouer toute la chaîne propre `Yosys -> nextpnr-himbaechel -> gowin_pack -> fpga_run.py --port COM8` jusqu'au `[PASS]`, plus `pytest` Apicula et tests non-régression `mill.bat`.
