package es.ibarra.ibgenp

import android.app.Application
import android.content.Context
import android.util.Log
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import java.io.IOException

private const val TAG = "iBGenP"
private const val POLL_MS = 500L    // STATUS and COUNT, twice a second
private const val RETRY_MS = 3000L  // a new try after a failed connection

private const val PREFS = "ibgenp"
private const val KEY_TARGET = "target"
private const val KEY_OTHER_HOST = "other_host"
private const val KEY_PROFILES = "profiles"

sealed interface Link {
    /** The app is in the background: no connection, to leave the slot free. */
    data object Idle : Link
    data class Connecting(val host: String) : Link
    data class Connected(val host: String) : Link
    data class Failed(val host: String, val reason: String) : Link
}

data class UiState(
    val link: Link = Link.Idle,
    val output: OutputStatus? = null,
    val counter: CounterStatus? = null,
    val target: Target = Target.LAB,
    val otherHost: String = "",
    val profiles: List<Profile> = BUILT_IN_PROFILES,
) {
    val connected: Boolean get() = link is Link.Connected
}

class GeneratorViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    private val picker = NetworkPicker(app)
    private val client = LineClient(picker::openSocket)

    // Every profile of the user, the marks of the deleted ones included.
    private var entries = ProfileCodec.decode(prefs.getString(KEY_PROFILES, null))

    // The board's revision of the profiles already shared; null: share again.
    @Volatile private var syncedRev: Long? = null
    private var toldFull = false

    private val _state = MutableStateFlow(
        UiState(
            target = runCatching { Target.valueOf(prefs.getString(KEY_TARGET, null) ?: "") }
                .getOrDefault(Target.LAB),
            otherHost = prefs.getString(KEY_OTHER_HOST, "") ?: "",
            profiles = BUILT_IN_PROFILES + visibleProfiles(entries),
        )
    )
    val state: StateFlow<UiState> = _state

    private val _messages = MutableSharedFlow<String>(extraBufferCapacity = 8)
    /** One-off notices for the person: errors and things refused. */
    val messages: SharedFlow<String> = _messages

    private var loop: Job? = null
    private val wake = Channel<Unit>(Channel.CONFLATED)

    /** The app is on screen: connect and keep the state fresh. */
    fun resume() {
        if (loop?.isActive == true) return
        picker.start()
        loop = viewModelScope.launch(Dispatchers.IO) { run() }
    }

    /** The app went to the background: let the connection go. */
    fun pause() {
        loop?.cancel()
        loop = null
        client.close()
        picker.stop()
        _state.update { it.copy(link = Link.Idle) }
    }

    fun notify(text: String) {
        _messages.tryEmit(text)
    }

    private suspend fun run() {
        // One failed poll (a WiFi hiccup) reconnects at once and keeps the
        // values on screen; only a second failure in a row shows the error.
        var retryAtOnce = true
        try {
            while (true) {
                val s = _state.value
                val host = hostFor(s.target, s.otherHost)
                if (!client.isOpen) {
                    _state.update { it.copy(link = Link.Connecting(host)) }
                    try {
                        if (host.isEmpty()) throw IOException("sin dirección")
                        client.connect(host, GENERATOR_PORT)
                        syncedRev = null
                        currentCoroutineContext().ensureActive()
                        _state.update { it.copy(link = Link.Connected(host)) }
                    } catch (e: Exception) {
                        if (e is CancellationException) throw e
                        currentCoroutineContext().ensureActive()
                        Log.w(TAG, "connect to $host failed", e)
                        fail(host, explainLinkFailure(e, s.target, host))
                        pauseOrWake(RETRY_MS)
                        continue
                    }
                }
                try {
                    val output = parseStatus(client.request(Commands.STATUS))
                    val counter = parseCount(client.request(Commands.COUNT))
                    currentCoroutineContext().ensureActive()
                    _state.update { it.copy(output = output, counter = counter) }
                    // Not during a burst: the board does not write its flash then.
                    val rev = output.profilesRev
                    if (rev != null && rev != syncedRev && output.mode != OutputMode.BURST) shareProfiles(rev)
                    retryAtOnce = true
                } catch (e: Exception) {
                    if (e is CancellationException) throw e
                    currentCoroutineContext().ensureActive()
                    Log.w(TAG, "poll of $host failed", e)
                    client.close()
                    if (retryAtOnce) {
                        retryAtOnce = false
                        _state.update { it.copy(link = Link.Connecting(host)) }
                        continue
                    }
                    fail(host, "Se perdió la conexión con $host. Reintentando...")
                    pauseOrWake(RETRY_MS)
                    continue
                }
                pauseOrWake(POLL_MS)
            }
        } finally {
            client.close()
        }
    }

    private fun fail(host: String, reason: String) {
        _state.update { it.copy(link = Link.Failed(host, reason), output = null, counter = null) }
    }

    /** Waits [ms], or less if an action asks for fresh values. */
    private suspend fun pauseOrWake(ms: Long) {
        withTimeoutOrNull(ms) { wake.receive() }
    }

    /**
     * Sends [commands] in order and stops at the first ERR, which is explained
     * to the person. Then asks for fresh values.
     */
    private fun send(vararg commands: String) {
        viewModelScope.launch(Dispatchers.IO) {
            if (!client.isOpen) {
                notify("No hay conexión con el generador.")
                return@launch
            }
            try {
                for (command in commands) {
                    val error = parseError(client.request(command))
                    if (error != null) {
                        notify(explainError(error))
                        break
                    }
                }
            } catch (e: IOException) {
                notify("Se perdió la conexión: la orden puede no haber llegado.")
            } finally {
                wake.trySend(Unit)
            }
        }
    }

    fun setFrequency(hz: Double) = send(Commands.frequency(hz))
    fun setDuty(percent: Double) = send(Commands.duty(percent))
    fun start() = send(Commands.START)
    fun stop() = send(Commands.STOP)
    fun burst(pulses: Long) = send(Commands.burst(pulses))
    fun clearCount() = send(Commands.COUNT_CLEAR)

    /** Starts [p] from scratch: stop, frequency, duty, then continuous or the burst. */
    fun startProfile(p: Profile) {
        p.problem()?.let { notify(it); return }
        val run = if (p.pulses == null) Commands.START else Commands.burst(p.pulses)
        send(Commands.STOP, Commands.frequency(p.frequencyHz), Commands.duty(p.dutyPercent), run)
    }

    private fun shareProfiles(rev: Long) {
        // Marked first: a save while this runs sets it back to null.
        syncedRev = rev
        val count = parseProfileCount(client.request(Commands.PROFILE_INFO))
        val board = (0 until count).map { parseProfileItem(client.request(Commands.profileGet(it))).toProfile() }
        val push = synchronized(this) {
            val merge = mergeProfiles(entries, board)
            if (merge.entries != entries) storeProfiles(merge.entries)
            merge.push
        }
        for (p in push) {
            val error = parseError(client.request(Commands.profilePut(p.toItem()))) ?: continue
            when (error.code) {
                "BUSY" -> syncedRev = null
                "FULL" -> if (!toldFull) {
                    toldFull = true
                    notify("La placa no tiene sitio para más perfiles: borra alguno para compartir los nuevos.")
                }
                else -> notify(explainError(error))
            }
            return
        }
    }

    /** Saves [p], replacing a profile of the user with the same name. */
    fun saveProfile(p: Profile) {
        val name = p.name.trim()
        nameProblem(name)?.let { notify(it); return }
        synchronized(this) {
            val new = p.copy(name = name, modified = stampFor(entries, name, System.currentTimeMillis()))
            storeProfiles(entries.filterNot { it.name == name } + new)
        }
        shareSoon()
        notify("Perfil «$name» guardado.")
    }

    fun deleteProfile(p: Profile) {
        if (p.builtIn) return
        synchronized(this) {
            val stamp = stampFor(entries, p.name, System.currentTimeMillis())
            storeProfiles(entries.map { if (it.name == p.name) it.copy(deleted = true, modified = stamp) else it })
        }
        shareSoon()
    }

    private fun shareSoon() {
        syncedRev = null
        wake.trySend(Unit)
    }

    private fun storeProfiles(all: List<Profile>) {
        entries = all
        prefs.edit().putString(KEY_PROFILES, ProfileCodec.encode(all)).apply()
        _state.update { it.copy(profiles = BUILT_IN_PROFILES + visibleProfiles(all)) }
    }

    /** Looks for the generator somewhere else; the loop reconnects at once. */
    fun setTarget(target: Target, otherHost: String) {
        prefs.edit().putString(KEY_TARGET, target.name).putString(KEY_OTHER_HOST, otherHost.trim()).apply()
        _state.update { it.copy(target = target, otherHost = otherHost.trim()) }
        client.close()
        wake.trySend(Unit)
    }

    override fun onCleared() {
        pause()
    }
}
