#!/usr/bin/env python3
"""Compare an OSS GW2A bitstream against a Gowin IDE reference bitstream.

Automatically uses the local Apicula venv (E:\\apicula\\env) if apycula/msgspec
are not importable in the current Python interpreter.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_APICULA = Path(os.environ.get("APICULA_REPO", r"E:\apicula"))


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


def tile_pips(db, row: int, col: int) -> set[tuple[int, int]]:
    ti = db[(row, col)]
    pips: set[tuple[int, int]] = set()
    for d in (ti.pips, getattr(ti, "clock_pips", {}), db.hclk_pips.get((row, col), {})):
        for ss in d.values():
            for bs in ss.values():
                pips.update((int(r), int(c)) for r, c in bs)
    return pips


def ones_at(bm, row: int, col: int, bitmatrix_mod) -> set[tuple[int, int]]:
    return {(int(r), int(c)) for r, c in zip(*bitmatrix_mod.nonzero(bm[(row, col)]))}


def decode_tile_bits(db, attrids, row: int, col: int, bits: set[tuple[int, int]]) -> list[str]:
    if not bits:
        return []
    ti = db[(row, col)]
    lines = []
    for dname, d in (("pip", ti.pips), ("clk_pip", getattr(ti, "clock_pips", {})), ("hclk_pip", db.hclk_pips.get((row, col), {}))):
        for dst, ss in d.items():
            for src, bs in ss.items():
                if bs and bs <= bits:
                    lines.append(f"  {dname}: {dst} <- {src} {sorted(bs)}")
    for src_name, tbl in (("shortval", db.shortval.get(ti.ttyp, {})),
                          ("longfuses", db.longfuses.get(ti.ttyp, {})),
                          ("longval", db.longval.get(ti.ttyp, {}))):
        for tname, entries in tbl.items():
            for k, bs in entries.items():
                inter = bs & bits
                if inter:
                    lines.append(f"  {src_name}[{tname}]{k}: {sorted(inter)}")
    return lines


def parse_tile_arg(spec: str) -> tuple[int, int]:
    r_s, c_s = spec.split(",", 1)
    return int(r_s.strip()), int(c_s.strip())


def main() -> int:
    ap = argparse.ArgumentParser(description="Diff OSS .fs vs Gowin IDE .fs using Apicula chipdb")
    ap.add_argument("--oss", type=Path, default=REPO / "build_oss" / "Ddr3TesterTop.fs")
    ap.add_argument("--gw", type=Path, default=REPO / "build_eda" / "impl" / "pnr" / "Ddr3TesterTop.fs")
    ap.add_argument("--apicula-repo", type=Path, default=DEFAULT_APICULA)
    ap.add_argument("--chipdb", type=Path, default=None, help="Path to GW2A-18C.msgpack.xz")
    ap.add_argument("--tile", action="append", default=[], help="Inspect specific R,C tile (repeatable)")
    ap.add_argument("--include-hclk-cols", action="store_true", help="Include cols 27,28,33 in row-54 non-pip check")
    args = ap.parse_args()

    ensure_apicula_env(args.apicula_repo)
    from apycula import attrids, bitmatrix, bslib, chipdb

    chipdb_path = args.chipdb or (args.apicula_repo / "apycula" / "GW2A-18C.msgpack.xz")
    for p in (args.oss, args.gw, chipdb_path):
        if not p.exists():
            raise SystemExit(f"missing file: {p}")

    db = chipdb.load_chipdb(str(chipdb_path))
    bm_o = chipdb.tile_bitmap(db, bslib.read_bitstream(str(args.oss))[0], empty=True)
    bm_g = chipdb.tile_bitmap(db, bslib.read_bitstream(str(args.gw))[0], empty=True)

    print(f"[diff] GW : {args.gw}")
    print(f"[diff] OSS: {args.oss}")

    skip_cols = set() if args.include_hclk_cols else {27, 28, 33}
    row54_nonpip = []
    for col in range(db.cols):
        if col in skip_cols:
            continue
        pips = tile_pips(db, 54, col)
        fg = ones_at(bm_g, 54, col, bitmatrix) - pips
        fo = ones_at(bm_o, 54, col, bitmatrix) - pips
        if fg != fo:
            row54_nonpip.append((col, sorted(fg - fo), sorted(fo - fg)))

    print(f"[row 54 non-pip diffs (excl {sorted(skip_cols)})]: {len(row54_nonpip)} col(s)")
    for col, g_minus_o, o_minus_g in row54_nonpip:
        print(f"  col {col:2d}: gw-oss={g_minus_o} oss-gw={o_minus_g}")

    key_tiles = [(9, 0), (0, 45), (27, 0), (27, 26), (27, 27), (27, 28), (54, 9), (54, 10), (54, 27), (54, 28), (54, 45), (54, 55)]
    print("[key HCLK / PLL / DQS / DLL tiles]:")
    for r, c in key_tiles:
        fg = ones_at(bm_g, r, c, bitmatrix)
        fo = ones_at(bm_o, r, c, bitmatrix)
        if fg != fo:
            print(f"  ({r:2d},{c:2d}): gw-oss={sorted(fg - fo)} | oss-gw={sorted(fo - fg)}")
        else:
            print(f"  ({r:2d},{c:2d}): MATCH ({len(fg)} bits)")

    for spec in args.tile:
        r, c = parse_tile_arg(spec)
        fg = ones_at(bm_g, r, c, bitmatrix)
        fo = ones_at(bm_o, r, c, bitmatrix)
        print(f"[detail ({r},{c})]")
        print(f"  gw  ({len(fg)}): {sorted(fg)}")
        print(f"  oss ({len(fo)}): {sorted(fo)}")
        if fg - fo:
            print("  -- decode gw-oss --")
            for line in decode_tile_bits(db, attrids, r, c, fg - fo):
                print(line)
        if fo - fg:
            print("  -- decode oss-gw --")
            for line in decode_tile_bits(db, attrids, r, c, fo - fg):
                print(line)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
