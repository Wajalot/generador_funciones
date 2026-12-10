#pragma once

#include <cstdint>

// When to accept a firmware that arrived over the air. Pure logic, tested on
// the PC; lib/OtaService applies it.
//
// After an update, the bootloader runs the new image once, as "pending". If
// the board restarts before the image is accepted, the bootloader goes back
// to the previous one. The rule: the new image is accepted once the network
// has been up (lab network joined, or the fallback up) with the update
// service listening for settleMs in a row, so another update can always
// reach it. Not accepted by deadlineMs after power-up, it rolls back on its
// own: a firmware that cannot reach the network must not need the USB cable.
// A crash before settleMs rolls back too, through the restart.

enum class OtaCheckAction : uint8_t { None, MarkValid, RollBack };

struct OtaCheckTimings {
    uint32_t settleMs = 30000;
    uint32_t deadlineMs = 120000;
};

class OtaCheck {
public:
    explicit OtaCheck(OtaCheckTimings t = {}) : t_(t) {}

    // nowMs: milliseconds since power-up (it cannot wrap within the
    // deadline). pending: the running image waits to be accepted. reachable:
    // the network is up and the update service listens. Gives MarkValid or
    // RollBack once, then None for ever.
    OtaCheckAction step(uint32_t nowMs, bool pending, bool reachable) {
        if (!pending || decided_) return OtaCheckAction::None;
        if (!reachable) {
            reachableSince_ = kNever;
        } else if (reachableSince_ == kNever) {
            reachableSince_ = nowMs;
        }
        if (reachableSince_ != kNever && nowMs - reachableSince_ >= t_.settleMs) {
            decided_ = true;
            return OtaCheckAction::MarkValid;
        }
        if (nowMs >= t_.deadlineMs) {
            decided_ = true;
            return OtaCheckAction::RollBack;
        }
        return OtaCheckAction::None;
    }

private:
    static constexpr uint32_t kNever = UINT32_MAX;
    OtaCheckTimings t_;
    uint32_t reachableSince_ = kNever;
    bool decided_ = false;
};
