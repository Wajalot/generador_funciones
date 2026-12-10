package es.ibarra.ibgenp

import java.io.BufferedReader
import java.io.Closeable
import java.io.IOException
import java.io.InputStreamReader
import java.io.OutputStream
import java.net.InetSocketAddress
import java.net.Socket

/**
 * One TCP connection to the generator: a line out, a line back. Blocking
 * (call it off the main thread) and plain Java, so it is tested on the PC.
 *
 * Any failure, a timeout included, closes the connection: a late reply
 * would otherwise be taken as the reply to the next command.
 *
 * [openSocket] makes the unconnected socket for a host; on the phone it binds
 * it to the WiFi when the generator is on the WiFi's own subnet (see
 * NetworkPicker).
 */
class LineClient(
    private val openSocket: (host: String) -> Socket = { Socket() },
    private val connectTimeoutMs: Int = 3000,
    private val replyTimeoutMs: Int = 2000,
) : Closeable {
    @Volatile private var socket: Socket? = null
    private var reader: BufferedReader? = null
    private var writer: OutputStream? = null

    val isOpen: Boolean get() = socket?.isClosed == false

    /** Opens the connection and checks that a generator answers (PING). */
    @Synchronized
    fun connect(host: String, port: Int) {
        close()
        val s = openSocket(host)
        // Kept before connecting, so that close() can also cut a connect that waits.
        socket = s
        try {
            s.tcpNoDelay = true
            s.connect(InetSocketAddress(host, port), connectTimeoutMs)
            s.soTimeout = replyTimeoutMs
            reader = BufferedReader(InputStreamReader(s.getInputStream(), Charsets.UTF_8))
            writer = s.getOutputStream()
        } catch (e: IOException) {
            close()
            throw e
        }
        // The generator takes four clients; the fifth gets ERR FULL and is closed.
        val reply = request(Commands.PING)
        if (reply != "PONG") {
            close()
            if (parseError(reply)?.code == "FULL") throw GeneratorFullException()
            throw ProtocolException("No contesta como el generador: $reply")
        }
    }

    /** Sends [command] and returns its reply line, without the line end. */
    @Synchronized
    fun request(command: String): String {
        val w = writer ?: throw IOException("Sin conexión")
        val r = reader ?: throw IOException("Sin conexión")
        try {
            w.write("$command\n".toByteArray(Charsets.UTF_8))
            w.flush()
            return r.readLine() ?: throw IOException("El generador cerró la conexión")
        } catch (e: IOException) {
            close()
            throw e
        }
    }

    /** Not synchronized on purpose: it can cut a request that is waiting. */
    override fun close() {
        val s = socket
        socket = null
        runCatching { s?.close() }
    }
}

class GeneratorFullException : IOException("El generador ya tiene 4 conexiones abiertas")
