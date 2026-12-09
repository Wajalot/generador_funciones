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

    void start();  // starts a fresh period immediately
    void stop();   // output goes low immediately, even mid-period

    // What the hardware actually outputs after quantization, not what was asked.
    double frequencyHz() const { return plan_.actualHz; }
    double dutyPercent() const;
    uint8_t dutyBits() const { return plan_.bits; }
    bool running() const { return running_; }

private:
    void applyDuty();

    uint8_t outputPin_;
    LedcPlan plan_;
    double requestedDutyPercent_ = 50.0;
    bool running_ = false;
};
