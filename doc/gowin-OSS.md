# Open-Source Gowin Flow (Yosys + nextpnr-himbaechel + Apicula)

Build and flash the Tang Primer 20K DDR3 controller and demo bitstreams with the 100% open-source FPGA toolchain (`Yosys` -> `nextpnr-himbaechel` -> `gowin_pack` / Apicula -> `openFPGALoader`), orchestrated by [`oss-flow.py`](../oss-flow.py).

> [!NOTE]
> Upstream Apicula / `nextpnr-himbaechel` pull requests for the GW2A DDR3 PHY primitives (DLL, DQS, OSER8/IDES8, SSTL15/VREF, HCLK inter-bank routing, `clkoutd` / `CLKDIV`) are still under review. Until they are merged upstream, building from scratch requires the `ddr3-clean` branches from [`Juste-Leo2/apicula`](https://github.com/Juste-Leo2/apicula/tree/ddr3-clean) and [`Juste-Leo2/nextpnr`](https://github.com/Juste-Leo2/nextpnr/tree/ddr3-clean) with the `GW2A-18C` chipdb rebuilt.
>
> If you only want to try the hardware demo without building the toolchain, use `run-demo.bat` with the prebuilt [`demo/Ddr3UartDemoTop_oss.fs`](../demo/Ddr3UartDemoTop_oss.fs) (see the root [README](../README.md)).

## Prerequisites

1. Run `setup-dev.bat` from the repository root to download `mill.bat` and `oss-cad-suite` (Yosys, `openFPGALoader`, Verilator). If your Yosys build does not include the GW2A `DLL` blackbox yet, use Yosys `master` (or pass `--yosys-lib <path-to-cells_xtra_gw2a.v>`).
2. Clone and build `apicula` (`ddr3-clean`) and rebuild the `GW2A-18C` chipdb.
3. Clone and build `nextpnr-himbaechel` (`ddr3-clean`) pointing to that chipdb. On Windows, building `nextpnr-himbaechel` inside **WSL2** (Ubuntu/Linux) is recommended: `oss-flow.py` automatically invokes `wsl` when `--nextpnr` is a Linux path (e.g. `/home/<user>/nextpnr/build/nextpnr-himbaechel`) and converts Windows paths on the fly.

## Build & Flash Commands

### UART Demo (`Ddr3UartDemoTop`)

Synthesize, place-and-route, pack, and flash the live PC <-> DDR3 UART demo:

```powershell
python oss-flow.py --preset demo --skip-compile --nextpnr <path-to-nextpnr-himbaechel> --apicula-repo <path-to-apicula> --flash --port COM8
```

`--preset demo` automatically injects the `uart_rxp T13` pin constraint when needed.

### Standalone DDR3 Tester (`Ddr3TesterTop`)

Synthesize, place-and-route, and pack the autonomous hardware memtest:

```powershell
python oss-flow.py --preset ddr3 --skip-compile --nextpnr <path-to-nextpnr-himbaechel> --apicula-repo <path-to-apicula> --flash --port COM8
```

### Useful `oss-flow.py` Options

- `--skip-compile`: Reuse pre-generated Verilog in `hw/gen/` instead of invoking `mill.bat`.
- `--skip-synth` / `--skip-pnr`: Resume from an existing synthesis JSON or PnR output.
- `--workdir <dir>`: Set the build directory (defaults to `build_oss`).
- `--apicula-python <path>`: Specify the Python interpreter for `gowin_pack` if not using the default `.venv`.
- `--wsl-distro <name>`: Optional WSL2 distribution name when `--nextpnr` points to a WSL Linux binary.

## Benchmark Results

See [doc/bench-oss.md](bench-oss.md) for resource utilization, timing closure (`clkoutd` / `io_fclk`), and measured AXI4 DDR3 throughput on hardware with the open-source flow.
