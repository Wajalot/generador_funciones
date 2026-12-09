#include "PulseGenerator.h"

#include <algorithm>

#include <driver/ledc.h>
#include <driver/pcnt.h>
#include <esp_rom_gpio.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <soc/gpio_periph.h>
#include <soc/gpio_sig_map.h>
#include <soc/io_mux_reg.h>
#include <soc/pcnt_struct.h>

#include "BurstLogic.h"
#include "PcntService.h"

namespace {
constexpr ledc_mode_t kMode = LEDC_HIGH_SPEED_MODE;
constexpr ledc_timer_t kTimer = LEDC_TIMER_0;
constexpr ledc_channel_t kChannel = LEDC_CHANNEL_0;
constexpr double kInitialFrequencyHz = 1000.0;

// Burst readback: PCNT unit 1 (unit 0 is the counter input), channel 0.
constexpr pcnt_unit_t kBurstUnit = PCNT_UNIT_1;
constexpr uint32_t kBurstPulseSignal = PCNT_SIG_CH0_IN1_IDX;
constexpr uint16_t kBurstLimit = 30000;      // 16-bit counter wraps to 0 here
constexpr uint16_t kBurstFilterTicks = 10;   // ignore glitches under 125 ns

// State shared with the burst interrupt.
struct BurstState {
    portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
    bool active = false;  // a burst is running
    bool cut = false;     // pulse N has started; duty 0 is latched for the next period
    uint32_t wraps = 0;
    BurstPlan plan;
    int64_t cutUs = 0;
};
BurstState burst;

// Runs from the PCNT interrupt service, which is not in IRAM (installed
// without ESP_INTR_FLAG_IRAM), so it may call the LEDC driver.
void onBurstEvent(void*) {
    const bool limitEvent = PCNT.status_unit[kBurstUnit].h_lim_lat;
    const bool thresholdEvent = PCNT.status_unit[kBurstUnit].thres0_lat;
    portENTER_CRITICAL_ISR(&burst.mux);
    if (burst.active && !burst.cut) {
        if (limitEvent) burst.wraps++;
        if (burstEventFinishes(burst.plan, burst.wraps, limitEvent, thresholdEvent)) {
            // Pulse N has just started and finishes normally; duty 0 takes
            // over at the end of its period, so there is no pulse N+1.
            ledc_set_duty(kMode, kChannel, 0);
            ledc_update_duty(kMode, kChannel);
            burst.cut = true;
            burst.cutUs = esp_timer_get_time();
        }
    }
    portEXIT_CRITICAL_ISR(&burst.mux);
}

// Pulses counted by the readback unit. Called from the loop task, on the
// same core as the PCNT interrupt: inside the critical section the interrupt
// cannot run, so a wrap still pending is added here (a small count tells the
// wrap came before the read).
uint64_t readBurstCount() {
    portENTER_CRITICAL(&burst.mux);
    uint32_t wraps = burst.wraps;
    int16_t count = 0;
    pcnt_get_counter_value(kBurstUnit, &count);
    const bool wrapPending = (PCNT.int_st.val & (1u << kBurstUnit)) != 0 && PCNT.status_unit[kBurstUnit].h_lim_lat;
    portEXIT_CRITICAL(&burst.mux);
    if (wrapPending && count < kBurstLimit / 2) wraps++;
    return burstPulses(wraps, count, kBurstLimit);
}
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
    if (!beginReadback()) return false;
    return setFrequencyHz(kInitialFrequencyHz);
}

bool PulseGenerator::beginReadback() {
    pcnt_config_t cfg = {};
    // The pin is routed by hand below: pcnt_unit_config() would make it an
    // input and cut the LEDC output off.
    cfg.pulse_gpio_num = PCNT_PIN_NOT_USED;
    cfg.ctrl_gpio_num = PCNT_PIN_NOT_USED;
    cfg.lctrl_mode = PCNT_MODE_KEEP;
    cfg.hctrl_mode = PCNT_MODE_KEEP;
    cfg.pos_mode = PCNT_COUNT_INC;
    cfg.neg_mode = PCNT_COUNT_DIS;
    cfg.counter_h_lim = kBurstLimit;
    cfg.counter_l_lim = -10;  // never reached: it only counts up
    cfg.unit = kBurstUnit;
    cfg.channel = PCNT_CHANNEL_0;
    if (pcnt_unit_config(&cfg) != ESP_OK) return false;

    // Read the output pin back: enable its input buffer and route it to the
    // PCNT through the GPIO matrix, leaving the LEDC output as it is.
    PIN_INPUT_ENABLE(GPIO_PIN_MUX_REG[outputPin_]);
    esp_rom_gpio_connect_in_signal(outputPin_, kBurstPulseSignal, false);

    pcnt_set_filter_value(kBurstUnit, kBurstFilterTicks);
    pcnt_filter_enable(kBurstUnit);
    pcnt_event_disable(kBurstUnit, PCNT_EVT_L_LIM);
    pcnt_event_disable(kBurstUnit, PCNT_EVT_ZERO);
    pcnt_event_disable(kBurstUnit, PCNT_EVT_THRES_0);  // set for each burst
    pcnt_event_disable(kBurstUnit, PCNT_EVT_THRES_1);
    pcnt_event_enable(kBurstUnit, PCNT_EVT_H_LIM);
    pcnt_counter_pause(kBurstUnit);
    pcnt_counter_clear(kBurstUnit);

    if (!ensurePcntIsrService()) return false;
    if (pcnt_isr_handler_add(kBurstUnit, onBurstEvent, nullptr) != ESP_OK) return false;
    pcnt_intr_enable(kBurstUnit);
    pcnt_counter_resume(kBurstUnit);
    return true;
}

bool PulseGenerator::startBurst(uint32_t pulses) {
    if (pulses == 0) return false;
    const uint32_t counts = dutyCounts(requestedDutyPercent_, plan_.bits);
    if (counts == 0 || counts >= (1u << plan_.bits)) return false;  // flat output: no edges to count

    stop();  // output low; ends any previous burst

    const BurstPlan plan = planBurst(pulses, kBurstLimit);
    pcnt_counter_pause(kBurstUnit);
    if (plan.threshold != 0) {
        pcnt_set_event_value(kBurstUnit, PCNT_EVT_THRES_0, static_cast<int16_t>(plan.threshold));
        pcnt_event_enable(kBurstUnit, PCNT_EVT_THRES_0);
    } else {
        pcnt_event_disable(kBurstUnit, PCNT_EVT_THRES_0);
    }
    pcnt_counter_clear(kBurstUnit);

    portENTER_CRITICAL(&burst.mux);
    PCNT.int_clr.val = 1u << kBurstUnit;  // drop an event left from before
    burst.plan = plan;
    burst.wraps = 0;
    burst.cut = false;
    burst.active = true;
    portEXIT_CRITICAL(&burst.mux);
    burstRequested_ = pulses;
    lastBurstEmitted_ = 0;
    pcnt_counter_resume(kBurstUnit);

    // Same as start(), without cancelling the burst just armed.
    running_ = true;
    applyDuty();
    ledc_timer_rst(kMode, kTimer);
    return true;
}

void PulseGenerator::update() {
    portENTER_CRITICAL(&burst.mux);
    const bool cut = burst.active && burst.cut;
    const int64_t cutUs = burst.cutUs;
    portEXIT_CRITICAL(&burst.mux);
    if (!cut) return;

    // Pulse N ends within one period of the cut; after that the output is
    // already low (duty 0). Then stop it for good, with 1 ms of margin.
    const int64_t periodUs = static_cast<int64_t>(1e6 / plan_.actualHz);
    if (esp_timer_get_time() - cutUs >= periodUs + 1000) {
        stop();
    }
}

void PulseGenerator::endBurst() {
    portENTER_CRITICAL(&burst.mux);
    const bool wasActive = burst.active;
    burst.active = false;
    burst.cut = false;
    portEXIT_CRITICAL(&burst.mux);
    if (wasActive) {
        lastBurstEmitted_ = readBurstCount();
    }
}

uint64_t PulseGenerator::burstRemaining() const {
    portENTER_CRITICAL(&burst.mux);
    const bool active = burst.active;
    portEXIT_CRITICAL(&burst.mux);
    if (!active) return 0;
    const uint64_t emitted = readBurstCount();
    return emitted >= burstRequested_ ? 0 : burstRequested_ - emitted;
}

uint64_t PulseGenerator::burstEmitted() const {
    portENTER_CRITICAL(&burst.mux);
    const bool active = burst.active;
    portEXIT_CRITICAL(&burst.mux);
    return active ? readBurstCount() : lastBurstEmitted_;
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
    endBurst();  // continuous output from now on
    running_ = true;
    applyDuty();
    ledc_timer_rst(kMode, kTimer);
}

void PulseGenerator::stop() {
    running_ = false;
    // Unlike writing duty 0 (latched at the end of the period, up to 10 s at
    // 0.1 Hz), ledc_stop() forces the idle level right away.
    ledc_stop(kMode, kChannel, 0);
    endBurst();  // after the output is low, so the count is final
}

void PulseGenerator::applyDuty() {
    if (!running_) return;  // output is idle; duty is applied on start()
    const uint32_t counts = dutyCounts(requestedDutyPercent_, plan_.bits);
    // Once a burst has been cut, its duty 0 must stay, whatever changes. The
    // check and the write go in one critical section: the burst interrupt
    // runs on this core, so it cannot cut in between and be overwritten.
    portENTER_CRITICAL(&burst.mux);
    const bool cut = burst.active && burst.cut;
    ledc_set_duty(kMode, kChannel, cut ? 0 : counts);
    ledc_update_duty(kMode, kChannel);
    portEXIT_CRITICAL(&burst.mux);
}
