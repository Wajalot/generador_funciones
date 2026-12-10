#pragma once

#include <cstdint>

#include "LedcPlanner.h"

enum class BurstStart {
    Ok,
    NoEdges,        // n = 0, or duty 0 or 100 %: nothing to count
    DutyNotLoaded,  // the LEDC did not load the duty in time (never seen): it is
                    // running anyway, maybe one period late; the count stays exact
};

// Pulse train (frequency + duty cycle) on one GPIO, using the LEDC peripheral
// of the classic ESP32 in high-speed mode. Logic level is 3.3 V — any level
// shifting/amplification to reach the circuit under test happens off-board.
//
// The divider and duty resolution are computed by LedcPlanner for every
// frequency, so fractional frequencies are honoured (37.5 Hz is 37.5 Hz) and
// it goes below 1 Hz with the crystal-derived APB clock.
class PulseGenerator {
public:
    static constexpr double kMinFrequencyHz = 0.1;
    static constexpr double kMaxFrequencyHz = 40000.0;

    explicit PulseGenerator(uint8_t outputPin);

    // Returns false if the LEDC driver could not be configured.
    bool begin();

    // Clamped to [kMinFrequencyHz, kMaxFrequencyHz]. Returns false (and keeps
    // the previous frequency) if it cannot be programmed, e.g. NaN.
    bool setFrequencyHz(double hz);
    // Clamped to 0..100. While running, takes effect at the end of the current period.
    void setDutyPercent(double percent);

    // Stopped: starts on a fresh period, first pulse at once and whole (it
    // may take up to 13 ms to get ready, at 0.1 Hz). Already running
    // (continuous or a burst): keeps the phase and goes on as continuous.
    // False if the LEDC did not load the duty in time (never seen; the output
    // runs anyway, maybe one period late).
    bool start();
    void stop();   // output goes low immediately, even mid-period (and cancels a burst)

    // Exactly `pulses` pulses at the current frequency and duty, starting
    // now; then the output stays low. A second PCNT unit counts the rising
    // edges read back from the output pin; an interrupt watches it and, as
    // soon as pulse N starts, writes duty 0 for the next period: pulse N comes
    // out whole and there is no pulse N+1 (details in BurstLogic.h). The first
    // pulse starts at once and whole, as with start(). While a burst runs,
    // change neither frequency nor duty: main answers ERR BUSY (the early
    // arming depends on the frequency).
    BurstStart startBurst(uint32_t pulses);
    // Ends the burst once its last pulse is out. Call it often from loop().
    void update();
    bool burstActive() const;  // a burst is running, its last pulse included

    // The current or last burst, from a single read of the pin counter, so
    // that the fields agree with each other.
    struct BurstProgress {
        bool active = false;     // running, its last pulse included
        uint64_t requested = 0;  // pulses asked for
        uint64_t emitted = 0;    // pulses out so far, read back from the pin
        // Pulses still to go; 0 without a burst, and also during the last pulse.
        uint64_t remaining() const { return active && emitted < requested ? requested - emitted : 0; }
    };
    BurstProgress burstProgress() const;

    // What the hardware actually outputs after quantization, not what was asked.
    double frequencyHz() const { return plan_.actualHz; }
    double dutyPercent() const;
    uint8_t dutyBits() const { return plan_.bits; }
    bool running() const { return running_; }

private:
    bool beginReadback();
    void endBurst();
    void applyDuty();

    uint8_t outputPin_;
    LedcPlan plan_;
    double requestedDutyPercent_ = 50.0;
    bool running_ = false;
    uint32_t burstRequested_ = 0;
    uint64_t lastBurstEmitted_ = 0;
};
