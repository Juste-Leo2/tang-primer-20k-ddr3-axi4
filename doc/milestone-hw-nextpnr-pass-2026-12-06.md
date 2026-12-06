# Rapport : Passage 100 % Open-Source (`Yosys + nextpnr + Apicula`) du contrôleur DDR3 sur Tang Primer 20K

> **Résultat matériel (`COM8`) : `PASS 5/5` obtenu en chaîne 100 % open-source** (`W=24 P=0 S=0 R=4 C=8`, `io_fclk = 561.17 MHz`, `clkoutd = 76.88 MHz`), au même niveau fonctionnel que Gowin IDE (`PASS 5/5`).

---

## 1. Tableau comparatif final (Gowin IDE vs `nextpnr`)

| Critère | Gowin IDE (`build_eda`, run `task-13199`) | Open-Source (`nextpnr` `seed 2`, run `task-13269`) |
| :--- | :--- | :--- |
| **Statut Memtest (`COM8`)** | **`[PASS]` 5/5** (`0000`..`0004`) | **`[PASS]` 5/5** (`0000`..`0004`) |
| **Fmax `io_fclk` (cible `303.77 MHz`)** | OK (flow Gowin, `ERRORs=0`) | **`561.17 MHz`** (`PASS`) |
| **Fmax `clkoutd` (cible `75.94 MHz`)** | OK (flow Gowin, `ERRORs=0`) | **`76.88 MHz`** (`PASS`) |
| **Ressources** | `LUT=6034`, `REG=2601`, `BSRAM=1` | `LUT=8993`, `DFF=2684` |
| **Ligne `[DDR3-OK]`** | `W=1A P=0 S=0 R=4 C=8 D=14055800` | `W=24 P=0 S=0 R=4 C=8 D=08866600` |
| **WRLVL / W final** | `WRLVL=20` (`0x14`) → **`W=26`** (`0x1A`) | `WRLVL=8` (`0x08`) → **`W=36`** (`0x24`) |
| **Fenêtre `[W00-39]` (`8/8`)** | `W=22..39` | `W=35..39` |
| **Courbe `[W00-39]`** | `4444555555566566665555888888888888888888` | `7666666455466666666666666666666666688888` |

---

## 2. Diagnostic et chaîne des causes résolues

### Étape 1 — Trouver pourquoi `nextpnr` bloquait à `C=7` (`7e86516`)
- La télémétrie passive `dbg_cal` (`D=08857620`) et le tableau de balayage `[W00-39]` ont montré que **`nextpnr` atteignait bien `8/8`**, mais seulement tout en haut de la plage (`W=36..39`, vs `W=20..39` sous Gowin IDE).
- Comme le write-leveling `nextpnr` s'arrêtait à `W=8` (`0x08`) et que `READ_CALIB` ne sondait que `wBase ± 6` (`W=8, 2, 14`), la calibration s'arrêtait à `W=2` (`C=7`) sans jamais explorer au-dessus de `14`.
- Le sweep initial `[W00-39]` faisait aussi échouer le memtest juste après (même sur Gowin IDE) parce qu'il restaurait `wstep` sans recharger ni ré-exécuter la calibration avant de libérer `rcalib_done`.

### Étape 2 — Élargir la recherche `W` et stabiliser le sweep (`02e63ef`)
- **Correctif du sweep** dans [Ddr3ControllerCore.scala](../ddr3/src/ddr3/core/Ddr3ControllerCore.scala) : le balayage `[W00-39]` s'exécute d'abord, puis restaure `wlSavedWstep` via `bistRewrite()` pour laisser la DLL et `wser_rst` se stabiliser avant la vraie passe de calibration.
- **Élargissement générique de `W`** : au lieu de 3 essais (`0, -6, +6`), la calibration élargit par pas de `2` jusqu'à `±56` dès que `bestCnt < 8`, avec arrêt immédiat au premier `8/8`.
  - Un premier essai par table `Vec` de 57 entrées avait fait planter `nextpnr` (`Assertion failure: w2n_entry == nullptr` pendant le routage dédié). Le remplacement par un simple compteur arithmétique `wOffMag`/`wOffNeg` a réduit la taille de ~710 LUTs côté Gowin IDE (`LUT=6034`) et débloqué `nextpnr`.
- **Gain mesuré** : `nextpnr` accroche enfin **`C=8`** (`W=38` / `56`, `P=2`, `S=4`), passe pour la première fois Single-Block (`0x00000000`), Patch (`DM`), et les **18 premiers blocs Bulk** (`0x000..0x110`), mais bloque de manière déterministe à `A=00000120` (`G=00A5018512005721` au lieu de `5AA55B8500000121`) : `DQ[7:0]` est exact et `DQ[15:8]` (`dQS_2`) glisse de `+2 beats` (`1 tCK`) à la reprise du 2e flux de lecture.

### Étape 3 — Correction de l'asymétrie `dQS_1` vs `dQS_2` et du bug `keep` dans Yosys (`8b1803b`)
- L'inspection de `build_oss/Ddr3TesterTop_pnr.json` a révélé deux problèmes combinés :
  1. **Partage asymétrique** : `dQS_1` (`X10Y54`, octet bas `DQ[7:0]`) et `dQS_2` (`X45Y54`, octet haut `DQ[15:8]`) partageaient un unique registre `dQS_2_READ` (`X9Y25`) et un unique registre `dQS_2_HOLD` (`X15Y25`), placés sous `dQS_1` mais à ~30–40 colonnes de `dQS_2` (presque le double de sauts sur `HOLD`/`READ`), sans arc temporel côté `nextpnr`.
  2. **Bug `keep` dans [oss-flow.py](../oss-flow.py#L285-L286)** : `setattr -set keep 1 w:* a:keep=1 %i %ci` ne ciblait que le module top après `hierarchy`, donc Yosys fusionnait les copies `(* syn_keep = 1, keep = 1 *)` dans `Ddr3ControllerCore`. Le passage à `*/w:* */a:keep=1 %i %ci` préserve bien les 4 registres distincts :
     - `dqs_hold_DFFC_Q` (`X13Y24/DFF4`) et `dqs_read_lo_DFFC_Q` (`X28Y20/DFF3`) pour `dQS_1`
     - `dqs_hold_hi_DFFC_Q` (`X24Y22/DFF1`) et `dqs_read_hi_DFFC_Q` (`X20Y21/DFF5`) pour `dQS_2`
- **Résultat final** : sans même avoir besoin de contraindre les registres par `INS_LOC`, la simple séparation des bascules `HOLD`/`READ` par octet ramène `nextpnr` à `P=0 S=0 R=4 C=8` (`W=24` / `36`) et donne **`[PASS]` 5/5** sur toute la batterie mémoire (`Single`, `Patch DM` et `Bulk`).

---

## 3. Historique des commits locaux (branche `apicula`, non poussés)

1. `7e86516` — `feat(diag,oss): add passive dbg_cal telemetry and nextpnr LW/timing defaults`
2. `02e63ef` — `feat(calib,diag): widen W calibration search and add W00-39 sweep`
3. `8b1803b` — `fix(phy,oss): replicate DQS HOLD/READ per byte lane and preserve keep in Yosys`

### Fichiers du dernier commit (`8b1803b`)
- [Ddr3Types.scala](../ddr3/src/ddr3/config/Ddr3Types.scala) : ajout de `dqs_hold_hi` et `dqs_read_hi` (hors simulation) dans `Ddr3CorePhyIo`.
- [Ddr3ControllerCore.scala](../ddr3/src/ddr3/core/Ddr3ControllerCore.scala) : réplication `keep=1` de `dqs_hold` / `dqs_hold_hi` et `dqs_read_lo` / `dqs_read_hi`.
- [GowinDdr3Phy.scala](../ddr3/src/ddr3/phy/GowinDdr3Phy.scala) et [Ddr3Controller.scala](../ddr3/src/ddr3/core/Ddr3Controller.scala) : câblage dédié vers `dQS_1` (octet bas) et `dQS_2` (octet haut).
- [oss-flow.py](../oss-flow.py#L285-L286) : `setattr -set keep 1 */w:* */a:keep=1 %i %ci` pour préserver `keep=1` dans les sous-modules.
- `hw/gen/*.v` : Verilog régénéré par `Ddr3Gen`.

---

## 4. Commandes utiles (`nextpnr` et flash)

Depuis la racine du dépôt (PowerShell Windows) :

- **Compiler Scala + Yosys + `nextpnr` + `gowin_pack` (sans flash)** :
  ```powershell
  python oss-flow.py --seeds 2
  ```
- **Tout construire + flasher en SRAM (`-m`) + vérifier `5/5 [PASS]` sur `COM8`** :
  ```powershell
  python oss-flow.py --seeds 2 --flash --timeout 20 --pass-target 5
  ```
  *(Ajouter `--skip-compile` si le code Scala n'a pas changé et que `hw/gen/` est déjà à jour.)*
- **Uniquement flasher le bitstream `nextpnr` déjà généré (`build_oss\Ddr3TesterTop.fs`)** :
  ```powershell
  # En SRAM (volatil, rapide) + écoute UART COM8 :
  python fpga_run.py --fs build_oss\Ddr3TesterTop.fs --port COM8 --timeout 20 --pass-target 5

  # En SPI Flash (persistant au reboot) + écoute UART COM8 :
  python fpga_run.py --fs build_oss\Ddr3TesterTop.fs --spi-flash --port COM8 --timeout 20 --pass-target 5
  ```

---

## 5. Prochaines pistes optionnelles

- **Nettoyage du diagnostic temporaire** : retirer le sweep `[W00-39]` (`dbg_wsweep`, `diagScores`, `sPrintSweep`) une fois les mesures archivées si tu veux revenir à un boot encore plus compact/rapide (sans oublier de vérifier que Gowin IDE + `nextpnr` repassent après retrait).
- **Robustesse multi-seeds (`nextpnr`)** : tester plusieurs seeds (`--seeds 1,2,3,4,5`) pour vérifier la reproductibilité du `PASS 5/5` d'un seed à l'autre.
- **Anti-régression Scala/simu** : quand tu voudras verrouiller sur disque, lancer `.\mill.bat -i ddr3.test` et la simu (`sim_ddr.py`).
