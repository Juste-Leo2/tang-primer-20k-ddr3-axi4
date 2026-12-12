# DDR3 Hardware Benchmarks — 100% Open-Source (`Yosys + nextpnr-himbaechel + Apicula`)

Measured on **2026-12-12** on a physical **Tang Primer 20K** (`GW2A-LV18PG256C8/I7`, `COM8 @ 115200 baud`, SRAM `-m` only) using `oss-cad-suite 2026-12-11` (`Yosys`), `nextpnr-himbaechel` (`ddr3-clean`, seed 1), and `Apicula gowin_pack` (`ddr3-clean`).

---

## 1. `Ddr3TesterTop` Across Bus Widths (32 / 64 / 128-bit, 1000 Passes × 2 Runs)

Each configuration was built from the exact same SpinalHDL RTL as the Gowin IDE benchmark and tested across 2 consecutive SRAM flash + `fpga_run.py --pass-target 1000` runs (clean Run 2 reported below to avoid stale UART buffers from the previous bitstream).

| Mode | LUT | DFF | BSRAM | `clkoutd` Fmax (75.94 MHz) | `io_fclk` Fmax (303.77 MHz) | HW Status (Run 1 & Run 2) | `W_avg` / `R_avg` (cycles) |
|---|---|---|---|---|---|---|---|
| **32-bit** (`--32`) | 8877 | 2588 | 0 | **81.03 MHz** (PASS) | **623.83 MHz** (PASS) | **1000/1000 PASS, 0 FAIL** | 4208.0 / 4379.0 |
| **64-bit** *(default)* | 8605 | 2684 | 0 | **87.70 MHz** (PASS) | **623.83 MHz** (PASS) | **1000/1000 PASS, 0 FAIL** | 2274.8 / 2397.1 |
| **128-bit** (`--128`) | 8700 | 2574 | 0 | **83.38 MHz** (PASS) | **621.89 MHz** (PASS) | **1000/1000 PASS, 0 FAIL** | 1295.9 / 1557.8 |

---

## 2. `Ddr3UartDemoTop` (64-bit AXI4) — Synthesis & Place/Route (`nextpnr-himbaechel`, seed 1)

| Metric | Measured value |
| :--- | :--- |
| **Top-level** | `Ddr3UartDemoTop` (64-bit AXI4 @ `75.94 MHz`, DDR3 @ `303.75 MHz`) |
| **Bitstream** | `demo/Ddr3UartDemoTop_oss.fs` (`4511 KiB`) |
| **Resources** | `LUT=7305`, `DFF=2423`, `BSRAM=0`, `PLL=X0Y9/PLL`, `fclk_rst_ffs=49` |
| **Fmax `io_fclk`** | **`623.83 MHz`** (target `303.77 MHz` — `PASS`) |
| **Fmax `clkoutd`** | **`93.40 MHz`** (target `75.94 MHz` — `PASS`) |

---

## 3. Sequential Matrix (1 Transaction In-Flight, 100-Run Avg/Row, 3 Consecutive Runs Verified)

Theoretical single-direction ceiling of the 64-bit AXI4 bus at `75.94 MHz`: **`607.5 MB/s`**.

| Workload | WR avg (peak) [MB/s] | RD avg (peak) [MB/s] | Comb avg [MB/s] |
| :--- | :---: | :---: | :---: |
| `Sequential 2 KiB bursts (same-row hits)` | `579.6` (`586.3`) | `550.1` (`559.2`) | `564.4` |
| `Sequential 256 B bursts (same-row hits)` | `430.2` (`435.8`) | `390.9` (`394.6`) | `409.6` |
| `Short 256 B bursts (100% row-miss)` | `415.7` (`420.0`) | `382.4` (`385.5`) | `398.3` |
| `Short 64 B bursts (same-row hits)` | `295.6` (`296.9`) | `195.1` (`196.7`) | `235.1` |
| `Short 64 B bursts (100% row-miss)` | `263.6` (`264.7`) | `183.5` (`183.9`) | `216.4` |
| `Mixed R/W 256 B alternating (same-row)` | `434.5` (`438.2`) | `376.1` (`380.5`) | `403.2` |
| `Mixed R/W 256 B alternating (100% row-miss)` | `419.9` (`422.3`) | `374.6` (`379.2`) | `396.0` |
| `Mixed R/W 64 B alternating (same-row)` | `291.7` (`297.1`) | `181.2` (`182.1`) | `223.6` |
| `Mixed R/W 64 B alternating (100% row-miss)` | `268.5` (`269.6`) | `183.0` (`183.8`) | `217.7` |

---

## 4. Pipelined Multi-Outstanding Matrix (Queue-Saturated, 100-Run Avg/Row, Data Verified)

| Workload | WR avg (peak) [MB/s] | RD avg (peak) [MB/s] | Comb avg [MB/s] |
| :--- | :---: | :---: | :---: |
| **`Pipelined 256 B bursts (same-row hits)`** | **`599.5` (`603.1`)** | **`582.9` (`588.3`)** | **`591.1`** |
| `Pipelined 256 B bursts (100% row-miss)` | `596.6` (`600.8`) | `578.1` (`584.9`) | `587.2` |
| `Pipelined 64 B bursts (same-row hits)` | `466.0` (`468.8`) | `568.6` (`574.7`) | `512.2` |
| `Pipelined 64 B bursts (100% row-miss)` | `390.8` (`391.6`) | `259.6` (`261.9`) | `312.0` |
| `Pipelined 16 B cache-line (same-row hits)` | `389.1` (`392.2`) | `437.5` (`445.0`) | `411.9` |
| `Pipelined 16 B cache-line (100% row-miss)` | `132.4` (`133.2`) | `78.2` (`78.4`) | `98.4` |
| **`Pipelined Mixed R/W 256 B (same-row, RAW)`** | — | — | **`731.7`** |
| `Pipelined Mixed R/W 64 B (same-row, RAW)` | — | — | `359.4` |
| `Pipelined Mixed R/W 16 B (same-row, RAW)` | — | — | `117.5` |
| `Pipelined Mixed R/W 64 B (row-miss, RAW)` | — | — | `334.4` |

---

## 5. Scalar / Cache-Line AXI4 Latency (6400 Transactions @ `75.94 MHz`)

| Transaction (`AW→B` / `AR→RLAST`) | WR avg (min) | RD avg (min) |
| :--- | :---: | :---: |
| `8 B scalar (same-row hit)` | `6.1` cyc (`80 ns`, min `6.0`) | `17.5` cyc (`231 ns`, min `17.3`) |
| `8 B scalar (100% row-miss)` | `8.9` cyc (`117 ns`, min `8.7`) | `19.8` cyc (`260 ns`, min `19.7`) |
| `16 B cache-line (same-row hit)` | `7.1` cyc (`93 ns`, min `7.0`) | `18.5` cyc (`243 ns`, min `18.2`) |
| `16 B cache-line (100% row-miss)` | `8.9` cyc (`118 ns`, min `8.7`) | `20.7` cyc (`273 ns`, min `20.7`) |
