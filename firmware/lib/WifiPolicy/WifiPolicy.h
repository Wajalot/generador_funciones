#pragma once

#include <cstdint>

// When to join the lab network and when to raise the board's own fallback
// network. Pure logic, no radio: WifiLink feeds it what the radio sees and
// does what it decides. Tested on the PC.
//
// - With a stored network, the board joins it at power-up and after every
//   loss. If it has not joined within apDelayMs, the fallback comes up, and
//   the board keeps trying every retryMs.
// - While someone is on the fallback, the retries slow down to
//   retryWithGuestsMs: each try moves the radio off the fallback's channel
//   and drops whoever is on it for a few seconds.
// - Once joined, the fallback goes down as soon as nobody is on it (whoever
//   used it to set the network up can still read the result).
// - With no stored network, the fallback is all there is.
// - The fallback is never open: without its key it stays down.
//
// Times are millis(); the differences are unsigned, so the wrap after 49 days
// does no harm.

struct WifiTimings {
    uint32_t apDelayMs = 20000;
    uint32_t retryMs = 30000;
    uint32_t retryWithGuestsMs = 300000;
};

struct WifiSnapshot {
    uint32_t nowMs = 0;
    bool haveNetwork = false;   // a lab network is stored
    bool haveApKey = false;     // the fallback has its key
    bool joined = false;        // on the lab network, with an IP
    uint8_t apStations = 0;     // devices on the fallback
};

struct WifiDecision {
    bool apOn = false;       // the fallback should be up
    bool joinNow = false;    // (re)start joining the lab network now
};

class WifiPolicy {
public:
    explicit WifiPolicy(const WifiTimings& timings = WifiTimings()) : t_(timings) {}

    // Power-up, new settings or WIFI CONNECT: join at the next step, even if
    // joined (the network may have changed), and count the fallback delay
    // from now. A fallback that is up stays up: whoever is on it is waiting
    // for the result.
    void restart(uint32_t nowMs) {
        offlineSinceMs_ = nowMs;
        joinPending_ = true;
    }

    WifiDecision step(const WifiSnapshot& s) {
        WifiDecision d;
        if (!s.haveNetwork) {
            joinPending_ = false;
            apWanted_ = true;
        } else if (joinPending_) {
            // Asked for: join now, whatever the radio reports. While joined to
            // the old network, the radio still says "joined" for a moment.
            d.joinNow = true;
            lastJoinMs_ = s.nowMs;
            joinPending_ = false;
            if (s.joined) offlineSinceMs_ = s.nowMs;
        } else if (s.joined) {
            offlineSinceMs_ = s.nowMs;
            if (s.apStations == 0) apWanted_ = false;
        } else {
            if (s.nowMs - offlineSinceMs_ >= t_.apDelayMs) apWanted_ = true;
            const uint32_t retry = apWanted_ && s.apStations > 0 ? t_.retryWithGuestsMs : t_.retryMs;
            if (s.nowMs - lastJoinMs_ >= retry) {
                d.joinNow = true;
                lastJoinMs_ = s.nowMs;
            }
        }
        d.apOn = apWanted_ && s.haveApKey;
        return d;
    }

private:
    WifiTimings t_;
    uint32_t offlineSinceMs_ = 0;  // last moment on the lab network, or restart()
    uint32_t lastJoinMs_ = 0;
    bool joinPending_ = true;
    bool apWanted_ = false;
};
