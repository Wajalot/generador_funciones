#pragma once

#include <cstdint>

// Pure logic of the pulse counter / frequency meter: no hardware, tested on
// the host. The hardware side (lib/PulseCounter) feeds it with capture
// timestamps of the input edges.
//
// Frequency is measured by the reciprocal method: the time between captured
// rising edges is summed over a window, so the resolution is one capture-timer
// tick (12.5 ns at 80 MHz) over the whole window, at any frequency. Counting
// edges in a fixed gate would only give 0 or 1 count per second at 0.75 Hz.

// EdgeTimer methods run inside the capture interrupt, so they are forced
// inline into it (the interrupt lives in IRAM on the ESP32).
#if defined(__GNUC__)
#define COUNTER_INLINE inline __attribute__((always_inline))
#else
#define COUNTER_INLINE inline
#endif

// What one measurement window accumulated.
struct CounterWindow {
    uint64_t periodTicks = 0;  // sum of the intervals between captured rising edges
    uint32_t intervals = 0;    // how many intervals; each spans `prescale` input periods
    uint64_t highTicks = 0;    // sum of the high times (both-edge mode only)
    uint32_t highPulses = 0;   // how many high times
};

// Accumulates capture timestamps. Timestamps come from a free-running 32-bit
// timer that wraps (every ~53.7 s at 80 MHz); intervals are computed with
// unsigned arithmetic, so a single wrap between two edges is harmless. Gaps
// longer than one wrap must be handled by the caller with restart().
class EdgeTimer {
public:
    // A captured rising edge (every `prescale`-th one when the prescaler is on).
    COUNTER_INLINE void onRise(uint32_t ticks) {
        if (haveRise_) {
            window_.periodTicks += static_cast<uint32_t>(ticks - lastRise_);
            window_.intervals++;
        }
        lastRise_ = ticks;
        haveRise_ = true;
        highOpen_ = true;
    }

    // A captured falling edge (both-edge mode only). It closes the high time
    // opened by the last rising edge; a fall with no rise before it (the
    // window started in the middle of a pulse) is ignored.
    COUNTER_INLINE void onFall(uint32_t ticks) {
        if (highOpen_) {
            window_.highTicks += static_cast<uint32_t>(ticks - lastRise_);
            window_.highPulses++;
            highOpen_ = false;
        }
    }

    // Forgets the last edge and the current window: after a reconfiguration,
    // or after a gap so long that the timer may have wrapped more than once.
    COUNTER_INLINE void restart() {
        haveRise_ = false;
        highOpen_ = false;
        window_ = CounterWindow{};
    }

    // Returns the current window and starts a new one. The last edge is kept,
    // so the next interval starts there: no time is lost between windows.
    COUNTER_INLINE CounterWindow take() {
        const CounterWindow out = window_;
        window_ = CounterWindow{};
        return out;
    }

    COUNTER_INLINE uint32_t pendingIntervals() const { return window_.intervals; }

private:
    CounterWindow window_;
    uint32_t lastRise_ = 0;
    bool haveRise_ = false;
    bool highOpen_ = false;
};

struct CounterMeasurement {
    bool valid = false;        // at least one full interval was measured
    double frequencyHz = 0.0;
    double periodS = 0.0;
    bool dutyValid = false;    // only without prescaler (both edges captured)
    double dutyPercent = 0.0;
};

// Turns a window into frequency, period and duty. `tickHz` is the capture
// timer clock (the APB clock, 80 MHz).
CounterMeasurement measureWindow(const CounterWindow& window, uint32_t prescale, double tickHz);

// A window of a signal slower than the window holds a whole period, but can
// miss its high time when the fall that closed it went into the window before
// (one window in four at 0.75 Hz, seen on the board on 10/12/2026). Then the
// duty of the previous window is kept, instead of vanishing for a window.
// Only without prescaler, the only mode that measures duty.
CounterMeasurement keepDuty(const CounterMeasurement& previous, CounterMeasurement current, uint32_t prescale);

// Capture prescaler: 1 (every edge, both edges captured, duty available) or a
// power of two up to 256 (every N-th rising edge, no duty). Chosen so that no
// more than `maxCapturesPerSecond` captures reach the interrupt. Goes up at
// once and comes down with hysteresis (only when the capture rate at the
// current prescaler falls below a quarter of the maximum), so it does not
// flap around a threshold.
constexpr uint32_t kMaxCapturePrescale = 256;

// Value for the MCPWM's cap_prescale field so that it captures every
// `prescale`-th rising edge. Measured on the ideaspark board (10/12/2026,
// eight frequencies from 3 to 40 kHz): with v in the field, the ESP32 captures
// every 2·v rising edges, not every v + 1 as the reference manual and ESP-IDF's
// mcpwm_ll_capture_set_prescale() say. It looks as if the prescaled signal
// toggles every v edges and the capture takes its rising edges. The two only
// agree at 2, so the error went unnoticed at 3 kHz and read 0.516 times the
// frequency at 40 kHz. Hence 1 -> 0 (no prescaler) and an even N -> N / 2.
constexpr uint32_t capturePrescaleField(uint32_t prescale) {
    return prescale <= 1 ? 0 : prescale / 2;
}
constexpr double kDefaultMaxCapturesPerSecond = 2000.0;
uint32_t choosePrescale(double estimatedHz, uint32_t currentPrescale,
                        double maxCapturesPerSecond = kDefaultMaxCapturesPerSecond);
