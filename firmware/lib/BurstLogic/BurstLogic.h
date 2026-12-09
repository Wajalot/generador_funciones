#pragma once

#include <cstdint>

// Pure logic of the bursts of N pulses: no hardware, tested on the host.
//
// A PCNT unit counts the rising edges of the generator's own output. Its
// counter is 16-bit, so it wraps back to 0 at `limit` (that is the limit
// event). A burst of N pulses ends either on the threshold event, set to the
// remainder N % limit, once the counter has wrapped N / limit times, or, when
// that remainder is 0, on the last wrap itself.

struct BurstPlan {
    uint32_t fullWraps = 0;   // N / limit
    uint16_t threshold = 0;   // N % limit; 0 means the burst ends on a wrap
};

inline BurstPlan planBurst(uint32_t pulses, uint16_t limit) {
    BurstPlan plan;
    if (limit == 0) return plan;
    plan.fullWraps = pulses / limit;
    plan.threshold = static_cast<uint16_t>(pulses % limit);
    return plan;
}

// Called on each PCNT event of the burst unit, with the number of wraps
// counted so far (including this event, if it is a wrap). True when the
// N-th rising edge has just happened.
inline bool burstEventFinishes(const BurstPlan& plan, uint32_t wraps, bool limitEvent, bool thresholdEvent) {
    if (wraps != plan.fullWraps) return false;
    if (plan.threshold == 0) return limitEvent;
    return thresholdEvent;
}

// Pulses counted: full wraps plus what the counter holds now.
inline uint64_t burstPulses(uint32_t wraps, int16_t counter, uint16_t limit) {
    return static_cast<uint64_t>(wraps) * limit + static_cast<uint64_t>(counter < 0 ? 0 : counter);
}
