package ddr3

import org.scalatest.funsuite.AnyFunSuite
import spinal.core._
import spinal.core.sim._

class Ddr3ControllerCoreTest extends AnyFunSuite {
  private def initAndCalibrate(dut: Ddr3ControllerCore): Unit = {
    dut.clockDomain.forkStimulus(period = 10) // 100 MHz pclk = 10ns period

    // Initial inputs
    dut.io.req.valid #= false
    dut.io.phy.dlllock #= false
    dut.io.phy.rst_lock_n #= false
    dut.io.phy.rburst #= 0
    dut.io.phy.dq_raw #= 0
    for (i <- 0 until 8) {
      dut.io.phy.dq_in(i) #= 0
    }

    dut.clockDomain.waitSampling(5)

    // Lock DLL
    dut.io.phy.dlllock #= true
    dut.io.phy.rst_lock_n #= true

    println("[SIM] DLL locked, waiting for init sequence...")

    val simCalibration = fork {
      var wlTimer = 0
      while (!dut.io.init_done.toBoolean) {
        if (dut.io.phy.dqs_out.toBigInt == 0xAA || dut.io.phy.dqs_out.toBigInt == 0x55) {
          wlTimer = 12
        }
        if (wlTimer > 0) {
          dut.io.phy.dq_raw #= (1 | (1 << 8))
          wlTimer -= 1
        } else {
          dut.io.phy.dq_raw #= 0
        }

        if (dut.io.phy.dqs_read.toBigInt == 0x0F) {
          dut.io.phy.rburst #= 3
        } else {
          dut.io.phy.rburst #= 0
        }

        dut.clockDomain.waitSampling()
      }
      println("[SIM] Calibration complete! init_done asserted.")
    }

    // Wait until init_done is asserted (with timeout). Full calib is
    // long: 256-step WL eye sweep + nested-K read sweep (~65 mags x 8
    // K-groups x 4 pos x 2 sides x ~13 pclk) + training/poison writes.
    // Budget covers the anchor-base scan worst case (8 extra survey grids).
    dut.clockDomain.waitSamplingWhere(200000)(dut.io.init_done.toBoolean)
    assert(dut.io.init_done.toBoolean, "DDR3 controller failed to initialize")
    assert(dut.io.write_level_done.toBoolean, "Write leveling failed")
    assert(dut.io.read_calib_done.toBoolean, "Read calibration failed")
  }

  test("DDR3 Controller Initialization, Write and Read BL8") {
    val simConfig = if (sys.env.contains("SIM_WAVE")) SimConfig.withFstWave else SimConfig
    simConfig.compile(new Ddr3ControllerCore(Ddr3Config(isSimulation = true))).doSim { dut =>
      initAndCalibrate(dut)

      println(s"[SIM] Calibration results: wstep=0x${dut.io.wstep.toBigInt.toString(16)}, rclkpos=${dut.io.rclkpos.toBigInt}, rclksel=${dut.io.rclksel.toBigInt}")

      dut.clockDomain.waitSampling(5)

      // -------------------------------------------------------------
      // TEST 1: Write 128-bit BL8 burst
      // -------------------------------------------------------------
      println("[SIM] Issuing 128-bit write request...")
      dut.io.req.valid #= true
      dut.io.req.write #= true
      dut.io.req.addr #= 0x1000
      val testWData = BigInt("FEDCBA9876543210FEDCBA9876543210", 16)
      dut.io.req.wdata #= testWData
      dut.io.req.wstrb #= 0xFFFF

      dut.clockDomain.waitSamplingWhere(dut.io.req.ready.toBoolean)
      dut.clockDomain.waitSampling()
      dut.io.req.valid #= false

      // Wait for write to complete and return to IDLE
      dut.clockDomain.waitSamplingWhere(50)(dut.io.req.ready.toBoolean)
      println("[SIM] Write completed successfully.")

      dut.clockDomain.waitSampling(5)

      // -------------------------------------------------------------
      // TEST 2: Read 128-bit BL8 burst
      // -------------------------------------------------------------
      println("[SIM] Issuing 128-bit read request...")
      dut.io.req.valid #= true
      dut.io.req.write #= false
      dut.io.req.addr #= 0x1000

      dut.clockDomain.waitSamplingWhere(dut.io.req.ready.toBoolean)
      dut.clockDomain.waitSampling()
      dut.io.req.valid #= false

      // Feed read data on dq_in
      dut.io.phy.dq_in(0) #= 0x1111
      dut.io.phy.dq_in(1) #= 0x2222
      dut.io.phy.dq_in(2) #= 0x3333
      dut.io.phy.dq_in(3) #= 0x4444
      dut.io.phy.dq_in(4) #= 0x5555
      dut.io.phy.dq_in(5) #= 0x6666
      dut.io.phy.dq_in(6) #= 0x7777
      dut.io.phy.dq_in(7) #= 0x8888

      dut.clockDomain.waitSamplingWhere(50)(dut.io.rsp.valid.toBoolean)
      assert(dut.io.rsp.valid.toBoolean, "Read response timeout")

      val expectedRData = (BigInt(0x8888) << 112) |
                          (BigInt(0x7777) << 96) |
                          (BigInt(0x6666) << 80) |
                          (BigInt(0x5555) << 64) |
                          (BigInt(0x4444) << 48) |
                          (BigInt(0x3333) << 32) |
                          (BigInt(0x2222) << 16) |
                          BigInt(0x1111)

      val actualRData = dut.io.rsp.rdata.toBigInt
      println(s"[SIM] Read response received: 0x${actualRData.toString(16)}")
      assert(actualRData == expectedRData, s"Mismatch: expected 0x${expectedRData.toString(16)}, got 0x${actualRData.toString(16)}")

      // Wait until controller is back to IDLE
      dut.clockDomain.waitSamplingWhere(20)(dut.io.req.ready.toBoolean)
      println("[SIM] Read completed successfully.")

      dut.clockDomain.waitSampling(10)
      println("[SIM] All tests passed!")
    }
  }

  test("Pre-READ DQS clamp pulls DQS low for 1 pclk before READ window on idle/miss/hit") {
    SimConfig.compile(new Ddr3ControllerCore(Ddr3Config(isSimulation = true))).doSim { dut =>
      initAndCalibrate(dut)

      def runReadAndVerifyClamp(label: String, addr: Int): Unit = {
        for (i <- 0 until 8) {
          dut.io.phy.dq_in(i) #= ((addr + i) & 0xFFFF)
        }
        dut.io.req.valid #= true
        dut.io.req.write #= false
        dut.io.req.addr #= addr
        dut.clockDomain.waitSamplingWhere(dut.io.req.ready.toBoolean)
        dut.clockDomain.waitSampling()
        dut.io.req.valid #= false

        val trace = scala.collection.mutable.ArrayBuffer[(BigInt, BigInt, BigInt)]()
        var timeout = 60
        while (!dut.io.rsp.valid.toBoolean && timeout > 0) {
          trace += ((dut.io.phy.dqs_oen.toBigInt, dut.io.phy.dqs_out.toBigInt, dut.io.phy.dqs_read.toBigInt))
          dut.clockDomain.waitSampling()
          timeout -= 1
        }
        assert(dut.io.rsp.valid.toBoolean, s"[$label] Read response timeout")

        val clampIdxs = trace.zipWithIndex.collect { case ((oen, _, _), idx) if oen != 0xF => idx }
        assert(clampIdxs.length == 1, s"[$label] Expected exactly 1 pre-READ DQS clamp cycle, got $clampIdxs (trace=$trace)")
        val cIdx = clampIdxs.head
        val (cOen, cOut, cRd) = trace(cIdx)
        assert(cOen == 0 && cOut == 0, s"[$label] Expected dqs_oen=0 and dqs_out=0 during clamp, got oen=$cOen out=$cOut")
        assert(cRd == 0, s"[$label] Clamp cycle must occur while dqs_read == 0, got dqs_read=$cRd")
        val firstRdIdx = trace.indexWhere(_._3 != 0)
        assert(firstRdIdx > cIdx, s"[$label] Clamp at idx=$cIdx must precede first dqs_read at idx=$firstRdIdx")

        dut.clockDomain.waitSamplingWhere(20)(dut.io.req.ready.toBoolean)
      }

      // 1. During refresh-idle (250 cycles > refreshPeriod=200), verify periodic REFRESH clamps DQS low
      // for 2 consecutive cycles, then after idle verify pre-READ clamp on IDLE -> ACT -> READ
      var refreshClamps = 0
      var consec = 0
      for (_ <- 0 until 250) {
        val oen = dut.io.phy.dqs_oen.toBigInt
        val out = dut.io.phy.dqs_out.toBigInt
        val rd  = dut.io.phy.dqs_read.toBigInt
        assert(rd == 0, s"[idle-refresh] dqs_read must stay 0 during idle, got $rd")
        if (oen == 0) {
          assert(out == 0, s"[idle-refresh] dqs_out must be 0 during clamp, got $out")
          consec += 1
        } else {
          assert(oen == 0xF, s"[idle-refresh] unexpected partial dqs_oen=$oen")
          if (consec == 2) refreshClamps += 1
          else assert(consec == 0, s"[idle-refresh] expected 2-cycle clamp, got $consec")
          consec = 0
        }
        dut.clockDomain.waitSampling()
      }
      assert(refreshClamps >= 1, s"[idle-refresh] expected >= 1 REFRESH DQS clamp window, got $refreshClamps")
      runReadAndVerifyClamp("idle-row-closed", 0x1000)

      // 2. Open row via WRITE on 0x1000, then READ different row 0x10000 (PRECHARGE -> ACT -> READ)
      dut.io.req.valid #= true
      dut.io.req.write #= true
      dut.io.req.addr #= 0x1000
      dut.io.req.wdata #= BigInt("0123456789ABCDEF0123456789ABCDEF", 16)
      dut.io.req.wstrb #= 0xFFFF
      dut.clockDomain.waitSamplingWhere(dut.io.req.ready.toBoolean)
      dut.clockDomain.waitSampling()
      dut.io.req.valid #= false
      dut.clockDomain.waitSamplingWhere(50)(dut.io.req.ready.toBoolean)
      runReadAndVerifyClamp("row-miss-precharge", 0x10000)

      // 3. Same open row hit immediately after (IDLE -> READ row hit)
      runReadAndVerifyClamp("row-hit", 0x10001)
    }
  }
}
