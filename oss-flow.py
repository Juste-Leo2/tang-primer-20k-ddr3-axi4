#!/usr/bin/env python3
"""Headless Open-Source FPGA flow for Tang Primer 20K DDR3:
Yosys (synth_gowin) -> nextpnr-himbaechel -> Apicula gowin_pack -> optional flash/UART.

Works out-of-the-box with the local Windows + WSL2 workspace layout, and lets
every tool path be overridden via CLI flags or environment variables:
  YOSYS_BIN, YOSYS_GW2A_LIB, NEXTPNR_BIN, NEXTPNR_WSL_DISTRO,
  APICULA_PYTHON, APICULA_REPO, OSS_CAD_SUITE_HOME

Examples:
    python oss-flow.py --skip-compile
    python oss-flow.py --skip-compile --flash --timeout 20 --pass-target 5
    python oss-flow.py --preset demo --skip-compile --flash
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent

PRESETS = {
    "ddr3": (
        "Ddr3TesterTop",
        "hw/gen/Ddr3TesterTop.v",
        ["src/gowin_rpll/gowin_rpll.v"],
        "src/tang20k_nextpnr.cst",
    ),
    "demo": (
        "Ddr3UartDemoTop",
        "hw/gen/Ddr3UartDemoTop.v",
        ["src/gowin_rpll/gowin_rpll.v"],
        "src/tang20k_nextpnr.cst",
    ),
}


def find_mill_bat() -> Path:
    local_mill = REPO / "mill.bat"
    if local_mill.exists():
        return local_mill
    user_mill = Path.home() / ".spinalml_tools" / "mill.bat"
    if user_mill.exists():
        return user_mill
    found = shutil.which("mill.bat") or shutil.which("mill")
    return Path(found) if found else local_mill


def find_oss_cad_root() -> Path:
    env_home = os.environ.get("OSS_CAD_SUITE_HOME")
    if env_home and Path(env_home).exists():
        return Path(env_home)
    return REPO / "tools" / "oss-cad-suite"


def to_wsl_path(win_path: Path) -> str:
    p = win_path.resolve()
    drive = p.drive.rstrip(":").lower()
    if drive:
        rest = p.as_posix().split(":", 1)[1].lstrip("/")
        return f"/mnt/{drive}/{rest}"
    return p.as_posix()


def build_win_env(extra_bins: list[Path], pythonpath: Path | None = None) -> dict:
    env = os.environ.copy()
    parts = [str(p) for p in extra_bins if p and p.exists()]
    if parts:
        env["PATH"] = os.pathsep.join(parts) + os.pathsep + env.get("PATH", "")
    if pythonpath is not None and pythonpath.exists():
        prev = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{pythonpath}{os.pathsep}{prev}" if prev else str(pythonpath)
    return env


def run_step(cmd: list[str], cwd: Path, tag: str, env: dict | None = None,
             log_path: Path | None = None, echo: bool = True) -> tuple[int, str]:
    if echo:
        print(f"[{tag}] $ {' '.join(cmd)}", flush=True)
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    lines: list[str] = []
    log_f = log_path.open("w", encoding="utf-8") if log_path is not None else None
    try:
        for line in proc.stdout:
            lines.append(line)
            if log_f is not None:
                log_f.write(line)
                log_f.flush()
            if echo:
                print(line, end="", flush=True)
        rc = proc.wait()
    finally:
        if log_f is not None:
            log_f.close()
    return rc, "".join(lines)


def resolve_defaults(args: argparse.Namespace) -> dict:
    oss_root = find_oss_cad_root()

    yosys_bin = Path(args.yosys or os.environ.get("YOSYS_BIN") or (oss_root / "bin" / "yosys.exe"))
    if not yosys_bin.exists():
        which_y = shutil.which("yosys.exe") or shutil.which("yosys")
        if which_y:
            yosys_bin = Path(which_y)

    yosys_lib: Path | None = None
    if not args.no_yosys_lib:
        cand_lib = args.yosys_lib or os.environ.get("YOSYS_GW2A_LIB")
        if cand_lib:
            yosys_lib = Path(cand_lib)
        else:
            local_lib = Path(r"E:\yosys\techlibs\gowin\cells_xtra_gw2a.v")
            if local_lib.exists():
                yosys_lib = local_lib

    apicula_repo_raw = args.apicula_repo or os.environ.get("APICULA_REPO")
    if apicula_repo_raw:
        apicula_repo: Path | None = Path(apicula_repo_raw)
    elif Path(r"E:\apicula").exists():
        apicula_repo = Path(r"E:\apicula")
    else:
        apicula_repo = None

    apicula_py_raw = args.apicula_python or os.environ.get("APICULA_PYTHON")
    if apicula_py_raw:
        apicula_py: Path | None = Path(apicula_py_raw)
    elif apicula_repo and (apicula_repo / "env" / "Scripts" / "python.exe").exists():
        apicula_py = apicula_repo / "env" / "Scripts" / "python.exe"
    elif (oss_root / "lib" / "python3.11").exists():
        apicula_py = None  # fallback to gowin_pack.exe in oss-cad-suite / PATH
    else:
        apicula_py = Path(sys.executable)

    gowin_pack_exe = oss_root / "bin" / "gowin_pack.exe"
    if not gowin_pack_exe.exists():
        which_gp = shutil.which("gowin_pack.exe") or shutil.which("gowin_pack")
        if which_gp:
            gowin_pack_exe = Path(which_gp)

    nextpnr_bin = args.nextpnr or os.environ.get("NEXTPNR_BIN") or "/home/leonard/build-nextpnr/nextpnr-himbaechel"
    nextpnr_mode = "windows" if (Path(nextpnr_bin).suffix.lower() == ".exe" or (":" in nextpnr_bin and Path(nextpnr_bin).exists())) else "wsl"

    return {
        "oss_root": oss_root,
        "yosys_bin": yosys_bin,
        "yosys_lib": yosys_lib,
        "apicula_repo": apicula_repo,
        "apicula_py": apicula_py,
        "gowin_pack_exe": gowin_pack_exe,
        "nextpnr_bin": nextpnr_bin,
        "nextpnr_mode": nextpnr_mode,
        "wsl_distro": args.wsl_distro or os.environ.get("NEXTPNR_WSL_DISTRO"),
    }


def summarize_pnr(pnr_json: Path, pnr_log: Path) -> None:
    data = json.loads(pnr_json.read_text(encoding="utf-8"))
    mod = next(iter(data["modules"].values()))
    cells = mod["cells"]
    lut_n = sum(1 for c in cells.values() if c["type"].startswith("LUT"))
    dff_n = sum(1 for c in cells.values() if c["type"].startswith("DFF"))
    rst_ffs = sorted(
        (name, c["attributes"].get("NEXTPNR_BEL", "?"))
        for name, c in cells.items()
        if "fclkRstArea_rst_" in name or c["type"] == "DFFNP"
    )
    pll_bels = [
        (name, c["attributes"].get("NEXTPNR_BEL", "?"))
        for name, c in cells.items()
        if c["type"] == "rPLL"
    ]
    log_txt = pnr_log.read_text(encoding="utf-8", errors="replace") if pnr_log.exists() else ""
    fmax_lines = [l.strip() for l in log_txt.splitlines() if "Max frequency for clock" in l]
    print("=" * 60)
    print(f"[report] LUT={lut_n} DFF={dff_n} PLL={pll_bels} fclk_rst_ffs={len(rst_ffs)}")
    for line in fmax_lines[-4:]:
        print(f"[report] {line}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Open-source Yosys -> nextpnr -> Apicula DDR3 flow")
    ap.add_argument("--preset", choices=sorted(PRESETS.keys()), default="ddr3")
    ap.add_argument("--top", default=None, help="Override top module name")
    ap.add_argument("--workdir", type=Path, default=REPO / "build_oss", help="Output directory (default: build_oss)")
    ap.add_argument("--skip-compile", action="store_true", help="Skip Mill Ddr3Gen RTL regeneration")
    ap.add_argument("--skip-synth", action="store_true", help="Reuse existing synth.json in workdir")
    ap.add_argument("--skip-pnr", action="store_true", help="Reuse existing pnr.json in workdir")
    ap.add_argument("--report-only", action="store_true", help="Only summarize existing outputs in workdir")
    ap.add_argument("--device", default="GW2A-LV18PG256C8/I7")
    ap.add_argument("--family", default="GW2A-18C")
    ap.add_argument("--router", default="router2", choices=["router1", "router2"])
    ap.add_argument("--freq", type=float, default=75.94, help="Global nextpnr target MHz when no --sdc is used")
    ap.add_argument("--sdc", type=Path, default=None, help="Optional nextpnr-compatible SDC file")
    ap.add_argument("--seeds", default="1,2,3,4,5", help="Comma-separated nextpnr seeds to try until PASS")
    ap.add_argument("--timing-weight", type=int, default=40, help="nextpnr --placer-heap-timingweight (default: 40)")
    ap.add_argument("--critexp", type=int, default=4, help="nextpnr --placer-heap-critexp (default: 4)")
    ap.add_argument("--no-tmg-ripup", action="store_true", help="Disable nextpnr --tmg-ripup")
    ap.add_argument("--no-timing-allow-fail", action="store_true", help="Fail nextpnr when tightened SDC misses Fmax")
    ap.add_argument("--cst", type=Path, default=None, help="Override .cst constraints file")
    ap.add_argument("--yosys", default=None, help="Path to yosys binary")
    ap.add_argument("--yosys-lib", default=None, help="Path to Gowin blackbox lib (e.g. cells_xtra_gw2a.v)")
    ap.add_argument("--no-yosys-lib", action="store_true", help="Do not pass extra cells_xtra_gw2a.v to Yosys")
    ap.add_argument("--nextpnr", default=None, help="Path to nextpnr-himbaechel binary (WSL Linux path or Windows .exe)")
    ap.add_argument("--wsl-distro", default=None, help="Optional WSL distro name (e.g. Ubuntu)")
    ap.add_argument("--apicula-python", default=None, help="Python executable in Apicula venv")
    ap.add_argument("--apicula-repo", default=None, help="Path to Apicula source checkout")
    ap.add_argument("--flash", action="store_true", help="Flash SRAM (-m) and monitor UART via fpga_run.py")
    ap.add_argument("--port", default="COM8", help="Serial port for --flash (default: COM8)")
    ap.add_argument("--timeout", type=float, default=15.0, help="UART listen timeout for --flash")
    ap.add_argument("--pass-target", type=int, default=5, help="UART [PASS] target for --flash")
    ap.add_argument("--no-fail-fast", action="store_true", help="Keep listening after [FAIL] during --flash")
    args = ap.parse_args()

    preset_top, top_v_rel, extra_v_rels, cst_rel = PRESETS[args.preset]
    top = args.top or preset_top
    top_v = REPO / top_v_rel
    extra_vs = [REPO / r for r in extra_v_rels]
    cst_path = (args.cst if args.cst else REPO / cst_rel).resolve()

    work = args.workdir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    if args.preset == "demo" and cst_path.exists():
        cst_text = cst_path.read_text(encoding="utf-8")
        if "uart_rxp" not in cst_text:
            staged_cst = work / cst_path.name
            staged_cst.write_text(
                cst_text.rstrip()
                + '\nIO_LOC "uart_rxp" T13;\n'
                  'IO_PORT "uart_rxp" IO_TYPE=LVCMOS33 PULL_MODE=UP;\n',
                encoding="utf-8",
            )
            cst_path = staged_cst
    synth_ys = work / f"{top}_synth.ys"
    synth_json = work / f"{top}_synth.json"
    synth_log = work / f"{top}_yosys.log"
    pnr_json = work / f"{top}_pnr.json"
    pnr_log = work / f"{top}_nextpnr.log"
    fs_out = work / f"{top}.fs"

    cfg = resolve_defaults(args)
    win_env = build_win_env(
        [cfg["oss_root"] / "bin", cfg["oss_root"] / "lib"],
        pythonpath=cfg["apicula_repo"],
    )

    if args.report_only:
        if not pnr_json.exists() or not fs_out.exists():
            raise SystemExit(f"[report] missing outputs in {work}")
        summarize_pnr(pnr_json, pnr_log)
        print(f"[report] Bitstream: {fs_out} ({fs_out.stat().st_size // 1024} KiB)")
        return 0

    # 1. SpinalHDL regen (optional)
    if not args.skip_compile and not args.skip_synth and not args.skip_pnr:
        mill = find_mill_bat()
        rc, _ = run_step([str(mill), "-i", "ddr3.runMain", "ddr3.Ddr3Gen"], REPO, "mill_gen")
        if rc != 0:
            return rc

    # 2. Yosys synthesis
    if not args.skip_synth and not args.skip_pnr:
        if not cfg["yosys_bin"].exists():
            raise SystemExit(f"[yosys] binary not found: {cfg['yosys_bin']}")
        for f in [top_v, *extra_vs, cst_path]:
            if not f.exists():
                raise SystemExit(f"[stage] missing file: {f}")

        ys_lines = []
        if cfg["yosys_lib"] is not None:
            if not cfg["yosys_lib"].exists():
                raise SystemExit(f"[yosys] --yosys-lib not found: {cfg['yosys_lib']}")
            ys_lines.append(f"read_verilog -lib {cfg['yosys_lib'].as_posix()}")
        ys_lines.append("read_verilog -specify -DTIMING=1 -lib +/gowin/cells_sim.v")
        if cfg["yosys_lib"] is None:
            ys_lines.append("read_verilog -specify -DTIMING=1 -lib +/gowin/cells_xtra_gw2a.v")
        v_list = " ".join(p.as_posix() for p in [top_v, *extra_vs])
        ys_lines.append(f"read_verilog {v_list}")
        ys_lines.append(f"hierarchy -check -top {top}")
        ys_lines.append("proc")
        # Preserve explicit `(* keep = 1 *)` registers across submodules in opt_merge/opt_dff.
        ys_lines.append("setattr -set keep 1 */w:* */a:keep=1 %i %ci")
        ys_lines.append(f"synth_gowin -top {top} -family gw2a -run coarse: -json {synth_json.as_posix()}")
        synth_ys.write_text("\n".join(ys_lines) + "\n", encoding="utf-8")

        rc, out = run_step(
            [str(cfg["yosys_bin"]), "-q", "-s", str(synth_ys)],
            REPO,
            "yosys",
            env=win_env,
            log_path=synth_log,
            echo=False,
        )
        if rc != 0:
            print(out[-2000:], file=sys.stderr)
            raise SystemExit(f"[yosys] FAILED rc={rc} (log: {synth_log})")
        print(f"[yosys] OK -> {synth_json.name} ({synth_json.stat().st_size // 1024} KiB)")

    # 3. nextpnr-himbaechel Place & Route
    if not args.skip_pnr:
        if not synth_json.exists():
            raise SystemExit(f"[nextpnr] missing synth JSON: {synth_json}")
        if pnr_json.exists():
            pnr_json.unlink()

        seeds = [s.strip() for s in args.seeds.split(",") if s.strip()]
        default_sdc = REPO / "src" / "ddr3_nextpnr.sdc"
        sdc_path = args.sdc if args.sdc else (default_sdc if default_sdc.exists() else None)
        timing_flags = (
            ["--sdc", to_wsl_path(sdc_path) if cfg["nextpnr_mode"] == "wsl" else str(sdc_path), "--ignore-rel-clk"]
            if sdc_path is not None
            else ["--freq", str(args.freq)]
        )
        if not args.no_tmg_ripup:
            timing_flags.append("--tmg-ripup")
        timing_flags.extend(["--placer-heap-timingweight", str(args.timing_weight)])
        timing_flags.extend(["--placer-heap-critexp", str(args.critexp)])
        if not args.no_timing_allow_fail:
            timing_flags.append("--timing-allow-fail")

        passed_seed = None
        for seed in seeds:
            if cfg["nextpnr_mode"] == "wsl":
                np_args = [
                    cfg["nextpnr_bin"],
                    "--device", args.device,
                    "--vopt", f"family={args.family}",
                    "--vopt", "allow-unconstrained",
                    "--vopt", f"cst={to_wsl_path(cst_path)}",
                    *timing_flags,
                    "--router", args.router,
                    "--seed", seed,
                    "--json", to_wsl_path(synth_json),
                    "--write", to_wsl_path(pnr_json),
                ]
                wsl_prefix = ["wsl", "-d", cfg["wsl_distro"]] if cfg["wsl_distro"] else ["wsl"]
                if cfg["nextpnr_bin"].startswith("~/"):
                    rel_bin = cfg["nextpnr_bin"][2:]
                    quoted_args = " ".join(shlex.quote(a) for a in np_args[1:])
                    cmd = [*wsl_prefix, "-e", "bash", "-c", f'exec "$HOME/{rel_bin}" {quoted_args}']
                else:
                    cmd = [*wsl_prefix, "-e", *np_args]
            else:
                cmd = [
                    cfg["nextpnr_bin"],
                    "--device", args.device,
                    "--vopt", f"family={args.family}",
                    "--vopt", "allow-unconstrained",
                    "--vopt", f"cst={cst_path}",
                    *timing_flags,
                    "--router", args.router,
                    "--seed", seed,
                    "--json", str(synth_json),
                    "--write", str(pnr_json),
                ]
            seed_log = work / f"{top}_nextpnr_seed{seed}.log"
            print(f"[nextpnr] running seed={seed} ({' '.join(timing_flags)})...", flush=True)
            rc, out = run_step(cmd, REPO, "nextpnr", log_path=seed_log, echo=False)
            if rc == 0 and pnr_json.exists():
                pnr_log.write_text(out, encoding="utf-8")
                passed_seed = seed
                print(f"[nextpnr] PASS with seed {seed} (log: {pnr_log.name})")
                break
            err_tail = "\n".join(out.splitlines()[-10:])
            print(f"[nextpnr] seed {seed} failed (rc={rc}):\n{err_tail}", flush=True)

        if passed_seed is None:
            raise SystemExit(f"[nextpnr] FAILED on all seeds {seeds}")

    # 4. Apicula gowin_pack
    if not pnr_json.exists():
        raise SystemExit(f"[pack] missing PnR JSON: {pnr_json}")
    pack_flags = ["-d", args.family, "--mspi_as_gpio", "-o", str(fs_out), str(pnr_json)]
    if cfg["apicula_py"] is not None:
        if not cfg["apicula_py"].exists():
            raise SystemExit(f"[pack] Apicula Python not found: {cfg['apicula_py']}")
        pack_cmd = [str(cfg["apicula_py"]), "-m", "apycula.gowin_pack", *pack_flags]
    elif cfg["gowin_pack_exe"].exists():
        pack_cmd = [str(cfg["gowin_pack_exe"]), *pack_flags]
    else:
        raise SystemExit("[pack] neither Apicula python nor gowin_pack.exe found")

    rc, out = run_step(pack_cmd, REPO, "gowin_pack", env=win_env, echo=False)
    if rc != 0 or not fs_out.exists():
        print(out[-2000:], file=sys.stderr)
        raise SystemExit(f"[gowin_pack] FAILED rc={rc}")

    summarize_pnr(pnr_json, pnr_log)
    print(f"[report] Bitstream ready: {fs_out} ({fs_out.stat().st_size // 1024} KiB)")

    # 5. Optional SRAM flash + UART capture via fpga_run.py
    if args.flash:
        flash_cmd = [
            sys.executable, str(REPO / "fpga_run.py"),
            "--fs", str(fs_out),
            "--port", args.port,
            "--timeout", str(args.timeout),
            "--pass-target", str(args.pass_target),
        ]
        if args.no_fail_fast:
            flash_cmd.append("--no-fail-fast")
        rc, _ = run_step(flash_cmd, REPO, "fpga_run")
        return rc

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
