package es.ibarra.ibgenp

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.ConnectException
import java.net.UnknownHostException

class TextsTest {
    @Test
    fun outputAsOnTheBoard() {
        val running = describeOutput(OutputStatus(1000.0, 50.0, OutputMode.CONTINUOUS, 0, 0))
        assertEquals(OutputTexts("En marcha", "1,00000 kHz", "Ciclo de trabajo 50,00 %"), running)
        val burst = describeOutput(OutputStatus(75.0, 50.0, OutputMode.BURST, 1234, 1_000_000))
        assertEquals("Ráfaga 1.234 de 1.000.000", burst.detail)
        assertEquals("Parada", describeOutput(OutputStatus(75.0, 50.0, OutputMode.STOPPED, 450, 450)).state)
    }

    @Test
    fun inputAsOnTheBoard() {
        val t = describeInput(CounterStatus(12_345_678, 998.52, 50.0, true))
        assertEquals("Entrada 998,520 Hz", t.frequency)
        assertEquals("Ciclo de trabajo 50,00 %", t.duty)
        assertEquals("Total 12.345.678 pulsos", t.total)
        assertEquals("Ciclo de trabajo: hasta 2 kHz", describeInput(CounterStatus(0, 40000.0, null, true)).duty)
        val none = describeInput(CounterStatus(1, null, null, false))
        assertEquals("Entrada: sin señal", none.frequency)
        assertEquals("", none.duty)
        assertEquals("Total 1 pulso", none.total)
        assertEquals("Total 0 pulsos", describeInput(CounterStatus(0, null, null, false)).total)
    }

    @Test
    fun errorsInPlainWords() {
        assertTrue(explainError(ErrorReply("BUSY", "FREQ")).contains("párala"))
        assertTrue(explainError(ErrorReply("BADARGS", "BURST")).contains("entre 0 y 100 %"))
        assertTrue(explainError(ErrorReply("FULL", "")).contains("4 conexiones"))
        assertEquals("El generador contestó: ERR TOOLONG", explainError(ErrorReply("TOOLONG", "")))
    }

    @Test
    fun linkFailuresSayWhatToCheck() {
        val refused = ConnectException("refused")
        assertTrue(explainLinkFailure(refused, Target.LAB, LAB_HOST).contains("WiFi del laboratorio"))
        assertTrue(explainLinkFailure(refused, Target.FALLBACK, FALLBACK_HOST).contains(FALLBACK_SSID))
        assertTrue(explainLinkFailure(GeneratorFullException(), Target.LAB, LAB_HOST).contains("4 conexiones"))
        assertTrue(explainLinkFailure(UnknownHostException(), Target.OTHER, "generador").contains("IP"))
        assertTrue(explainLinkFailure(refused, Target.OTHER, "").contains("Escribe la dirección"))
    }

    @Test
    fun hosts() {
        assertEquals("10.50.0.11", hostFor(Target.LAB, "x"))
        assertEquals("192.168.4.1", hostFor(Target.FALLBACK, "x"))
        assertEquals("10.50.0.99", hostFor(Target.OTHER, " 10.50.0.99 "))
    }
}
