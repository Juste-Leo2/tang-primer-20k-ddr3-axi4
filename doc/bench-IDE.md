# DDR3 Hardware Benchmarks — Gowin EDA IDE (gw_sh 1.9.11.03)

Measured on **2026-12-12** on a physical **Tang Primer 20K** (GW2A-LV18PG256C8/I7, COM8 @ 115200 baud, SRAM `-m` only) from the exact same SpinalHDL RTL as [doc/bench-oss.md](bench-oss.md).

---

## 1. Ddr3TesterTop Across Bus Widths (32 / 64 / 128-bit, 1000 Passes × 2 Runs)

Each configuration was tested across 2 consecutive SRAM flash + `fpga_run.py --pass-target 1000` runs (16 KiB written + 16 KiB read per pass @ 75.94 MHz; clean Run 2 reported below).

| Mode | Logic | REG | BSRAM | clkoutd Fmax (75.94 MHz) | io_fclk Fmax (303.77 MHz) | HW Status (Run 1 & 2) | WR / RD Throughput (avg) |
|---|---|---|---|---|---|---|---|
| **32-bit** (--32) | 6675 | 2564 | 1 | — | — | 1000/1000 PASS, 0 FAIL | **295.9 / 283.9 MB/s** (4205.0 / 4382.0 cyc) |
| **64-bit** (default) | 6715 | 2601 | 1 | 67.86 MHz | **552.28 MHz** (PASS) | 1000/1000 PASS, 0 FAIL | **546.9 / 519.0 MB/s** (2274.8 / 2397.1 cyc) |
| **128-bit** (--128) | 5853 | 2291 | 5 | — | — | 1000/1000 PASS, 0 FAIL | **960.1 / 797.9 MB/s** (1295.9 / 1559.3 cyc) |

---

## 2. Ddr3UartDemoTop (64-bit AXI4) — Synthesis & Place/Route (Gowin EDA 1.9.11.03)

| Metric | Measured value |
| :--- | :--- |
| Top-level | Ddr3UartDemoTop (64-bit AXI4 @ 75.94 MHz, DDR3 @ 303.75 MHz) |
| Bitstream | [demo/Ddr3UartDemoTop_ide.fs](../demo/Ddr3UartDemoTop_ide.fs) (4512 KiB) |
| Resources | 6112 Logic, 2328 REG, 0 BSRAM |
| Fmax io_fclk | **385.94 MHz** (target 303.77 MHz — PASS) |
| Fmax clkoutd | 70.85 MHz (target 75.94 MHz — UART bench FSM path) |

---

## 3. Sequential Matrix (1 Transaction In-Flight, 100-Run Avg/Row, 3 Consecutive Runs Verified)

Theoretical single-direction ceiling of the 64-bit AXI4 bus at 75.94 MHz: **607.5 MB/s**.

| Workload | WR avg (peak) [MB/s] | RD avg (peak) [MB/s] | Comb avg [MB/s] |
| :--- | :---: | :---: | :---: |
| Sequential 2 KiB bursts (same-row hits) | 579.8 (585.2) | 549.9 (558.7) | 564.5 |
| Sequential 256 B bursts (same-row hits) | 430.4 (435.2) | 391.0 (395.0) | 409.8 |
| Short 256 B bursts (100% row-miss) | 415.6 (420.0) | 382.0 (385.5) | 398.1 |
| Short 64 B bursts (same-row hits) | 295.6 (296.7) | 195.2 (196.7) | 235.1 |
| Short 64 B bursts (100% row-miss) | 263.5 (264.7) | 183.5 (183.9) | 216.3 |
| Mixed R/W 256 B alternating (same-row) | 434.1 (438.5) | 376.0 (379.7) | 403.0 |
| Mixed R/W 256 B alternating (100% row-miss) | 420.0 (423.6) | 374.3 (379.2) | 395.8 |
| Mixed R/W 64 B alternating (same-row) | 291.7 (296.9) | 181.2 (182.1) | 223.5 |
| Mixed R/W 64 B alternating (100% row-miss) | 268.7 (269.6) | 183.2 (183.8) | 217.8 |

---

## 4. Pipelined Multi-Outstanding Matrix (Queue-Saturated, 100-Run Avg/Row, Data Verified)

| Workload | WR avg (peak) [MB/s] | RD avg (peak) [MB/s] | Comb avg [MB/s] |
| :--- | :---: | :---: | :---: |
| **Pipelined 256 B bursts (same-row hits)** | **599.5 (603.1)** | **583.5 (588.3)** | **591.4** |
| Pipelined 256 B bursts (100% row-miss) | 596.1 (600.8) | 578.7 (584.9) | 587.3 |
| Pipelined 64 B bursts (same-row hits) | 466.2 (468.8) | 568.8 (574.7) | 512.4 |
| Pipelined 64 B bursts (100% row-miss) | 390.8 (391.6) | 259.4 (261.9) | 311.8 |
| Pipelined 16 B cache-line (same-row hits) | 389.0 (392.2) | 437.3 (445.6) | 411.7 |
| Pipelined 16 B cache-line (100% row-miss) | 132.3 (133.2) | 78.2 (78.4) | 98.3 |
| **Pipelined Mixed R/W 256 B (same-row, RAW)** | — | — | **731.9** |
| Pipelined Mixed R/W 64 B (same-row, RAW) | — | — | 359.4 |
| Pipelined Mixed R/W 16 B (same-row, RAW) | — | — | 117.5 |
| Pipelined Mixed R/W 64 B (row-miss, RAW) | — | — | 334.5 |

---

## 5. Scalar / Cache-Line AXI4 Latency (6400 Transactions @ 75.94 MHz)

| Transaction (AW→B / AR→RLAST) | WR avg (min) | RD avg (min) |
| :--- | :---: | :---: |
| 8 B scalar (same-row hit) | 6.1 cyc (81 ns, min 6.0) | 17.5 cyc (231 ns, min 17.3) |
| 8 B scalar (100% row-miss) | 8.9 cyc (117 ns, min 8.7) | 19.7 cyc (260 ns, min 19.7) |
| 16 B cache-line (same-row hit) | 7.1 cyc (93 ns, min 7.0) | 18.5 cyc (243 ns, min 18.2) |
| 16 B cache-line (100% row-miss) | 8.9 cyc (118 ns, min 8.7) | 20.7 cyc (273 ns, min 20.7) |

---

## 6. Queue Depth Scaling (maxOutstanding = 2 / 4 / 8 / 16, 64-bit Hardware)

Because Gowin SSRAM (RAM16S4) is natively 16-deep, queue depths 2, 4, 8, and 16 all use 85 SSRAM (~5.1K LUT). Key scaling highlights (100-run avg, MB/s):

| Queue-Saturated Workload | max = 2 (WR / RD / Comb) | max = 4 (WR / RD / Comb) | max = 8 default (WR / RD / Comb) | max = 16 (WR / RD / Comb) |
|---|---|---|---|---|
| 256 B Hit | 599.7 / 582.3 (590.8) | 599.8 / 582.6 (591.0) | **599.3 / 582.4 (590.8)** | 599.5 / 583.1 (591.2) |
| 64 B Hit | 466.6 / 463.7 (465.1) | 466.6 / 568.3 (512.4) | **466.4 / 568.8 (512.6)** | 466.1 / 568.5 (512.3) |
| 16 B Cache-Line Hit | 388.2 / 133.5 (198.7) | 388.9 / 262.2 (313.2) | **388.7 / 438.1 (411.9)** | **389.0 / 558.4 (458.6)** |
