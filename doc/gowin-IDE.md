# Gowin EDA Flow (Proprietary IDE)

Build and flash the Tang Primer 20K DDR3 controller and demo bitstreams using the official Gowin EDA toolchain (`gw_sh`), orchestrated by [`eda-flow.py`](../eda-flow.py) and [`fpga_run.py`](../fpga_run.py).

## Prerequisites

1. Run `setup-dev.bat` from the repository root (installs `mill.bat` and `oss-cad-suite`, including `openFPGALoader`).
2. Install Gowin EDA (tested with **Gowin EDA 1.9.10.03**).
3. Set `GOWIN_HOME` to your Gowin installation directory (or pass `--gowin-home` to `eda-flow.py`), so `gw_sh` can be located.

## Build & Flash Commands

### Standalone DDR3 Tester (`Ddr3TesterTop`)

Run headless synthesis and place-and-route into `build_eda/impl/pnr/`:

```powershell
python eda-flow.py --preset ddr3 --skip-compile
```

Flash SRAM and monitor the live UART memtest:

```powershell
python fpga_run.py --timeout 12 --pass-target 0
```

### UART Demo (`Ddr3UartDemoTop`)

Rebuild and flash the PC <-> DDR3 demo bitstream directly with `openFPGALoader`:

```powershell
python eda-flow.py --preset demo --skip-compile --flash openfpgaloader
```

### Useful Options

- `--skip-compile`: Reuse pre-generated Verilog in `hw/gen/` instead of invoking `mill.bat`.
- `--preset ddr3 | demo`: Selects `Ddr3TesterTop` or `Ddr3UartDemoTop`.
- `--flash openfpgaloader`: Programs the generated `.fs` bitstream to SRAM immediately after PnR.

## Benchmark Results

See [doc/bench-IDE.md](bench-IDE.md) for resource utilization, timing closure, and measured AXI4 DDR3 throughput on hardware with the Gowin IDE flow.
