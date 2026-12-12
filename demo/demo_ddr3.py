#!/usr/bin/env python3
"""Plug-and-play PC <-> Tang Primer 20K DDR3 demo over UART (pyserial):
1. Optional --flash using the prebuilt demo/Ddr3UartDemoTop_oss.fs (default, --oss) or Ddr3UartDemoTop_ide.fs (--ide)
2. RGB image + text round-trip verified in physical DDR3 and displayed in terminal
3. Live AXI4 DDR3 throughput graph (MB/s + peaks) sampled from FPGA cycle counters

Run with the prepared virtualenv:
    .venv\\Scripts\\python.exe demo\\demo_ddr3.py --flash --port COM8
"""

import argparse
from collections import deque
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
import serial
import serial.tools.list_ports

DEMO_DIR = Path(__file__).resolve().parent
REPO_DIR = DEMO_DIR.parent
DEFAULT_OSS_FS = DEMO_DIR / "Ddr3UartDemoTop_oss.fs"
DEFAULT_IDE_FS = DEMO_DIR / "Ddr3UartDemoTop_ide.fs"

PCLK_HZ = 75_937_500
MAX_BURST_BYTES = 2048
SPARK = "▁▂▃▄▅▆▇█"


def flash_demo(fs_path: Path, board: str = "tangprimer20k") -> None:
    local_exe = REPO_DIR / "tools" / "oss-cad-suite" / "bin" / "openFPGALoader.exe"
    exe = str(local_exe) if local_exe.exists() else shutil.which("openFPGALoader")
    if not exe:
        raise FileNotFoundError("openFPGALoader not found (run setup.bat or add it to PATH)")
    env = os.environ.copy()
    if local_exe.exists():
        env["PATH"] = f"{local_exe.parent}{os.pathsep}{local_exe.parent.parent / 'lib'}{os.pathsep}{env.get('PATH', '')}"
    print(f"[flash] {fs_path.name} ({fs_path.stat().st_size // 1024} KiB) -> FPGA SRAM...")
    try:
        subprocess.run([exe, "-b", board, "-m", str(fs_path)], cwd=str(REPO_DIR), env=env, check=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"openFPGALoader failed (exit {exc.returncode}). "
            "On Windows, if the JTAG cable is not detected, use Zadig (https://zadig.akeo.ie/) "
            "to install the WinUSB driver on the JTAG interface (keep the UART/COM interface on its default USB Serial driver)."
        ) from exc


def read_exact(ser: serial.Serial, n: int) -> bytes:
    buf = bytearray()
    deadline = time.monotonic() + max(2.0, ser.timeout or 2.0)
    while len(buf) < n:
        chunk = ser.read(n - len(buf))
        if chunk:
            buf.extend(chunk)
        elif time.monotonic() > deadline:
            raise TimeoutError(f"UART timeout: got {len(buf)}/{n} bytes")
    return bytes(buf)


def ping_ddr3(ser: serial.Serial, retries: int = 20) -> None:
    for _ in range(retries):
        ser.reset_input_buffer()
        ser.write(b"P")
        if ser.read(1) == b"!":
            return
        time.sleep(0.1)
    raise RuntimeError("FPGA did not reply '!' (run with --flash or check COM port)")


def write_ddr3(ser: serial.Serial, addr: int, data: bytes) -> None:
    padded = data + b"\x00" * ((-len(data)) % 8)
    for off in range(0, len(padded), MAX_BURST_BYTES):
        chunk = padded[off : off + MAX_BURST_BYTES]
        ser.write(b"W" + struct.pack("<IB", addr + off, len(chunk) // 8 - 1) + chunk)
        if read_exact(ser, 1) != b"K":
            raise RuntimeError(f"Write error at 0x{addr + off:08X}")


def read_ddr3(ser: serial.Serial, addr: int, length: int) -> bytes:
    padded_len = ((length + 7) // 8) * 8
    out = bytearray()
    for off in range(0, padded_len, MAX_BURST_BYTES):
        n = min(MAX_BURST_BYTES, padded_len - off)
        ser.write(b"R" + struct.pack("<IB", addr + off, n // 8 - 1))
        out.extend(read_exact(ser, n))
    return bytes(out[:length])


def bench_ddr3(ser: serial.Serial, bursts: int = 8) -> tuple[float, float]:
    """Run (bursts * 2 KiB) AXI4 write+read benchmark on FPGA and return (wr_mbs, rd_mbs)."""
    ser.write(b"B" + bytes([bursts - 1]))
    status, wr_cyc, rd_cyc = struct.unpack("<cII", read_exact(ser, 9))
    if status != b"K":
        raise RuntimeError(f"DDR3 benchmark verify failed (status={status!r})")
    size_bytes = bursts * 2048
    return (size_bytes * PCLK_HZ / wr_cyc / 1e6, size_bytes * PCLK_HZ / rd_cyc / 1e6)


def bench_matrix(
    ser: serial.Serial, bursts: int, beats: int, mixed: bool, row_stride: bool, pipelined: bool = False
) -> tuple[float, float, float, int, int]:
    """Run configurable workload ('M') and return (wr_mbs, rd_mbs, combined_mbs, wr_cyc, rd_cyc)."""
    flags = (1 if mixed else 0) | (2 if row_stride else 0) | (4 if pipelined else 0)
    ser.write(b"M" + bytes([bursts - 1, beats - 1, flags]))
    status, wr_cyc, rd_cyc = struct.unpack("<cII", read_exact(ser, 9))
    if status != b"K":
        raise RuntimeError(
            f"DDR3 workload verify failed (status={status!r}, mixed={mixed}, row_stride={row_stride}, pipelined={pipelined})"
        )
    total_bytes = bursts * beats * 8
    wr_mbs = total_bytes * PCLK_HZ / wr_cyc / 1e6 if wr_cyc > 0 else 0.0
    rd_mbs = total_bytes * PCLK_HZ / rd_cyc / 1e6 if rd_cyc > 0 else 0.0
    comb_mbs = (2 * total_bytes) * PCLK_HZ / (wr_cyc + rd_cyc) / 1e6
    return wr_mbs, rd_mbs, comb_mbs, wr_cyc, rd_cyc


def _print_matrix(ser: serial.Serial, title: str, cases: list[tuple[str, int, int, bool, bool]], runs: int, pipelined: bool) -> None:
    print(f"\n{title} (64-bit AXI4 @ 75.94 MHz, avg over {runs} runs/row, data verified):")
    print(f"  {'Workload':<44} | {'WR avg (peak)':>15} | {'RD avg (peak)':>15} | {'Comb avg':>8}")
    print("  " + "-" * 93)
    for label, bursts, beats, mixed, row_stride in cases:
        tot_wr = tot_rd = 0
        pk_wr = pk_rd = pk_comb = 0.0
        for _ in range(runs):
            wr_mbs, rd_mbs, comb_mbs, wr_cyc, rd_cyc = bench_matrix(ser, bursts, beats, mixed, row_stride, pipelined)
            tot_wr += wr_cyc
            tot_rd += rd_cyc
            pk_wr = max(pk_wr, wr_mbs)
            pk_rd = max(pk_rd, rd_mbs)
            pk_comb = max(pk_comb, comb_mbs)
        bytes_tot = runs * bursts * beats * 8
        avg_comb = (2 * bytes_tot) * PCLK_HZ / (tot_wr + tot_rd) / 1e6
        if mixed and pipelined and tot_rd == 0:
            wr_col = f"{'--':>15}"
            rd_col = f"{'--':>15}"
        else:
            avg_wr = bytes_tot * PCLK_HZ / tot_wr / 1e6
            avg_rd = bytes_tot * PCLK_HZ / tot_rd / 1e6
            wr_col = f"{avg_wr:5.1f} ({pk_wr:5.1f})  "
            rd_col = f"{avg_rd:5.1f} ({pk_rd:5.1f})  "
        print(f"  {label:<44} | {wr_col} | {rd_col} | {avg_comb:8.1f}", flush=True)


def run_workload_suite(ser: serial.Serial, runs: int = 100, pipe_only: bool = False) -> None:
    seq_cases = [
        ("Sequential 2 KiB bursts (same-row hits)", 8, 256, False, False),
        ("Sequential 256 B bursts (same-row hits)", 64, 32, False, False),
        ("Short 256 B bursts (100% row-miss)", 64, 32, False, True),
        ("Short 64 B bursts (same-row hits)", 256, 8, False, False),
        ("Short 64 B bursts (100% row-miss)", 256, 8, False, True),
        ("Mixed R/W 256 B alternating (same-row)", 64, 32, True, False),
        ("Mixed R/W 256 B alternating (100% row-miss)", 64, 32, True, True),
        ("Mixed R/W 64 B alternating (same-row)", 256, 8, True, False),
        ("Mixed R/W 64 B alternating (100% row-miss)", 256, 8, True, True),
    ]
    pipe_cases = [
        ("Pipelined 256 B bursts (same-row hits)", 64, 32, False, False),
        ("Pipelined 256 B bursts (100% row-miss)", 64, 32, False, True),
        ("Pipelined 64 B bursts (same-row hits)", 256, 8, False, False),
        ("Pipelined 64 B bursts (100% row-miss)", 256, 8, False, True),
        ("Pipelined 16 B cache-line (same-row hits)", 256, 2, False, False),
        ("Pipelined 16 B cache-line (100% row-miss)", 256, 2, False, True),
        ("Pipelined Mixed R/W 256 B (same-row, RAW)", 64, 32, True, False),
        ("Pipelined Mixed R/W 64 B (same-row, RAW)", 256, 8, True, False),
        ("Pipelined Mixed R/W 16 B (same-row, RAW)", 256, 2, True, False),
        ("Pipelined Mixed R/W 64 B (row-miss, RAW)", 256, 8, True, True),
    ]
    if not pipe_only:
        _print_matrix(ser, "Hardware DDR3 Sequential Matrix (no saturation, 1 in-flight)", seq_cases, runs, pipelined=False)
    _print_matrix(ser, "Hardware DDR3 Pipelined Multi-Outstanding Matrix (queue-saturated)", pipe_cases, runs, pipelined=True)

    if pipe_only:
        return

    print(f"\nScalar / Cache-Line AXI4 Latency (avg over {runs * 64} txns @ 75.94 MHz):")
    print(f"  {'Transaction (AW->B / AR->RLAST)':<42} | {'WR avg (min)':>16} | {'RD avg (min)':>16}")
    print("  " + "-" * 82)
    lat_cases = [
        ("8 B scalar (same-row hit)", 64, 1, False),
        ("8 B scalar (100% row-miss)", 64, 1, True),
        ("16 B cache-line (same-row hit)", 64, 2, False),
        ("16 B cache-line (100% row-miss)", 64, 2, True),
    ]
    ns_per_cyc = 1e9 / PCLK_HZ
    for label, bursts, beats, row_stride in lat_cases:
        tot_wr = tot_rd = 0
        min_wr = min_rd = float("inf")
        for _ in range(runs):
            _, _, _, wr_cyc, rd_cyc = bench_matrix(ser, bursts, beats, False, row_stride, pipelined=False)
            tot_wr += wr_cyc
            tot_rd += rd_cyc
            min_wr = min(min_wr, wr_cyc / bursts)
            min_rd = min(min_rd, rd_cyc / bursts)
        w_avg = tot_wr / (runs * bursts)
        r_avg = tot_rd / (runs * bursts)
        print(f"  {label:<42} | {w_avg:4.1f} ({w_avg*ns_per_cyc:3.0f}ns, min {min_wr:3.1f}) | {r_avg:4.1f} ({r_avg*ns_per_cyc:3.0f}ns, min {min_rd:3.1f})", flush=True)


def make_demo_image(w: int = 32, h: int = 16) -> bytes:
    rgb = bytearray()
    cx, cy = (w - 1) / 2.0, (h - 1) / 2.0
    for y in range(h):
        for x in range(w):
            d = abs(x - cx) / 10.0 + abs(y - cy) / 6.0
            rgb.extend((255, int(230 * (1 - d)), 40) if d < 1 else (int(255 * x / (w - 1)), int(255 * y / (h - 1)), 190))
    return bytes(rgb)


def show_ansi_image(rgb: bytes, w: int = 32, h: int = 16) -> None:
    for y in range(0, h, 2):
        row = []
        for x in range(w):
            i1, i2 = (y * w + x) * 3, ((y + 1) * w + x) * 3
            row.append(f"\x1b[38;2;{rgb[i1]};{rgb[i1+1]};{rgb[i1+2]};48;2;{rgb[i2]};{rgb[i2+1]};{rgb[i2+2]}m\u2580")
        print("  " + "".join(row) + "\x1b[0m")


def bar_and_spark(val: float, peak: float, hist: deque[float], ceiling: float = 607.5) -> str:
    n = max(0, min(20, int(round(20 * val / ceiling))))
    bar = "#" * n + "-" * (20 - n)
    spark = "".join(SPARK[max(0, min(7, int(7 * v / ceiling)))] for v in hist)
    return f"[{bar}] {val:5.1f} MB/s (peak {peak:5.1f})  {spark}"


def detect_serial_port(baud: int) -> str:
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        raise RuntimeError("No serial ports found. Connect the Tang Primer 20K via USB or pass --port COMx.")

    def score(p: object) -> tuple[int, str]:
        desc = f"{getattr(p, 'description', '')} {getattr(p, 'manufacturer', '')}".lower()
        vid = getattr(p, "vid", None)
        if vid in (0x0403, 0x359F, 0x1A86, 0x10C4) or any(
            k in desc for k in ("tang", "sipeed", "bl702", "ftdi", "usb serial", "uart", "jtag")
        ):
            return (0, p.device)
        return (1, p.device)

    ordered = sorted(ports, key=score)
    for p in ordered:
        try:
            with serial.Serial(p.device, baud, timeout=0.4) as ser:
                ser.reset_input_buffer()
                ser.write(b"P")
                if ser.read(1) == b"!":
                    print(f"[uart] Auto-detected Tang Primer 20K on {p.device}")
                    return p.device
        except Exception:
            continue

    avail = ", ".join(f"{p.device} ({p.description})" for p in ordered)
    raise RuntimeError(
        f"Could not auto-detect Tang Primer 20K UART bridge. Available ports: {avail}. Pass --port COMx. "
        "(Windows driver tip: use Zadig https://zadig.akeo.ie/ only on the JTAG interface with WinUSB, "
        "and keep the UART/COM interface on the default USB Serial / CDC driver.)"
    )


def main() -> int:
    os.system("")
    ap = argparse.ArgumentParser(description="PC <-> Tang Primer 20K DDR3 UART demo + live bandwidth graph")
    ap.add_argument("--flash", action="store_true", help="Flash prebuilt demo bitstream to FPGA SRAM first")
    src_grp = ap.add_mutually_exclusive_group()
    src_grp.add_argument("--oss", action="store_true", help="Use open-source bitstream demo/Ddr3UartDemoTop_oss.fs (default)")
    src_grp.add_argument("--ide", "--IDE", dest="ide", action="store_true", help="Use Gowin IDE bitstream demo/Ddr3UartDemoTop_ide.fs")
    ap.add_argument("--fs", type=Path, default=None, help="Override bitstream .fs path for --flash")
    ap.add_argument("--port", default=None, help="Serial port (default: auto-detect)")
    ap.add_argument("--baud", type=int, default=115200, help="UART baud rate (default: 115200)")
    ap.add_argument("--samples", type=int, default=30, help="Live throughput samples (default: 30)")
    ap.add_argument("--bursts", type=int, default=8, help="2 KiB bursts per sample (default: 8 -> 16 KiB)")
    ap.add_argument("--workload", action="store_true", help="Run sequential vs pipelined vs row-miss matrix")
    ap.add_argument("--pipe-only", action="store_true", help="With --workload, run only the pipelined saturated matrix")
    ap.add_argument("--runs", type=int, default=100, help="Repetitions per row in --workload (default: 100)")
    args = ap.parse_args()

    if args.flash:
        fs_path = args.fs if args.fs is not None else (DEFAULT_IDE_FS if args.ide else DEFAULT_OSS_FS)
        flash_demo(fs_path)

    port = args.port if args.port else detect_serial_port(args.baud)

    with serial.Serial(port, args.baud, timeout=2.0) as ser:
        ping_ddr3(ser)
        print(f"[OK] Tang Primer 20K DDR3 bridge ready on {port} @ {args.baud} baud")

        if args.workload:
            run_workload_suite(ser, runs=args.runs, pipe_only=args.pipe_only)
            return 0

        msg = b"Hello Tang Primer 20K DDR3! AXI4 64-bit round-trip OK."
        write_ddr3(ser, 0x00001000, msg)

        img = make_demo_image(32, 16)
        write_ddr3(ser, 0x00100000, img)
        got = read_ddr3(ser, 0x00100000, len(img))
        assert got == img, "DDR3 image mismatch!"
        print(f"[OK] Image 32x16 RGB ({len(img)} B) round-trip @ 0x00100000:")
        show_ansi_image(got, 32, 16)

        got_msg = read_ddr3(ser, 0x00001000, len(msg))
        assert got_msg == msg, "Message mismatch!"
        print(f"[OK] Persistence @ 0x00001000: {got_msg.decode()}")

        print(f"\nLive AXI4 DDR3 throughput ({args.bursts * 2} KiB bursts, {args.samples} samples):")
        wr_hist, rd_hist = deque(maxlen=28), deque(maxlen=28)
        wr_peak = rd_peak = 0.0
        tty = sys.stdout.isatty()
        for i in range(args.samples):
            wr_mbs, rd_mbs = bench_ddr3(ser, args.bursts)
            wr_peak, rd_peak = max(wr_peak, wr_mbs), max(rd_peak, rd_mbs)
            wr_hist.append(wr_mbs)
            rd_hist.append(rd_mbs)
            if tty and i > 0:
                print("\x1b[2A", end="")
            if tty or i == args.samples - 1 or i == 0:
                print(f"  WR {bar_and_spark(wr_mbs, wr_peak, wr_hist)}")
                print(f"  RD {bar_and_spark(rd_mbs, rd_peak, rd_hist)}", flush=True)
            time.sleep(0.05)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
