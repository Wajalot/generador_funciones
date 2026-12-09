#pragma once

#include <cstdint>

#include "LedcPlanner.h"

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

    void start();  // starts a fresh period immediately (and cancels a burst)
    void stop();   // output goes low immediately, even mid-period (and cancels a burst)

    // Exactly `pulses` pulses at the current frequency and duty, starting
    // now; then the output stays low. A second PCNT unit counts the rising
    // edges read back from the output pin, and on the N-th one an interrupt
    // latches duty 0 for the next period: pulse N comes out whole and there
    // is no pulse N+1, with a whole period (25 us at 40 kHz) of margin for the
    // interrupt. Frequency and duty may change during a burst; the count stays
    // exact. Returns false if the duty is 0 or 100 % (no edges to count).
    bool startBurst(uint32_t pulses);
    // Ends the burst once its last pulse is out. Call it often from loop().
    void update();
    uint64_t burstRemaining() const;  // pulses still to go; 0 without a burst
    uint64_t burstEmitted() const;    // pulses of the current or last burst, read back from the pin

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
