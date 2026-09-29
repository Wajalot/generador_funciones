#include "PulseGenerator.h"

#include <Arduino.h>
#include <algorithm>

namespace {
// LEDC on the ESP32-S3 (APB clock derived) tops out well above what any of
// this project's circuits need. 1 Hz .. 40 kHz covers flow pulses (YF-S201 /
// FS400A) and RC-filter/Schmitt trigger testing with headroom.
constexpr double kMinFrequencyHz = 1.0;
constexpr double kMaxFrequencyHz = 40000.0;
} // namespace

PulseGenerator::PulseGenerator(uint8_t outputPin, uint8_t ledcChannel, uint8_t resolutionBits)
    : outputPin_(outputPin), ledcChannel_(ledcChannel), resolutionBits_(resolutionBits) {}

void PulseGenerator::begin() {
    ledcSetup(ledcChannel_, static_cast<uint32_t>(frequencyHz_), resolutionBits_);
    ledcAttachPin(outputPin_, ledcChannel_);
    applyDuty();
    stop();
}

void PulseGenerator::setFrequencyHz(double hz) {
    frequencyHz_ = std::clamp(hz, kMinFrequencyHz, kMaxFrequencyHz);
    ledcChangeFrequency(ledcChannel_, static_cast<uint32_t>(frequencyHz_), resolutionBits_);
}

void PulseGenerator::setDutyPercent(double percent) {
    dutyPercent_ = std::clamp(percent, 0.0, 100.0);
    if (running_) applyDuty();
}

void PulseGenerator::start() {
    running_ = true;
    applyDuty();
}

void PulseGenerator::stop() {
    running_ = false;
    ledcWrite(ledcChannel_, 0);
}

void PulseGenerator::applyDuty() {
    const uint32_t maxDuty = (1u << resolutionBits_) - 1u;
    const uint32_t duty = static_cast<uint32_t>((dutyPercent_ / 100.0) * maxDuty);
    ledcWrite(ledcChannel_, duty);
}
