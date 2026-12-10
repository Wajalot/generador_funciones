#include "WifiLink.h"

#include <WiFi.h>
#include <nvs.h>

namespace {

constexpr const char* kNamespace = "wifi";  // NVS namespace of our settings
constexpr const char* kKeySsid = "ssid";
constexpr const char* kKeyPassword = "pass";
constexpr const char* kKeyApPassword = "appass";
constexpr const char* kKeyOtaPassword = "otapass";

constexpr uint32_t kStepMs = 50;           // how often the policy runs
constexpr uint32_t kPendingDelayMs = 300;  // time for a reply to leave before a link drops
constexpr int kApChannel = 1;              // while joined, the fallback follows the lab network's
constexpr int kApMaxStations = 4;

std::string readString(nvs_handle_t handle, const char* key) {
    size_t length = 0;
    if (nvs_get_str(handle, key, nullptr, &length) != ESP_OK || length == 0) return {};
    std::string value(length, '\0');
    if (nvs_get_str(handle, key, &value[0], &length) != ESP_OK) return {};
    value.resize(length - 1);  // the length counts the terminator
    return value;
}

// Writes one key, or erases it when the value is empty. False if the flash
// write failed.
bool storeString(const char* key, const std::string& value) {
    nvs_handle_t handle;
    if (nvs_open(kNamespace, NVS_READWRITE, &handle) != ESP_OK) return false;
    esp_err_t err = value.empty() ? nvs_erase_key(handle, key) : nvs_set_str(handle, key, value.c_str());
    if (err == ESP_ERR_NVS_NOT_FOUND) err = ESP_OK;  // erasing what was not there
    if (err == ESP_OK) err = nvs_commit(handle);
    nvs_close(handle);
    return err == ESP_OK;
}

} // namespace

void WifiLink::begin() {
    nvs_handle_t handle;
    if (nvs_open(kNamespace, NVS_READONLY, &handle) == ESP_OK) {  // fails if nothing was ever stored
        stored_.ssid = readString(handle, kKeySsid);
        stored_.password = readString(handle, kKeyPassword);
        apPassword_ = readString(handle, kKeyApPassword);
        otaPassword_ = readString(handle, kKeyOtaPassword);
        nvs_close(handle);
    }
    active_ = stored_;

    uint8_t mac[6];
    WiFi.macAddress(mac);  // the factory MAC, read from the efuses while the radio is off
    snprintf(apSsid_, sizeof(apSsid_), "%s-%02x%02x", kHostname, mac[4], mac[5]);

    WiFi.persistent(false);        // the settings live in our namespace, not the driver's
    WiFi.setAutoReconnect(false);  // WifiPolicy paces the retries
    WiFi.setSleep(false);          // modem sleep delays replies; applied when the STA starts
    WiFi.setHostname(kHostname);   // DHCP name; applied when the STA starts

    // Drops and failed joins, with the driver's reason (#246). The events
    // arrive on the driver's event task.
    WiFi.onEvent(
        [this](arduino_event_id_t, arduino_event_info_t event) {
            const uint32_t at = millis();
            portENTER_CRITICAL(&dropLock_);
            dropLog_.disconnected(at, event.wifi_sta_disconnected.reason);
            portEXIT_CRITICAL(&dropLock_);
        },
        ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
    WiFi.onEvent(
        [this](arduino_event_id_t, arduino_event_info_t) {
            const uint32_t at = millis();
            portENTER_CRITICAL(&dropLock_);
            dropLog_.gotIp(at);
            portEXIT_CRITICAL(&dropLock_);
        },
        ARDUINO_EVENT_WIFI_STA_GOT_IP);

    const uint32_t now = millis();
    policy_.restart(now);
    lastStepMs_ = now - kStepMs;
    update();
}

void WifiLink::update() {
    const uint32_t now = millis();
    if (now - lastStepMs_ < kStepMs) return;
    lastStepMs_ = now;

    if (pendingConnect_ || pendingForget_ || pendingApRestart_) {
        if (now - pendingSinceMs_ < kPendingDelayMs) return;  // the reply is still leaving
        runPending(now);
    }

    WifiSnapshot s;
    s.nowMs = now;
    s.haveNetwork = !active_.ssid.empty();
    s.haveApKey = !apPassword_.empty();
    s.joined = joined();
    s.apStations = apUp_ ? WiFi.softAPgetStationNum() : 0;
    apply(policy_.step(s));
}

void WifiLink::runPending(uint32_t nowMs) {
    if (pendingForget_) {
        markLeaving();
        WiFi.disconnect(false, true);  // also drops the driver's copy of the network
        policy_.restart(nowMs);
    }
    if (pendingConnect_) {
        active_ = stored_;
        policy_.restart(nowMs);  // the policy joins at its next step
    }
    if (pendingApRestart_ && apUp_) {
        startAp();  // same name, new key: whoever is on it has to join again
    }
    pendingConnect_ = pendingForget_ = pendingApRestart_ = false;
}

void WifiLink::apply(const WifiDecision& d) {
    const bool sta = !active_.ssid.empty();
    const wifi_mode_t want = sta ? (d.apOn ? WIFI_AP_STA : WIFI_STA) : (d.apOn ? WIFI_AP : WIFI_OFF);
    if (WiFi.getMode() != want) {
        // Note: the first time the fallback comes up, the driver starts it with
        // its default (open) settings and startAp() changes them right after,
        // a few milliseconds later. It is the framework's own path for softAP().
        WiFi.mode(want);
        apUp_ = false;
    }
    if (d.apOn && !apUp_) startAp();
    if (d.joinNow && sta) join();
}

void WifiLink::startAp() {
    apUp_ = WiFi.softAP(apSsid_, apPassword_.c_str(), kApChannel, 0, kApMaxStations);
}

void WifiLink::join() {
    markLeaving();
    WiFi.disconnect(false, false);  // drop a half-made attempt; keeps the radio on
    WiFi.begin(active_.ssid.c_str(), active_.password.empty() ? nullptr : active_.password.c_str());
}

void WifiLink::markLeaving() {
    portENTER_CRITICAL(&dropLock_);
    dropLog_.leaving();
    portEXIT_CRITICAL(&dropLock_);
}

WifiDropStats WifiLink::dropStats() const {
    portENTER_CRITICAL(&dropLock_);
    const WifiDropStats s = dropLog_.stats();
    portEXIT_CRITICAL(&dropLock_);
    return s;
}

bool WifiLink::joined() const {
    return (WiFi.getMode() & WIFI_MODE_STA) && WiFi.status() == WL_CONNECTED;
}

bool WifiLink::radioOn() const {
    return WiFi.getMode() != WIFI_OFF;
}

bool WifiLink::setSsid(const std::string& ssid) {
    if (!storeString(kKeySsid, ssid)) return false;
    stored_.ssid = ssid;
    return true;
}

bool WifiLink::setPassword(const std::string& password) {
    if (!storeString(kKeyPassword, password)) return false;
    stored_.password = password;
    return true;
}

bool WifiLink::setApPassword(const std::string& password) {
    if (!storeString(kKeyApPassword, password)) return false;
    apPassword_ = password;
    pendingApRestart_ = true;
    pendingSinceMs_ = millis();
    return true;
}

bool WifiLink::setOtaPassword(const std::string& password) {
    if (!storeString(kKeyOtaPassword, password)) return false;
    otaPassword_ = password;
    return true;
}

bool WifiLink::connect() {
    if (stored_.ssid.empty()) return false;
    pendingConnect_ = true;
    pendingSinceMs_ = millis();
    return true;
}

bool WifiLink::forget() {
    if (!storeString(kKeySsid, std::string()) || !storeString(kKeyPassword, std::string())) return false;
    stored_ = Network();
    active_ = Network();
    pendingConnect_ = false;
    pendingForget_ = true;
    pendingSinceMs_ = millis();
    return true;
}

WifiInfo WifiLink::info() const {
    WifiInfo i;
    const bool on = joined();
    i.lab = active_.ssid.empty() ? WifiInfo::Lab::Off : on ? WifiInfo::Lab::Joined : WifiInfo::Lab::Joining;
    if (on) {
        i.ip = WiFi.localIP().toString();
        i.rssi = WiFi.RSSI();
    }
    i.apKey = !apPassword_.empty();
    i.apOn = apUp_;
    if (apUp_) {
        i.apIp = WiFi.softAPIP().toString();
        i.apStations = WiFi.softAPgetStationNum();
    }
    i.apSsid = apSsid_;
    i.ssid = active_.ssid.c_str();
    WiFi.macAddress(i.mac);
    return i;
}

void WifiLink::printStatus(Print& out, uint16_t port, unsigned tcpClients, const char* ota) const {
    const WifiInfo i = info();
    const bool joined = i.lab == WifiInfo::Lab::Joined;
    const char* sta = i.lab == WifiInfo::Lab::Off ? "OFF" : joined ? "JOINED" : "JOINING";
    const String rssi = joined ? String(i.rssi) : String("-");
    const char* ap = !i.apKey ? "NOKEY" : i.apOn ? "ON" : "OFF";

    // Which access point and channel (the lab has two with the same name),
    // and the drops so far (#246). "-" when there is nothing to say.
    const String bssid = joined ? WiFi.BSSIDstr() : String("-");
    const String channel = joined ? String(WiFi.channel()) : String("-");
    const WifiDropStats d = dropStats();
    const String dropReason = d.drops ? String(d.dropReason) : String("-");
    const String dropAgo = d.drops ? String((millis() - d.dropAtMs) / 1000) : String("-");
    const String downtime = d.haveDowntime ? String(d.downtimeMs) : String("-");
    const String failReason = d.fails ? String(d.failReason) : String("-");

    // OTA came later (10/12/2026), and the drop fields after it: all before
    // SSID, which has to stay last (it may have spaces). Clients read the
    // fields by name.
    out.printf("WIFI STA=%s IP=%s RSSI=%s AP=%s APIP=%s APSTATIONS=%u PORT=%u CLIENTS=%u "
               "MAC=%02X:%02X:%02X:%02X:%02X:%02X APSSID=%s OTA=%s BSSID=%s CH=%s DROPS=%lu DROPREASON=%s "
               "DROPAGO=%s DOWNTIME=%s FAILS=%lu FAILREASON=%s SSID=%s\n",
               sta, joined ? i.ip.c_str() : "-", rssi.c_str(), ap, i.apOn ? i.apIp.c_str() : "-", i.apStations,
               static_cast<unsigned>(port), tcpClients, i.mac[0], i.mac[1], i.mac[2], i.mac[3], i.mac[4], i.mac[5],
               i.apSsid, ota, bssid.c_str(), channel.c_str(), static_cast<unsigned long>(d.drops), dropReason.c_str(),
               dropAgo.c_str(), downtime.c_str(), static_cast<unsigned long>(d.fails), failReason.c_str(),
               *i.ssid ? i.ssid : "-");
}
