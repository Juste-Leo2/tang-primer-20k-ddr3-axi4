# Outils de diagnostic et rétro-ingénierie OSS (`GW2A-18C`)

Ces scripts accompagnent [oss-flow.py](../oss-flow.py) et [eda-flow.py](../eda-flow.py) pour analyser les builds open-source (`Yosys` -> `nextpnr-himbaechel` -> `Apicula`) sans passer par des scripts jetables.

## Outils disponibles

- **`inspect_pnr.py`** : inspecte un JSON placé/routé par `nextpnr` (`build_oss/Ddr3TesterTop_pnr.json` par défaut) et son log.
  - Placement du `rPLL`, `DLL`, `DQS`.
  - Comptage des bascules `fclkRstArea_rst_*` (détecte si Yosys a fusionné les 6 resets `303.75 MHz`).
  - Trajet réel du net `io_fclk` (`BBDHCLK*` vs `HCLK_IN*`/`HCLK_BANK_OUT*` et split `(54,27)`/`(54,28)`).
  ```powershell
  python tests/inspect_pnr.py
  ```

- **`diff_fs.py`** : compare deux bitstreams `.fs` (`build_oss/Ddr3TesterTop.fs` vs `build_eda/impl/pnr/Ddr3TesterTop.fs` par défaut) via `Apicula`.
  - Bilan rangée `54` (hors PIPs / PIPs), tuiles `HCLK` `(27,0)`, `(54,27)`, `(54,28)` et `PLL`.
  - Détail d'une tuile précise avec décodage des PIPs / tables `chipdb` : `--tile 54,27` ou `--tile 27,0`.
  ```powershell
  python tests/diff_fs.py --tile 54,27 --tile 27,0
  ```

- **`gw_probe.py`** : compile un mini Verilog + `.cst` sous Gowin `gw_sh.exe` et affiche les fusibles d'une tuile (ou le diff entre deux variantes).
  ```powershell
  python tests/gw_probe.py --preset dll --tile 54,55
  python tests/gw_probe.py --v a.v --cst a.cst --v2 b.v --cst2 b.cst --tile 54,27
  ```
