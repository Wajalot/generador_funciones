#pragma once

#include <cstdint>

// Wraps the ESP32-S3 LEDC peripheral to output a configurable pulse train
// (frequency + duty cycle) on a single GPIO. Logic level is 3.3V — any
// level shifting/amplification to reach the circuit under test happens
// outside the board.
class PulseGenerator {
public:
    // resolutionBits controls duty cycle granularity (e.g. 10 -> 1024 steps).
    // Higher resolution caps the max achievable frequency (LEDC trade-off).
    explicit PulseGenerator(uint8_t outputPin, uint8_t ledcChannel = 0, uint8_t resolutionBits = 10);

    void begin();

    // Clamped to the board's practical range; see .cpp for limits.
    void setFrequencyHz(double hz);
    void setDutyPercent(double percent);

    void start();
    void stop();

    double frequencyHz() const { return frequencyHz_; }
    double dutyPercent() const { return dutyPercent_; }
    bool running() const { return running_; }

private:
    void applyDuty();

    uint8_t outputPin_;
    uint8_t ledcChannel_;
    uint8_t resolutionBits_;
    double frequencyHz_ = 1000.0;
    double dutyPercent_ = 50.0;
    bool running_ = false;
};
