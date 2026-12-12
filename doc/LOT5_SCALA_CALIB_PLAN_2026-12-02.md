# Lot 5 : Plan d'alignement et mini-calibration DDR3 en Scala (2026-12-02)

Suite de [LOT5_HCLK_WL_FINDINGS_2026-12-02.md](file:///e:/tang-primer-20k-ddr3-axi4/doc/LOT5_HCLK_WL_FINDINGS_2026-12-02.md). Objectif : obtenir un `[PASS]` complet et déterministe sur `COM8` avec la chaîne open-source (`Yosys -> nextpnr-himbaechel -> Apicula`) sans dépendre du routage `HCLK` propriétaire de Gowin, tout en conservant **zéro régression** sur le flot propriétaire (`eda-flow.py --preset ddr3`).

---

## Diagnostic d'entrée

- Sur la route `BBDHCLK0` standard de `nextpnr`, `READ_CALIB` obtient déjà `C=8` (car `FCLK ≈ 1.5 ns` et `PCLK ≈ 1.5 ns` restent alignés), et retarder `DDR3_CK` débloque le Write-Leveling jusqu'à `15/16` bits OK (`wl_dlyck3` : `W=20`, `DQ[7:0]` 100% PASS ; `wl_dlyck4` : `W=38`, seul `DQ[5]` échoue sur 2 beats).
- Trois points expliquent l'échec du dernier bit sans hack `LUT1` :
  1. **Bug RTL `wstep < 8`** dans [Ddr3ControllerCore.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3ControllerCore.scala#L554-L573) : si le front `0->1` arrive sous `wstep < 8`, la FSM n'incrémente plus `wstep` et boucle jusqu'au watchdog `511`.
  2. **Phase non maîtrisée de `DDR3_CK`** dans [GowinDdr3Phy.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/phy/GowinDdr3Phy.scala#L141) (`io.pad.DDR3_CK := io.ck`) : `io_ck` traverse le spine/routage fabric (~1.1 ns) indépendamment de `io_fclk` (`BBDHCLK0` ~1.5 ns), ce qui laisse `CK` trop en avance sur `FCLK` en OSS.
  3. **Couverture incomplète de `trainPat` et fenêtre `wstep` non centrée sur les 16 bits** : `trainPat = 128'hA707A606A505A404A303A202A101A000` ne fait pas basculer `DQ[5]` ni `DQ[15:11]` / `DQ[7:3]`, et `wTry` ne s'active que si `bestCnt < 8`, laissant `W=20` ou `W=38` verrouiller au bord pour certains bits.

---

## Plan d'action

### Étape 1 : Corriger le bug RTL `wstep < 8`
- **Fichier** : [Ddr3ControllerCore.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3ControllerCore.scala#L554-L573).
- **Changement** : traiter `wstep < 8` comme une zone de balayage où `wstep` continue d'avancer (`wlevel_cnt := 0`, `wstep := wstep + 1`) même si `wlVerdict` vaut 1, au lieu de bloquer sur place jusqu'au timeout.
- **Invariant** : comportement identique partout où `WL` verrouille à `wstep >= 8` (y compris sur le bitstream Gowin à `W=1A`).

### Étape 2 : Générer `DDR3_CK` de façon déterministe en Scala
- **Fichier** : [GowinDdr3Phy.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/phy/GowinDdr3Phy.scala#L141) (et vérification `nextpnr`/`Apicula` + `eda-flow.py`).
- **Approche** :
  - Piloter `io.pad.DDR3_CK` via une primitive `OSER8` sur les mêmes horloges `io.fclk` / `io.pclk` et reset `rst_cmd_a` que les lignes CMD/ADDR (`D0..D7 = 0,1,0,1,0,1,0,1`, soit `180°` = `+1.65 ns` après le front `FCLK`).
  - La latence `BBDHCLK0` (ou `HCLK` côté Gowin) s'applique alors de manière identique à `CK`, `CMD/A/BA`, `DQS` et `DQ`, supprimant la dérive relative entre `io_ck` et `io_fclk` sans aucun `LUT1`.
  - Tester immédiatement sur `COM8` en OSS pour mesurer le nouveau `W`, `R`, `C` et l'état de `DQ[15:0]`.

### Étape 3 : Mini-calibration Scala complète (couverture 16 bits + centrage écriture/lecture)
- **Fichiers** : [Ddr3ControllerCore.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/core/Ddr3ControllerCore.scala), [Ddr3Config.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/config/Ddr3Config.scala), et [GowinDdr3Phy.scala](file:///e:/tang-primer-20k-ddr3-axi4/ddr3/src/ddr3/phy/GowinDdr3Phy.scala) si réglage par octet (`wstep0`/`wstep1`) nécessaire.
- **Approche** :
  - Garantir que la vérification pendant la calibration teste tous les bits de `DQ[15:0]` (ex. vérification complémentaire `poisonPat` ou motif couvrant les 16 bits sans régression sur `Ddr3WlNoiseTest`).
  - Ajouter un mini balayage de centrage `wstep` (autour du verrouillage `WL` ou indépendamment par octet `DQS[0]`/`DQS[1]` si les deux octets ont un optimum distinct comme `W=20` vs `W=38`) pour maximiser la marge des 16 bits.

### Étape 4 : Validation complète OSS + non-régression propriétaire + tests
1. `.\mill.bat -i ddr3.runMain ddr3.Ddr3Gen` -> régénération RTL propre.
2. `.\mill.bat -i ddr3.test` -> tous les tests unitaires Scala (`All tests passed`).
3. `.\mill.bat -i ddr3.test.runMain ddr3.Ddr3FormalProof` -> preuve formelle BMC PASS.
4. Chaîne OSS (`yosys` + `nextpnr-himbaechel` sans patch `HCLK` risqué + `gowin_pack`) -> `python fpga_run.py --timeout 20 --pass-target 5` sur `COM8` (`[PASS]` multi-itérations).
5. Chemin propriétaire (`python eda-flow.py --preset ddr3` + `python fpga_run.py --timeout 20 --pass-target 5` sur `COM8`) -> vérification stricte d'absence de régression.
