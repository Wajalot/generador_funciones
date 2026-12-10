package es.ibarra.ibgenp

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

// The same cases as firmware/test/test_status_view: the phone has to show the
// numbers exactly as the board's screen does.
class FormatTest {
    @Test
    fun groupsThousandsWithPoints() {
        assertEquals("0", formatGrouped(0))
        assertEquals("999", formatGrouped(999))
        assertEquals("1.000", formatGrouped(1000))
        assertEquals("30.001", formatGrouped(30001))
        assertEquals("1.000.000", formatGrouped(1_000_000))
        assertEquals("4.294.967.295", formatGrouped(4_294_967_295))
        assertEquals("9.223.372.036.854.775.807", formatGrouped(Long.MAX_VALUE))
    }

    @Test
    fun frequencyHasSixSignificantDigitsAsOnTheBoard() {
        assertEquals("0,10000 Hz", formatFrequency(0.1))
        assertEquals("0,75000 Hz", formatFrequency(0.75))
        assertEquals("7,50000 Hz", formatFrequency(7.5))
        assertEquals("37,5004 Hz", formatFrequency(37.5004))
        assertEquals("225,002 Hz", formatFrequency(225.0023))
        assertEquals("1,00000 kHz", formatFrequency(1000.0))
        assertEquals("1,79986 kHz", formatFrequency(1799.856))
        assertEquals("33,3333 kHz", formatFrequency(33333.3333))
        assertEquals("40,0000 kHz", formatFrequency(40000.0))
        assertEquals("512,000 kHz", formatFrequency(512000.0))
        assertEquals("4,00000 MHz", formatFrequency(4e6))
    }

    @Test
    fun frequencyRoundingCarriesIntoTheNextSizeOrUnit() {
        assertEquals("10,0000 Hz", formatFrequency(9.999996))
        assertEquals("100,000 Hz", formatFrequency(99.99996))
        assertEquals("1,00000 kHz", formatFrequency(999.9996))
        assertEquals("1,00000 MHz", formatFrequency(999999.6))
    }

    @Test
    fun frequencyWithoutAValue() {
        assertEquals("0 Hz", formatFrequency(0.0))
        assertEquals("0 Hz", formatFrequency(-5.0))
        assertEquals("0 Hz", formatFrequency(Double.NaN))
    }

    @Test
    fun percentHasTwoDecimals() {
        assertEquals("50,00 %", formatPercent(50.0))
        assertEquals("33,30 %", formatPercent(33.3))
        assertEquals("0,00 %", formatPercent(0.0))
        assertEquals("100,00 %", formatPercent(100.0))
    }

    @Test
    fun inputValuesDropTrailingZeros() {
        assertEquals("7,5", formatInput(7.5))
        assertEquals("450", formatInput(450.0))
        assertEquals("0,1", formatInput(0.1))
        assertEquals("33,3333", formatInput(33.33333))
    }

    @Test
    fun durations() {
        assertEquals("6 s", formatDuration(6.0))
        assertEquals("0,5 s", formatDuration(0.5))
        assertEquals("1 min 0 s", formatDuration(60.0))
        assertEquals("1 min 30 s", formatDuration(90.0))
        assertEquals("2 h 0 min", formatDuration(7200.0))
        assertEquals("-", formatDuration(Double.POSITIVE_INFINITY))
    }

    @Test
    fun numbersTypedWithCommaOrPoint() {
        assertEquals(7.5, parseNumberEs("7,5")!!, 0.0)
        assertEquals(7.5, parseNumberEs("7.5")!!, 0.0)
        assertEquals(7.5, parseNumberEs(" 7,5 ")!!, 0.0)
        assertEquals(1000.0, parseNumberEs("1000")!!, 0.0)
        assertEquals(1234.5, parseNumberEs("1.234,5")!!, 0.0)
        assertNull(parseNumberEs(""))
        assertNull(parseNumberEs("abc"))
        assertNull(parseNumberEs("1.2.3"))
        assertNull(parseNumberEs("NaN"))
        assertNull(parseNumberEs("Infinity"))
        assertNull(parseNumberEs("0x10"))
    }

    @Test
    fun wholeNumbersMayGroupThousands() {
        assertEquals(450L, parseCountEs("450"))
        assertEquals(1_000_000L, parseCountEs("1.000.000"))
        assertNull(parseCountEs("4,5"))
        assertNull(parseCountEs("-3"))
        assertNull(parseCountEs(""))
        assertNull(parseCountEs("99999999999999999999"))
    }
}
