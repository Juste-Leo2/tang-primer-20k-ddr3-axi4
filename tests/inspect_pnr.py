#!/usr/bin/env python3
"""Inspect nextpnr-himbaechel PnR JSON and log for Tang Primer 20K DDR3."""

import argparse
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def parse_routing_tiles(routing_str: str) -> list[tuple[str, str, str]]:
    """Parse nextpnr ROUTING attribute into (wire, pip_src, strength) entries."""
    if not routing_str:
        return []
    parts = routing_str.split(";")
    out = []
    for i in range(0, len(parts) - 2, 3):
        out.append((parts[i], parts[i + 1], parts[i + 2]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Inspect nextpnr PnR JSON + log for DDR3")
    ap.add_argument("--pnr", type=Path, default=REPO / "build_oss" / "Ddr3TesterTop_pnr.json")
    ap.add_argument("--log", type=Path, default=None, help="nextpnr log (default: sibling *_nextpnr.log)")
    args = ap.parse_args()

    pnr_path = args.pnr.resolve()
    if not pnr_path.exists():
        raise SystemExit(f"PnR JSON not found: {pnr_path}")

    log_path = args.log
    if log_path is None:
        cand = pnr_path.with_name(pnr_path.name.replace("_pnr.json", "_nextpnr.log"))
        if cand.exists():
            log_path = cand

    data = json.loads(pnr_path.read_text(encoding="utf-8"))
    mod = next(iter(data["modules"].values()))
    cells = mod["cells"]
    netnames = mod["netnames"]

    print(f"[pnr] file: {pnr_path}")
    luts = sum(1 for c in cells.values() if c["type"].startswith("LUT"))
    dffs = sum(1 for c in cells.values() if c["type"].startswith("DFF"))
    print(f"[cells] LUT={luts} DFF={dffs}")

    # PLL, DLL, DQS
    for typ in ("rPLL", "DLL", "DQS"):
        found = [
            (n, c["attributes"].get("NEXTPNR_BEL", "?"), c.get("parameters", {}))
            for n, c in sorted(cells.items())
            if c["type"] == typ
        ]
        for n, bel, parms in found:
            extra = f" PSDA_SEL={parms.get('PSDA_SEL')}" if typ == "rPLL" and "PSDA_SEL" in parms else ""
            print(f"[{typ}] {n} @ {bel}{extra}")

    # Reset flip-flops (Yosys merge check: DFFNP are negedge-fclk reset/s1 cells; explicit ones keep fclkRstArea_rst_*)
    rst_ffs = sorted(
        (n, c["type"], c["attributes"].get("NEXTPNR_BEL", "?"))
        for n, c in cells.items()
        if "fclkRstArea_rst_" in n or c["type"] == "DFFNP"
    )
    print(f"[reset_303MHz] named_or_DFFNP={len(rst_ffs)} (unmerged PHY needs 6 IO + 2 cmd + 2 s1)")
    for n, t, bel in rst_ffs:
        short_n = n if len(n) <= 72 else f"...{n[-68:]}"
        print(f"  {bel:16s} {t:8s} {short_n}")

    # fclk / clkoutd routing path
    for net_key in sorted(netnames):
        if any(tok in net_key for tok in ("io_fclk", "clkoutd", "io_ck")):
            if net_key.endswith("$") or "lut" in net_key.lower() or "dff" in net_key.lower():
                continue
            if not any(net_key.endswith(suf) for suf in ("io_fclk", "clkoutd", "io_ck", "fclk", "pclk")):
                continue
            routing = parse_routing_tiles(netnames[net_key]["attributes"].get("ROUTING", ""))
            if not routing:
                continue
            hclk_hops = [w for w, _, _ in routing if any(k in w for k in ("HCLK", "PLL", "SPINE", "BBD"))]
            row54_hops = sorted({w for w, _, _ in routing if "R55C" in w or "Y54" in w or "HCLK_OUT" in w})
            print(f"[net] {net_key}: total_hops={len(routing)}")
            if hclk_hops:
                print(f"  clock_hops (first 16): {hclk_hops[:16]}")
            if row54_hops:
                print(f"  row54/hclk_out: {row54_hops[:16]}")

    # Log timing summary
    if log_path and log_path.exists():
        txt = log_path.read_text(encoding="utf-8", errors="replace")
        fmax = [l.strip() for l in txt.splitlines() if "Max frequency for clock" in l]
        print(f"[log] {log_path.name}:")
        for l in fmax[-4:]:
            print(f"  {l}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
