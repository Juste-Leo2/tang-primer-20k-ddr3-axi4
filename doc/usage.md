# Plug-and-Play Usage (`TangPrimer20kDdr3`)

Instantiate [`TangPrimer20kDdr3`](../ddr3/src/ddr3/board/TangPrimer20kDdr3.scala) to get the PLL (303.75 MHz CK / 75.94 MHz controller clock), Power-On-Reset, DDR3 controller, and a **32 / 64 (default) / 128-bit AXI4** slave port in one block:

```scala
// 1. Standard 64-bit AXI4 in controllerClockDomain (75.94 MHz)
val ddr3 = TangPrimer20kDdr3(dataWidth = 64)
ddr3.io.sys_clk    := io.sys_clk
ddr3.io.sys_resetn := io.sys_resetn
ddr3.io.pad        <> io.pad

val userLogic = new ClockingArea(ddr3.controllerClockDomain) {
  myAxiMaster <> ddr3.io.axi
}

// 2. Or supply your own clock domain for automatic Axi4CC clock-domain crossing
val ddr3Async = TangPrimer20kDdr3(
  dataWidth      = 64,                    // 32, 64, or 128
  axiClockDomain = Some(myUserClockDomain)
)
```

## AXI4 Integration Notes

- **Burst types:** supports INCR and FIXED bursts (not WRAP).
- **Transfer size:** expects AxSIZE matching the configured bus width; use WSTRB for partial/sub-word writes.
- **Outstanding queue:** queues up to `Ddr3Config.maxOutstanding` pending bursts (2, 4, 8 [default], or 16) in strict chronological order (RAW/WAR/WAW safe), and tracks a single open bank/row at a time.
- **Bus width options:** 32-bit (`--32`), 64-bit (default), and 128-bit (`--128`), all verified in Verilator (`ddr3.test`) and on physical Tang Primer 20K hardware (including byte-masked `DDR3_DM[1:0]` writes and optional 27 MHz async `Axi4CC`).
