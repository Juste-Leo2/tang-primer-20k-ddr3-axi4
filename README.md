# tang-primer-20k-ddr3-axi4

Open-source DDR3 + AXI4 memory subsystem written in **SpinalHDL** for the **Sipeed Tang Primer 20K** (GW2A-LV18PG256C8/I7), driving Gowin native DDR primitives (OSER8_MEM, IDES8_MEM, DQS, DLL).

> [!WARNING]
> Experimental hobby project, not proven in industrial environments. Bugs may still remain, so use it at your own risk (MIT "AS IS" license) and do not use it in critical production systems.

## Verified Hardware Results (64-bit, Tang Primer 20K)

Measured on physical hardware at 75.94 MHz controller clock / 303.75 MHz DDR3 CK (607.5 MB/s theoretical 64-bit AXI4 ceiling):

| Toolchain | Sequential (2 KiB) | Pipelined (256 B) | Timing (`clkoutd` Demo) |
|---|---|---|---|
| **Open-Source** (Yosys + nextpnr + Apicula) | 579.6 MB/s WR / 550.1 MB/s RD | **599.5 MB/s** WR (peak 603.1) / **582.9 MB/s** RD | 93.40 MHz (PASS) |
| **Gowin IDE** (`gw_sh`) | 579.8 MB/s WR / 549.9 MB/s RD | **599.5 MB/s** WR (peak 603.1) / **583.5 MB/s** RD | 70.85 MHz (Tester 77.13 MHz) |

- Detailed Open-Source benchmarks: [doc/bench-oss.md](doc/bench-oss.md)
- Detailed Gowin IDE benchmarks (32 / 64 / 128-bit & queue scaling): [doc/bench-IDE.md](doc/bench-IDE.md)

## Quick PC ↔ DDR3 Demo (demo/)

Ready-to-run bitstreams + pyserial visualizer in [demo/](demo/) (**no Mill, Gowin IDE, or pre-installed Python required**): just run `run-demo.bat` (downloads local `uv` + `openFPGALoader` if missing, auto-detects the COM port, and flashes [Ddr3UartDemoTop_oss.fs](demo/Ddr3UartDemoTop_oss.fs) by default, or [Ddr3UartDemoTop_ide.fs](demo/Ddr3UartDemoTop_ide.fs) with `--IDE`):

<p align="center">
  <a href="doc/demo.gif"><img src="doc/demo.gif" width="340" alt="Tang Primer 20K DDR3 Demo" /></a>
</p>

```powershell
# Plug-and-play: auto-installs uv + openFPGALoader if needed, detects COM port,
# flashes the OSS bitstream to SRAM, round-trips an RGB image + text, and graphs live MB/s
.\run-demo.bat

# Run the 100-iteration workload + row-miss + scalar latency suite
.\run-demo.bat --workload

# Use --IDE to flash the Gowin IDE prebuilt bitstream instead of the OSS default
.\run-demo.bat --IDE
```

> **Board & Windows driver tip:** if you re-flash SRAM repeatedly while the board stays powered and observe a data/calibration glitch, unplug and replug the USB cable to power-cycle the SDRAM/PHY cleanly. If Windows does not detect the JTAG programmer (`openFPGALoader`), use **[Zadig](https://zadig.akeo.ie/)** to install **WinUSB** on the JTAG interface only (keep the UART/COM interface on the default USB Serial driver).

## Documentation

- [Plug-and-Play Usage & AXI4 Integration](doc/usage.md) (SpinalHDL instantiation, 32/64/128-bit, async clock-domain crossing)
- [Open-Source Toolchain (Yosys + nextpnr-himbaechel + Apicula)](doc/gowin-OSS.md)
- [Gowin EDA Toolchain (Proprietary IDE)](doc/gowin-IDE.md)

SpinalHDL commands (Windows):

```powershell
.\setup-dev.bat                                     # Downloads Mill + OSS CAD Suite (Verilator, openFPGALoader) + w64devkit

.\mill.bat -i ddr3.runMain ddr3.Ddr3Gen             # Generate Verilog in hw/gen/ (flags: --32 | --128, --cdc, --outstanding N)
.\mill.bat -i ddr3.test                             # Run all Verilator unit tests (24 tests)
```

## Acknowledgments

This project would not have been possible without:
- **[SpinalHDL](https://spinalhdl.github.io/SpinalDoc-RTD/)** for its expressive Scala-based hardware description, Axi4 / Axi4CC ecosystem, and SpinalSim/Verilator integration.
- **[Yosys](https://yosyshq.net/yosys/)**, **[nextpnr-himbaechel](https://github.com/YosysHQ/nextpnr)**, and **[Apicula](https://github.com/YosysHQ/apicula)** for the open-source FPGA synthesis, place-and-route, and Gowin bitstream packing toolchain.
- **[nand2mario/ddr3-tang-primer-20k](https://github.com/nand2mario/ddr3-tang-primer-20k)** for the foundational Tang Primer 20K pin constraints, PLL setup, and reference Gowin DDR3 PHY bring-up.
- **LLM coding assistants** that greatly helped throughout architecture, bring-up, debugging, and verification: **Gemini** (via **Antigravity**) and **DeepSeek** (via **OpenCode**).

<table>
  <tr>
    <td align="center" width="180">
      <a href="https://www.pcbway.com/">
        <img src="doc/pcbway.jpg" alt="PCBWay Logo" width="140" />
      </a>
    </td>
    <td>
      Supported by <a href="https://www.pcbway.com/">PCBWay</a> for upcoming custom FPGA hardware prototypes.
    </td>
  </tr>
</table>


## License

- **SpinalHDL implementation & scripts:** [MIT License](LICENSE), Léonard Adamo ([Juste-Leo2](https://github.com/Juste-Leo2))
- **PLL wrapper & board constraints (src/):** [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0), adapted from [nand2mario/ddr3-tang-primer-20k](https://github.com/nand2mario/ddr3-tang-primer-20k)
