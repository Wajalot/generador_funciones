package es.ibarra.ibgenp

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ProtocolTest {
    @Test
    fun commandsUseADecimalPoint() {
        assertEquals("FREQ 7.5000", Commands.frequency(7.5))
        assertEquals("FREQ 0.1000", Commands.frequency(0.1))
        assertEquals("DUTY 33.3000", Commands.duty(33.3))
        assertEquals("BURST 450", Commands.burst(450))
        assertEquals("BURST 4294967295", Commands.burst(MAX_BURST_PULSES))
    }

    @Test
    fun statusOfTheCurrentFirmware() {
        val s = parseStatus(
            "STATUS FREQ=1000.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=0 PULSES=0 MODE=CONTINUOUS REQUESTED=0"
        )
        assertEquals(1000.0, s.frequencyHz, 0.0)
        assertEquals(50.0, s.dutyPercent, 0.0)
        assertEquals(OutputMode.CONTINUOUS, s.mode)
    }

    @Test
    fun aBurstDuringItsLastPulseIsStillABurst() {
        // BURST is already 0 while the last pulse is out: MODE says the truth.
        val s = parseStatus("STATUS FREQ=0.1000 DUTY=50.000 RUNNING=1 BITS=20 BURST=0 PULSES=1 MODE=BURST REQUESTED=1")
        assertEquals(OutputMode.BURST, s.mode)
        assertEquals(1L, s.burstEmitted)
        assertEquals(1L, s.burstRequested)
    }

    @Test
    fun burstProgress() {
        val s = parseStatus(
            "STATUS FREQ=75.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=216 PULSES=234 MODE=BURST REQUESTED=450"
        )
        assertEquals(OutputMode.BURST, s.mode)
        assertEquals(234L, s.burstEmitted)
        assertEquals(450L, s.burstRequested)
    }

    @Test
    fun statusOfAnOlderFirmwareWithoutModeOrRequested() {
        val burst = parseStatus("STATUS FREQ=75.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=216 PULSES=234")
        assertEquals(OutputMode.BURST, burst.mode)
        assertEquals(450L, burst.burstRequested)
        val running = parseStatus("STATUS FREQ=75.0000 DUTY=50.000 RUNNING=1 BITS=16 BURST=0 PULSES=0")
        assertEquals(OutputMode.CONTINUOUS, running.mode)
        val stopped = parseStatus("STATUS FREQ=75.0000 DUTY=50.000 RUNNING=0 BITS=16 BURST=0 PULSES=450")
        assertEquals(OutputMode.STOPPED, stopped.mode)
    }

    @Test
    fun fieldsAddedLaterAreIgnored() {
        val s = parseStatus(
            "STATUS FREQ=10.0000 DUTY=20.000 RUNNING=0 BITS=18 BURST=0 PULSES=0 MODE=STOPPED REQUESTED=0 NEW=7"
        )
        assertEquals(OutputMode.STOPPED, s.mode)
    }

    @Test(expected = ProtocolException::class)
    fun aReplyThatIsNotStatusIsRejected() {
        parseStatus("ERR BUSY STATUS")
    }

    @Test(expected = ProtocolException::class)
    fun aStatusWithoutFrequencyIsRejected() {
        parseStatus("STATUS DUTY=50.000 RUNNING=0 BITS=16 BURST=0 PULSES=0")
    }

    @Test
    fun countWithSignal() {
        val c = parseCount("COUNT TOTAL=12345678 FREQ=998.52 DUTY=50.000 LEVEL=1")
        assertEquals(12_345_678L, c.total)
        assertEquals(998.52, c.frequencyHz!!, 0.0)
        assertEquals(50.0, c.dutyPercent!!, 0.0)
        assertTrue(c.levelHigh)
    }

    @Test
    fun countWithoutSignalOrWithoutDuty() {
        val none = parseCount("COUNT TOTAL=0 FREQ=0 DUTY=- LEVEL=0")
        assertNull(none.frequencyHz)
        assertNull(none.dutyPercent)
        assertFalse(none.levelHigh)
        val fast = parseCount("COUNT TOTAL=5 FREQ=40000.002 DUTY=- LEVEL=1")
        assertEquals(40000.002, fast.frequencyHz!!, 0.0)
        assertNull(fast.dutyPercent)
    }

    @Test
    fun errors() {
        assertEquals(ErrorReply("BUSY", "FREQ"), parseError("ERR BUSY FREQ"))
        assertEquals(ErrorReply("BADARGS", "WIFI PASS"), parseError("ERR BADARGS WIFI PASS"))
        assertEquals(ErrorReply("FULL", ""), parseError("ERR FULL"))
        assertEquals(ErrorReply("TOOLONG", ""), parseError("ERR TOOLONG"))
        assertNull(parseError("OK FREQ 7.5000"))
        assertNull(parseError("ERRATIC"))
    }
}
