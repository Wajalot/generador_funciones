#pragma once

#include <Arduino.h>

#include <string>

#include "WifiDropLog.h"
#include "WifiPolicy.h"

// The board's WiFi: joins the lab network (stored in flash, in NVS) and,
// when that fails, raises its own fallback network, as WifiPolicy decides.
// The command server listens on both.
//
// Settings arrive through the protocol (WIFI SSID / PASS / APPASS / OTAPASS), over USB
// or over the network itself. Passwords are stored, never printed.
//
// Changes that drop links (CONNECT, FORGET, a new fallback key) wait a
// moment, so the reply reaches whoever asked before their link goes.
// What the radio is doing, for WIFI STATUS and the screen. No passwords.
struct WifiInfo {
    enum class Lab : uint8_t { Off, Joining, Joined };
    Lab lab = Lab::Off;      // Off: no lab network stored
    String ip;               // on the lab network, when joined
    int rssi = 0;            // dBm, when joined
    bool apKey = false;      // the fallback has its key
    bool apOn = false;
    String apIp;
    unsigned apStations = 0;
    const char* apSsid = "";
    const char* ssid = "";   // the lab network in use; "" if none
    uint8_t mac[6] = {};
};

class WifiLink {
public:
    static constexpr const char* kHostname = "generador";

    // Loads the settings and starts the radio. Call once, from setup().
    void begin();
    // Call from loop(); it only acts every few tens of milliseconds.
    void update();

    // Store a setting; false if the flash write failed. The lab network's
    // name and key take effect with connect() or at power-up, so a join
    // never mixes a new name with an old key; the fallback's key, at once
    // (if it is up, it restarts).
    bool setSsid(const std::string& ssid);
    bool setPassword(const std::string& password);
    bool setApPassword(const std::string& password);
    // The key of the updates over WiFi (lib/OtaService); empty turns them off.
    bool setOtaPassword(const std::string& password);
    const std::string& otaPassword() const { return otaPassword_; }

    // Joins the stored network now; false if there is none.
    bool connect();
    // Drops the stored network; false if the flash write failed.
    bool forget();

    WifiInfo info() const;
    // One line: WIFI STA=... (see firmware/README.md). No password. ota: the
    // update service's state (OtaService::state()).
    void printStatus(Print& out, uint16_t port, unsigned tcpClients, const char* ota) const;

    // The lab network's drops and failed joins so far (lib/WifiDiag).
    WifiDropStats dropStats() const;

    // The radio is on (so a server can listen).
    bool radioOn() const;
    // Someone can reach the board: joined to the lab network, or the fallback is up.
    bool networkUp() const { return joined() || apUp_; }

private:
    bool joined() const;
    void apply(const WifiDecision& d);
    void startAp();
    void join();
    void markLeaving();  // the next disconnection is ours, not a drop
    void runPending(uint32_t nowMs);

    struct Network {
        std::string ssid;
        std::string password;
    };

    WifiPolicy policy_;
    // Fed from the driver's event task, read from the loop: behind the lock.
    WifiDropLog dropLog_;
    mutable portMUX_TYPE dropLock_ = portMUX_INITIALIZER_UNLOCKED;
    Network stored_;  // what is in flash
    Network active_;  // what the radio uses: stored_ as of power-up or the last connect()
    std::string apPassword_;
    std::string otaPassword_;
    char apSsid_[24] = {};
    bool apUp_ = false;
    bool pendingConnect_ = false;
    bool pendingForget_ = false;
    bool pendingApRestart_ = false;
    uint32_t pendingSinceMs_ = 0;
    uint32_t lastStepMs_ = 0;
};
