#pragma once

#include <cstdint>

// Bookkeeping of the lab network's drops, to find out why the board goes
// 30-40 s without network now and then (task #246 in the project tracker):
// how many times a working link was lost, why (the 802.11 reason code the
// WiFi driver reports), when, and how long the board took to get back; and
// how many join attempts failed, with the last reason. WIFI STATUS prints it.
//
// Pure logic, fed by WifiLink from the driver's events. Tested on the PC.
// Times are millis(); the differences are unsigned, so the wrap after 49
// days does no harm.

struct WifiDropStats {
    uint32_t drops = 0;           // working links lost
    uint8_t dropReason = 0;       // reason of the last drop (meaningful if drops > 0)
    uint32_t dropAtMs = 0;        // when the last drop happened
    bool down = false;            // the last drop has not been recovered yet
    bool haveDowntime = false;    // a drop has been recovered
    uint32_t downtimeMs = 0;      // from the last recovered drop to the IP being back
    uint32_t fails = 0;           // join attempts that failed
    uint8_t failReason = 0;       // reason of the last failure (meaningful if fails > 0)
};

class WifiDropLog {
public:
    // The 802.11 reason the driver gives when the board itself disconnects
    // (WIFI_REASON_ASSOC_LEAVE).
    static constexpr uint8_t kReasonLeaving = 8;

    // The board has an IP on the lab network.
    void gotIp(uint32_t nowMs) {
        if (s_.down) {
            s_.downtimeMs = nowMs - s_.dropAtMs;
            s_.haveDowntime = true;
            s_.down = false;
        }
        up_ = true;
        leaving_ = false;
    }

    // The board is about to disconnect on purpose (a new join, WIFI CONNECT,
    // WIFI FORGET): the disconnection that follows is not a drop.
    void leaving() { leaving_ = true; }

    // The driver reports a disconnection, or a join attempt that failed.
    void disconnected(uint32_t nowMs, uint8_t reason) {
        if (leaving_ && reason == kReasonLeaving) {
            leaving_ = false;
            up_ = false;
            return;
        }
        if (up_) {
            up_ = false;
            s_.drops++;
            s_.dropReason = reason;
            s_.dropAtMs = nowMs;
            s_.down = true;
        } else {
            s_.fails++;
            s_.failReason = reason;
        }
    }

    const WifiDropStats& stats() const { return s_; }

private:
    WifiDropStats s_;
    bool up_ = false;
    bool leaving_ = false;
};
