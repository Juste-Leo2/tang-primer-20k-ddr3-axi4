#!/usr/bin/env python3
"""Minimal Gowin gw_sh.exe oracle probe for GW2A-18C reverse engineering.

Compiles small Verilog + CST snippets through Gowin IDE headless, inspects exact
tile bits (or diffs two probes), and decodes bits against Apicula's chipdb.
"""

import argparse
import glob
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_APICULA = Path(os.environ.get("APICULA_REPO", r"E:\apicula"))

PRESETS = {
    "dll": (
        """module top(input wire clk, input wire rst, output wire lck);
        wire [7:0] step;
        DLL #(.CODESCAL("101"), .SCAL_EN("true"), .DIV_SEL(1'b0)) u_dll(
            .CLKIN(clk), .RESET(rst), .STOP(1'b0), .UPDNCNTL(1'b0), .STEP(step), .LOCK(lck)
        );
        endmodule""",
        'IO_LOC "clk" H11;\nIO_LOC "rst" K16;\nIO_LOC "lck" J16;\n',
        [(54, 55)],
    ),
    "hclk_pll": (
        """module top(input wire clkin, input wire d, input wire rst, input wire oe, inout wire dq, output wire q);
        wire fclk, ck, pclk, lck, ow, oew;
        rPLL #(.FCLKIN("27"), .FBDIV_SEL(44), .IDIV_SEL(3), .ODIV_SEL(2), .DYN_SDIV_SEL(4)) u_pll(
            .CLKIN(clkin), .CLKOUT(fclk), .CLKOUTP(ck), .CLKOUTD(pclk), .LOCK(lck),
            .RESET(1'b0), .RESET_P(1'b0), .CLKFB(1'b0),
            .FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0), .PSDA(4'd0), .DUTYDA(4'd0), .FDLY(4'd0)
        );
        OBUF u_ob(.I(ow), .O(dq));
        OSER8 u_os(.D0(d),.D1(d),.D2(d),.D3(d),.D4(d),.D5(d),.D6(d),.D7(d),.TX0(oe),.TX1(oe),.TX2(oe),.TX3(oe),
                   .FCLK(fclk),.PCLK(pclk),.RESET(rst),.Q0(ow),.Q1(oew));
        assign q = lck;
        endmodule""",
        'IO_LOC "clkin" H11;\nIO_LOC "d" P16;\nIO_LOC "rst" K16;\nIO_LOC "oe" N16;\n'
        'IO_LOC "dq" G5;\nIO_PORT "dq" IO_TYPE=SSTL15 PULL_MODE=NONE DRIVE=8 BANK_VCCIO=1.5;\n'
        'IO_LOC "q" L14;\nINS_LOC "u_pll" PLL_L[0];\n',
        [(9, 0), (27, 0), (27, 26), (54, 27), (54, 28)],
    ),
}


def ensure_apicula_env(apicula_repo: Path) -> None:
    if str(apicula_repo) not in sys.path:
        sys.path.insert(0, str(apicula_repo))
    try:
        import msgspec  # noqa: F401
        from apycula import chipdb  # noqa: F401
        return
    except ImportError:
        venv_py = Path(os.environ.get("APICULA_PYTHON", str(apicula_repo / "env" / "Scripts" / "python.exe")))
        if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
            raise SystemExit(subprocess.run([str(venv_py), *sys.argv]).returncode)
        raise


def find_gw_sh() -> Path:
    if "GOWIN_HOME" in os.environ:
        cand = Path(os.environ["GOWIN_HOME"]) / "IDE" / "bin" / "gw_sh.exe"
        if cand.exists():
            return cand
    default_gw = Path(r"C:\Gowin\Gowin_V1.9.11.03_Education_x64\IDE\bin\gw_sh.exe")
    if default_gw.exists():
        return default_gw
    for hit in glob.glob(r"C:\Gowin\*\IDE\bin\gw_sh.exe"):
        return Path(hit)
    return default_gw


def compile_gw(gw_sh: Path, vsrc: str, cst: str, device: str, part: str) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "top.v").write_text(vsrc, encoding="utf-8")
        (p / "top.cst").write_text(cst, encoding="utf-8")
        (p / "build.tcl").write_text(
            f"set_device -name {device} {part}\n"
            "add_file top.v\n"
            "add_file top.cst\n"
            "set_option -use_mspi_as_gpio 1\n"
            "set_option -use_ready_as_gpio 1\n"
            "set_option -use_done_as_gpio 1\n"
            "set_option -use_sspi_as_gpio 1\n"
            "run all\n",
            encoding="utf-8",
        )
        r = subprocess.run([str(gw_sh), "build.tcl"], cwd=td, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"gw_sh failed rc={r.returncode}:\n{r.stdout[-1500:]}\n{r.stderr[-500:]}")
        return (p / "impl" / "pnr" / "project.fs").read_bytes()


def parse_tile(spec: str) -> tuple[int, int]:
    r_s, c_s = spec.split(",", 1)
    return int(r_s.strip()), int(c_s.strip())


def main() -> int:
    ap = argparse.ArgumentParser(description="Compile minimal Gowin IDE probes and inspect tile fuses")
    ap.add_argument("--preset", choices=sorted(PRESETS.keys()), default=None)
    ap.add_argument("--v", type=Path, default=None, help="Verilog file 1")
    ap.add_argument("--cst", type=Path, default=None, help="CST file 1")
    ap.add_argument("--v2", type=Path, default=None, help="Optional second Verilog file to diff")
    ap.add_argument("--cst2", type=Path, default=None, help="Optional second CST file to diff")
    ap.add_argument("--tile", action="append", default=[], help="Tile R,C to inspect (repeatable)")
    ap.add_argument("--device", default="GW2A-18C")
    ap.add_argument("--part", default="GW2A-LV18PG256C8/I7")
    ap.add_argument("--apicula-repo", type=Path, default=DEFAULT_APICULA)
    args = ap.parse_args()

    ensure_apicula_env(args.apicula_repo)
    from apycula import bitmatrix, bslib, chipdb

    gw_sh = find_gw_sh()
    if not gw_sh.exists():
        raise SystemExit(f"gw_sh.exe not found: {gw_sh}")

    if args.preset:
        vsrc, cst, default_tiles = PRESETS[args.preset]
        tiles = [parse_tile(t) for t in args.tile] if args.tile else default_tiles
    elif args.v and args.cst:
        vsrc = args.v.read_text(encoding="utf-8")
        cst = args.cst.read_text(encoding="utf-8")
        tiles = [parse_tile(t) for t in args.tile] or [(54, 27)]
    else:
        raise SystemExit("Specify --preset or both --v and --cst")

    db = chipdb.load_chipdb(str(args.apicula_repo / "apycula" / f"{args.device}.msgpack.xz"))

    def load_bm(fs_bytes: bytes):
        with tempfile.NamedTemporaryFile(suffix=".fs", delete=False) as tf:
            tf.write(fs_bytes)
            tmp_name = tf.name
        try:
            return chipdb.tile_bitmap(db, bslib.read_bitstream(tmp_name)[0], empty=True)
        finally:
            Path(tmp_name).unlink(missing_ok=True)

    bm1 = load_bm(compile_gw(gw_sh, vsrc, cst, args.device, args.part))
    bm2 = None
    if args.v2 or args.cst2:
        vsrc2 = args.v2.read_text(encoding="utf-8") if args.v2 else vsrc
        cst2 = args.cst2.read_text(encoding="utf-8") if args.cst2 else cst
        bm2 = load_bm(compile_gw(gw_sh, vsrc2, cst2, args.device, args.part))

    for r, c in tiles:
        b1 = {(int(rr), int(cc)) for rr, cc in zip(*bitmatrix.nonzero(bm1[(r, c)]))}
        if bm2 is None:
            print(f"({r:2d},{c:2d}) [{len(b1)} bits]: {sorted(b1)}")
        else:
            b2 = {(int(rr), int(cc)) for rr, cc in zip(*bitmatrix.nonzero(bm2[(r, c)]))}
            print(f"({r:2d},{c:2d}): only_1={sorted(b1 - b2)} | only_2={sorted(b2 - b1)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
