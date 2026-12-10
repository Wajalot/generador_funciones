#pragma once

#include <Arduino.h>

#include <functional>
#include <memory>
#include <string>

#include "OtaPolicy.h"
#include "StatusView.h"

class ArduinoOTAClass;

// Updates over WiFi (OTA) with the framework's ArduinoOTA, which speaks the
// espota protocol (PlatformIO's and tools/ota.py's): the PC sends an
// invitation by UDP to port 3232, the board answers with an MD5 challenge
// (the key itself never travels), and then the board fetches the image from
// the PC by TCP. The image goes to the other app slot and the board restarts
// into it.
//
// - Without a key there is no service: nobody can send firmware.
// - Closed during a burst, so an invitation gets no answer; when an update
//   starts, the output is stopped (onStart).
// - While the image arrives, the loop is blocked (ArduinoOTA works that
//   way): the screen is drawn from the progress callback (onPhase).
// - The new image is accepted or rolled back as lib/OtaPolicy says.
//
// ArduinoOTA keeps its first key for good, so a new key builds a new one.
class OtaService {
public:
    using StartFn = std::function<void()>;
    using PhaseFn = std::function<void(UpdatePhase phase, unsigned percent)>;

    OtaService(uint16_t port, StartFn onStart, PhaseFn onPhase);
    ~OtaService();

    // Reads which slot runs and whether it waits to be accepted. Call once,
    // from setup().
    void begin(const std::string& key);
    // A new key, at once; empty turns the service off.
    void setKey(const std::string& key);
    // Call from loop(). radioOn: the TCP/IP stack exists. busy: a burst runs.
    // networkUp: joined to the lab network, or the fallback is up.
    void update(bool radioOn, bool busy, bool networkUp);

    // For WIFI STATUS: NOKEY, OFF (radio off), BUSY (a burst runs) or ON.
    const char* state() const;
    // For VERSION: the app slot running, and OK (accepted), PENDING (arrived
    // over the air, not accepted yet) or "-" (flashed over USB).
    const char* slot() const { return slot_; }
    const char* check() const;

    // True for a few seconds after an update failed, so the screen can say so.
    bool showingFailure(uint32_t nowMs) const;

private:
    enum class Image : uint8_t { Usb, Pending, Accepted };

    void open();
    void close();

    uint16_t port_;
    StartFn onStart_;
    PhaseFn onPhase_;
    std::string key_;
    std::unique_ptr<ArduinoOTAClass> ota_;
    bool radioOn_ = false;
    bool busy_ = false;
    bool started_ = false;       // the current attempt got past the key
    unsigned lastPercent_ = 0;
    bool failed_ = false;
    uint32_t failedAtMs_ = 0;
    OtaCheck check_;
    Image image_ = Image::Usb;
    const char* slot_ = "-";
};
