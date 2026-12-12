# Statistiques matérielles DDR3 — Démo `Ddr3UartDemoTop` (100 % Open-Source `Yosys + nextpnr + Apicula`)

Mesures relevées le **06/12/2026** sur **Tang Primer 20K** (`COM8 @ 115200 baud`, bitstream `build_oss/Ddr3UartDemoTop.fs` chargé en **SRAM `-m` uniquement**).

---

## 1. Synthèse & Placement/Routage (`nextpnr-himbaechel`, `seed 2`)

| Paramètre | Valeur mesurée |
| :--- | :--- |
| **Top-level** | `Ddr3UartDemoTop` (AXI4 64-bit @ `75.94 MHz`, DDR3 @ `303.75 MHz`) |
| **Chaîne** | `Yosys` (`14198 KiB` synth JSON) → `nextpnr-himbaechel` (`seed 2`) → `Apicula gowin_pack` |
| **Bitstream** | `build_oss/Ddr3UartDemoTop.fs` (`4 620 184` octets / `4511 KiB`) |
| **Ressources** | `LUT=7749`, `DFF=2423`, `PLL=X0Y9/PLL`, `fclk_rst_ffs=52` |
| **Fmax `io_fclk`** | **`610.50 MHz`** (cible `303.77 MHz` — `PASS`) |
| **Fmax `clkoutd`** | **`79.25 MHz`** (cible `75.94 MHz` — `PASS`) |

---

## 2. Tests fonctionnels & Débit live (`demo/demo_ddr3.py`)

- **Ping bridge (`P` → `!`)** : `OK`
- **Image RGB `32×16` (`1536 B` @ `0x00100000`)** : `OK` (`0` erreur sur les `1536` octets)
- **Persistance texte (`0x00001000`)** : `Hello Tang Primer 20K DDR3! AXI4 64-bit round-trip OK.` (`OK`)
- **Débit live (`16 KiB` bursts, `30` échantillons)** :
  - **WR** : `579.5 MB/s` (peak **`584.9 MB/s`**)
  - **RD** : `546.9 MB/s` (peak **`558.7 MB/s`**)
- **Débit live (`16 KiB` bursts, `5` échantillons — vérification post-workload)** :
  - **WR** : `574.9 MB/s` (peak **`582.2 MB/s`**)
  - **RD** : `553.7 MB/s` (peak **`553.7 MB/s`**)

---

## 3. Matrice Séquentielle (1 transaction en vol, moyenne sur 100 runs/ligne, données vérifiées)

Plafond théorique du bus AXI4 64-bit à `75.94 MHz` : **`607.5 MB/s`**.

| Workload | WR avg (peak) [MB/s] | RD avg (peak) [MB/s] | Comb avg [MB/s] |
| :--- | :---: | :---: | :---: |
| `Sequential 2 KiB bursts (same-row hits)` | `579.3` (`585.8`) | `549.3` (`558.7`) | `563.9` |
| `Sequential 256 B bursts (same-row hits)` | `430.3` (`435.8`) | `391.2` (`395.2`) | `409.8` |
| `Short 256 B bursts (100% row-miss)` | `415.4` (`419.5`) | `381.9` (`385.5`) | `398.0` |
| `Short 64 B bursts (same-row hits)` | `295.6` (`296.9`) | `195.2` (`196.7`) | `235.1` |
| `Short 64 B bursts (100% row-miss)` | `263.6` (`264.6`) | `183.5` (`183.9`) | `216.4` |
| `Mixed R/W 256 B alternating (same-row)` | `434.2` (`438.1`) | `376.1` (`379.7`) | `403.1` |
| `Mixed R/W 256 B alternating (100% row-miss)` | `419.9` (`422.8`) | `374.6` (`379.2`) | `395.9` |
| `Mixed R/W 64 B alternating (same-row)` | `291.9` (`297.0`) | `181.2` (`182.1`) | `223.6` |
| `Mixed R/W 64 B alternating (100% row-miss)` | `268.6` (`269.6`) | `183.3` (`183.8`) | `217.9` |

---

## 4. Matrice Pipelinée Multi-Outstanding (file saturée, moyenne sur 100 runs/ligne, données vérifiées)

| Workload | WR avg (peak) [MB/s] | RD avg (peak) [MB/s] | Comb avg [MB/s] |
| :--- | :---: | :---: | :---: |
| **`Pipelined 256 B bursts (same-row hits)`** | **`600.1` (`603.1`)** | **`582.0` (`588.3`)** | **`590.9`** |
| `Pipelined 256 B bursts (100% row-miss)` | `596.3` (`600.8`) | `577.5` (`584.9`) | `586.7` |
| `Pipelined 64 B bursts (same-row hits)` | `466.7` (`468.8`) | `568.3` (`574.1`) | `512.5` |
| `Pipelined 64 B bursts (100% row-miss)` | `390.9` (`391.6`) | `259.4` (`261.9`) | `311.9` |
| `Pipelined 16 B cache-line (same-row hits)` | `388.2` (`392.2`) | `438.0` (`443.7`) | `411.6` |
| `Pipelined 16 B cache-line (100% row-miss)` | `132.5` (`133.2`) | `78.2` (`78.4`) | `98.4` |
| **`Pipelined Mixed R/W 256 B (same-row, RAW)`** | `--` | `--` | **`731.9`** |
| `Pipelined Mixed R/W 64 B (same-row, RAW)` | `--` | `--` | `359.5` |
| `Pipelined Mixed R/W 16 B (same-row, RAW)` | `--` | `--` | `117.5` |
| `Pipelined Mixed R/W 64 B (row-miss, RAW)` | `--` | `--` | `334.4` |

*(En écriture pipelinée `256 B`, le contrôleur atteint **`603.1 MB/s`** soit **99,3 %** du débit théorique maximal `607.5 MB/s` du bus AXI4 64-bit @ `75.94 MHz`.)*

---

## 5. Latence scalaire / ligne de cache (moyenne sur `6400` transactions @ `75.94 MHz`)

| Transaction (`AW->B` / `AR->RLAST`) | WR avg (`ns`, `min`) | RD avg (`ns`, `min`) |
| :--- | :---: | :---: |
| `8 B scalar (same-row hit)` | **`6.1` cyc (`80 ns`, min `6.0`)** | **`17.5` cyc (`231 ns`, min `17.3`)** |
| `8 B scalar (100% row-miss)` | `8.9` cyc (`117 ns`, min `8.7`) | `19.7` cyc (`260 ns`, min `19.7`) |
| `16 B cache-line (same-row hit)` | `7.1` cyc (`93 ns`, min `7.0`) | `18.5` cyc (`243 ns`, min `18.2`) |
| `16 B cache-line (100% row-miss)` | `8.9` cyc (`118 ns`, min `8.7`) | `20.7` cyc (`273 ns`, min `20.7`) |

---

## 6. Commande PowerShell (flash SRAM `-m` + démo + matrice `--workload`)

```powershell
.venv\Scripts\python.exe demo\demo_ddr3.py --flash --fs build_oss\Ddr3UartDemoTop.fs --port COM8; if ($LASTEXITCODE -eq 0) { .venv\Scripts\python.exe demo\demo_ddr3.py --workload --port COM8 }
```

*(Si le bitstream `build_oss\Ddr3UartDemoTop.fs` est déjà en SRAM, ou pour relancer sans reflasher :)*

```powershell
.venv\Scripts\python.exe demo\demo_ddr3.py --port COM8; if ($LASTEXITCODE -eq 0) { .venv\Scripts\python.exe demo\demo_ddr3.py --workload --port COM8 }
```
