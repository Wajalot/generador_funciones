package es.ibarra.ibgenp

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.IOException
import java.net.InetAddress
import java.net.ServerSocket
import java.net.SocketTimeoutException
import kotlin.concurrent.thread

/** A fake generator on the PC: answers each line with what [reply] says (null: stay silent). */
private class FakeGenerator(private val reply: (String) -> String?) {
    val server = ServerSocket(0, 1, InetAddress.getLoopbackAddress())
    val port: Int get() = server.localPort
    val received = mutableListOf<String>()

    init {
        thread(isDaemon = true) {
            runCatching {
                server.accept().use { s ->
                    val r = s.getInputStream().bufferedReader()
                    val w = s.getOutputStream()
                    while (true) {
                        val line = r.readLine() ?: break
                        synchronized(received) { received += line }
                        val answer = reply(line) ?: continue
                        if (answer == CLOSE) break
                        w.write("$answer\n".toByteArray())
                        w.flush()
                    }
                }
            }
        }
    }

    fun close() = server.close()

    companion object {
        const val CLOSE = "<close>"
    }
}

class LineClientTest {
    private val fakes = mutableListOf<FakeGenerator>()
    private val client = LineClient(replyTimeoutMs = 500)

    private fun fake(reply: (String) -> String?) = FakeGenerator(reply).also { fakes += it }

    @After
    fun tearDown() {
        client.close()
        fakes.forEach { it.close() }
    }

    private val generator: (String) -> String? = { line ->
        when (line) {
            "PING" -> "PONG"
            "STATUS" -> "STATUS FREQ=7.5000 DUTY=50.000 RUNNING=0 BITS=20 BURST=0 PULSES=0 MODE=STOPPED REQUESTED=0"
            "SILENCE" -> null
            "BYE" -> FakeGenerator.CLOSE
            else -> "ERR UNKNOWN $line"
        }
    }

    @Test
    fun connectsAndAsks() {
        val g = fake(generator)
        client.connect("127.0.0.1", g.port)
        assertTrue(client.isOpen)
        assertEquals(OutputMode.STOPPED, parseStatus(client.request("STATUS")).mode)
        assertEquals("ERR UNKNOWN NOPE", client.request("NOPE"))
        assertEquals(listOf("PING", "STATUS", "NOPE"), synchronized(g.received) { g.received.toList() })
    }

    @Test
    fun theFifthClientIsTold() {
        val g = fake { "ERR FULL" }
        try {
            client.connect("127.0.0.1", g.port)
            fail("ERR FULL had to be an error")
        } catch (e: GeneratorFullException) {
            assertFalse(client.isOpen)
        }
    }

    @Test(expected = ProtocolException::class)
    fun somethingThatIsNotTheGenerator() {
        val g = fake { "HELLO" }
        client.connect("127.0.0.1", g.port)
    }

    @Test
    fun aLateReplyClosesTheConnection() {
        // Otherwise the late reply would be taken as the next command's.
        val g = fake(generator)
        client.connect("127.0.0.1", g.port)
        try {
            client.request("SILENCE")
            fail("it had to time out")
        } catch (e: SocketTimeoutException) {
            assertFalse(client.isOpen)
        }
        try {
            client.request("STATUS")
            fail("the connection had to be closed")
        } catch (e: IOException) {
            // expected
        }
    }

    @Test
    fun theGeneratorClosing() {
        val g = fake(generator)
        client.connect("127.0.0.1", g.port)
        try {
            client.request("BYE")
            fail("it had to notice the close")
        } catch (e: IOException) {
            assertFalse(client.isOpen)
        }
    }

    @Test
    fun closeCutsARequestThatWaits() {
        val g = fake(generator)
        val slow = LineClient(replyTimeoutMs = 10_000)
        slow.connect("127.0.0.1", g.port)
        var failed: Exception? = null
        val t = thread { failed = runCatching { slow.request("SILENCE") }.exceptionOrNull() as Exception? }
        Thread.sleep(200)
        val started = System.nanoTime()
        slow.close()
        t.join(2000)
        assertFalse(t.isAlive)
        assertTrue(failed is IOException)
        assertTrue((System.nanoTime() - started) / 1_000_000 < 2000)
    }

    @Test(expected = IOException::class)
    fun nobodyListening() {
        val g = fake(generator)
        val port = g.port
        g.close()
        client.connect("127.0.0.1", port)
    }
}
