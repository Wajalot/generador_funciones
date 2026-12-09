#pragma once

#include <cmath>
#include <cstdint>

// Pure logic of the bursts of N pulses: no hardware, tested on the host.
//
// A PCNT unit counts the rising edges of the generator's own output. Its
// counter is 16-bit, so it wraps back to 0 at `limit` (that is the limit
// event). An event is armed on pulse T = N - lead: the threshold event, set to
// the remainder T % limit, once the counter has wrapped T / limit times, or,
// when that remainder is 0, the last wrap itself. From there the interrupt
// watches the counter until pulse N starts and writes duty 0, which the LEDC
// applies from the next period on: pulse N comes out whole and N+1 never does.
//
// Why the lead: the duty 0 has to be written within the period of pulse N.
// At 1 kHz there is a whole millisecond; at 40 kHz only 25 us, and the
// interrupt alone takes 2-8 us to arrive (measured on 09/12/2026). Arming it
// a few pulses early leaves the latency out of the count.

// Used from the burst interrupt, which runs from IRAM: these must be inlined.
#if defined(__GNUC__)
#define BURST_INLINE inline __attribute__((always_inline))
#else
#define BURST_INLINE inline
#endif

// Periods at least this long arm the interrupt on pulse N itself.
constexpr double kBurstLeadFreePeriodS = 100e-6;
// Shorter periods arm it this much time ahead, at least.
constexpr double kBurstLeadS = 50e-6;

struct BurstPlan {
    uint32_t fullWraps = 0;   // T / limit
    uint16_t threshold = 0;   // T % limit; 0 means the event is a wrap
};

inline BurstPlan planBurst(uint32_t pulses, uint16_t limit) {
    BurstPlan plan;
    if (limit == 0) return plan;
    plan.fullWraps = pulses / limit;
    plan.threshold = static_cast<uint16_t>(pulses % limit);
    return plan;
}

// Pulses between the one that arms the interrupt and pulse N, for a given
// output period. 0 for periods of 100 us or more; else enough for >= 50 us.
inline uint32_t burstLead(double periodS) {
    if (!(periodS > 0) || periodS >= kBurstLeadFreePeriodS) return 0;
    return static_cast<uint32_t>(std::ceil(kBurstLeadS / periodS));
}

// Called on each PCNT event of the burst unit, with the number of wraps
// counted so far (including this event, if it is a wrap). True when the
// arming pulse has just happened.
BURST_INLINE bool burstEventFinishes(const BurstPlan& plan, uint32_t wraps, bool limitEvent, bool thresholdEvent) {
    if (wraps != plan.fullWraps) return false;
    if (plan.threshold == 0) return limitEvent;
    return thresholdEvent;
}

enum class BurstWait {
    Wait,  // pulse N has not started yet
    Cut,   // pulse N has started: write duty 0 now
    Late,  // pulse N+1 has started already: too late for an exact count
};

// One look at the counter while waiting for pulse N. `count` is the counter
// now; `target` is N % limit, the value it shows once pulse N has started;
// `lead` is how many pulses before N the wait began.
BURST_INLINE BurstWait burstWaitStep(uint16_t count, uint16_t target, uint32_t lead, uint16_t limit) {
    if (count >= limit) count = 0;  // the counter shows 0, not `limit`, on a wrap
    const uint32_t ahead = target >= count ? target - count : target + limit - count;
    if (ahead == 0) return BurstWait::Cut;
    if (ahead > lead) return BurstWait::Late;
    return BurstWait::Wait;
}

// Pulses counted: full wraps plus what the counter holds now.
inline uint64_t burstPulses(uint32_t wraps, int16_t counter, uint16_t limit) {
    return static_cast<uint64_t>(wraps) * limit + static_cast<uint64_t>(counter < 0 ? 0 : counter);
}
