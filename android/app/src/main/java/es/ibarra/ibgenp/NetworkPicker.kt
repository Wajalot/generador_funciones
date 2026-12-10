package es.ibarra.ibgenp

import android.content.Context
import android.net.ConnectivityManager
import android.net.LinkProperties
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import java.net.InetAddress
import java.net.Socket
import java.util.concurrent.ConcurrentHashMap

/**
 * Picks the network for the generator's socket.
 *
 * The generator's own fallback network (generador-4238) has no Internet, and
 * Android keeps sending traffic through the mobile data while it is joined:
 * a plain socket to 192.168.4.1 would never get there. So, when the generator
 * is on the subnet of a WiFi the phone is joined to, the socket is bound to
 * that WiFi. Otherwise (the VPN from outside, for example) Android chooses.
 */
class NetworkPicker(context: Context) {
    private val connectivity = context.getSystemService(ConnectivityManager::class.java)
    private val wifiLinks = ConcurrentHashMap<Network, LinkProperties>()
    private var registered = false

    private val callback = object : ConnectivityManager.NetworkCallback() {
        override fun onLinkPropertiesChanged(network: Network, linkProperties: LinkProperties) {
            wifiLinks[network] = linkProperties
        }

        override fun onLost(network: Network) {
            wifiLinks.remove(network)
        }
    }

    @Synchronized
    fun start() {
        if (registered) return
        val request = NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            // Also the WiFi without Internet: the fallback network is one.
            .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .build()
        connectivity.registerNetworkCallback(request, callback)
        registered = true
    }

    @Synchronized
    fun stop() {
        if (!registered) return
        runCatching { connectivity.unregisterNetworkCallback(callback) }
        wifiLinks.clear()
        registered = false
    }

    /** An unconnected socket for [host], bound to the WiFi if [host] is on its own subnet. */
    fun openSocket(host: String): Socket {
        val socket = Socket()
        val address = runCatching { InetAddress.getByName(host) }.getOrNull() ?: return socket
        val wifi = wifiLinks.entries.firstOrNull { (_, link) ->
            link.routes.any { !it.isDefaultRoute && it.matches(address) }
        }?.key
        wifi?.bindSocket(socket)
        return socket
    }
}
