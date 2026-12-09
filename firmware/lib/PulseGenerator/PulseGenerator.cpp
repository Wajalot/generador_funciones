#include "PulseGenerator.h"

#include <algorithm>

#include <driver/ledc.h>

namespace {
constexpr ledc_mode_t kMode = LEDC_HIGH_SPEED_MODE;
constexpr ledc_timer_t kTimer = LEDC_TIMER_0;
constexpr ledc_channel_t kChannel = LEDC_CHANNEL_0;
constexpr double kInitialFrequencyHz = 1000.0;
} // namespace

PulseGenerator::PulseGenerator(uint8_t outputPin) : outputPin_(outputPin) {}

bool PulseGenerator::begin() {
    // ledc_timer_config() initialises the driver with any valid setting; the
    // real divider/resolution are then written by setFrequencyHz() through
    // ledc_timer_set(), which takes the fractional divider directly.
    ledc_timer_config_t timer = {};
    timer.speed_mode = kMode;
    timer.duty_resolution = LEDC_TIMER_10_BIT;
    timer.timer_num = kTimer;
    timer.freq_hz = 1000;
    timer.clk_cfg = LEDC_USE_APB_CLK;
    if (ledc_timer_config(&timer) != ESP_OK) return false;

    ledc_channel_config_t channel = {};
    channel.gpio_num = outputPin_;
    channel.speed_mode = kMode;
    channel.channel = kChannel;
    channel.intr_type = LEDC_INTR_DISABLE;
    channel.timer_sel = kTimer;
    channel.duty = 0;
    channel.hpoint = 0;
    if (ledc_channel_config(&channel) != ESP_OK) return false;

    stop();
    return setFrequencyHz(kInitialFrequencyHz);
}

bool PulseGenerator::setFrequencyHz(double hz) {
    const LedcPlan plan = planLedc(std::clamp(hz, kMinFrequencyHz, kMaxFrequencyHz));
    if (!plan.ok) return false;
    if (ledc_timer_set(kMode, kTimer, plan.divider, plan.bits, LEDC_APB_CLK) != ESP_OK) return false;
    plan_ = plan;
    applyDuty();  // duty counts depend on the resolution, which may have changed
    // Restart the period: otherwise, at low frequencies, the counter could be
    // left beyond the new range and the change would take a long time to show.
    ledc_timer_rst(kMode, kTimer);
    return true;
}

void PulseGenerator::setDutyPercent(double percent) {
    requestedDutyPercent_ = std::clamp(percent, 0.0, 100.0);
    applyDuty();
}

double PulseGenerator::dutyPercent() const {
    return dutyPercentFromCounts(dutyCounts(requestedDutyPercent_, plan_.bits), plan_.bits);
}

void PulseGenerator::start() {
    running_ = true;
    applyDuty();
    ledc_timer_rst(kMode, kTimer);
}

void PulseGenerator::stop() {
    running_ = false;
    // Unlike writing duty 0 (latched at the end of the period, up to 10 s at
    // 0.1 Hz), ledc_stop() forces the idle level right away.
    ledc_stop(kMode, kChannel, 0);
}

void PulseGenerator::applyDuty() {
    if (!running_) return;  // output is idle; duty is applied on start()
    ledc_set_duty(kMode, kChannel, dutyCounts(requestedDutyPercent_, plan_.bits));
    ledc_update_duty(kMode, kChannel);
}
