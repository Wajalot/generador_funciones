#include "PulseCounter.h"

#include <algorithm>

#include <driver/gpio.h>
#include <driver/mcpwm.h>
#include <driver/pcnt.h>
#include <esp_attr.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <hal/mcpwm_ll.h>
#include <soc/mcpwm_struct.h>
#include <soc/pcnt_struct.h>
#include <soc/rtc.h>

#include "PcntService.h"

namespace {

constexpr pcnt_unit_t kPcntUnit = PCNT_UNIT_0;
constexpr int16_t kPcntLimit = 30000;        // the counter wraps to 0 here; the ISR adds it up
constexpr uint16_t kPcntFilterTicks = 10;    // ignore glitches under 125 ns (APB cycles)

constexpr mcpwm_unit_t kCapUnit = MCPWM_UNIT_0;
constexpr mcpwm_capture_channel_id_t kCapChannel = MCPWM_SELECT_CAP0;
constexpr int kCapIndex = 0;
constexpr uint32_t kCapIntBit = 1u << (27 + kCapIndex);  // cap0_int_* in the MCPWM registers

constexpr int64_t kTickUs = 100000;          // prescaler check
constexpr int64_t kWindowUs = 1000000;       // measurement window (gate)
constexpr int64_t kLongGapUs = 30000000;     // below one wrap of the 32-bit capture timer (~53.7 s)
constexpr uint32_t kStormCapturesPerTick = 4000;  // 40 000 captures/s: cut the interrupt

// State shared with the interrupts.
struct Shared {
    portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
    EdgeTimer edges;
    uint64_t overflow = 0;          // counts added by the PCNT limit interrupt
    int64_t lastCaptureUs = 0;
    uint32_t capturesThisTick = 0;
    bool overrun = false;           // the capture interrupt cut itself off
};
Shared shared;

void IRAM_ATTR onPcntLimit(void*) {
    portENTER_CRITICAL_ISR(&shared.mux);
    shared.overflow += kPcntLimit;
    portEXIT_CRITICAL_ISR(&shared.mux);
}

bool IRAM_ATTR onCapture(mcpwm_unit_t, mcpwm_capture_channel_id_t, const cap_event_data_t* edata, void*) {
    const int64_t nowUs = esp_timer_get_time();
    portENTER_CRITICAL_ISR(&shared.mux);
    if (++shared.capturesThisTick > kStormCapturesPerTick) {
        // A fast signal arrived before update() could raise the prescaler:
        // stop the capture interrupts so they cannot starve the CPU.
        // update() re-arms them with the right prescaler.
        MCPWM0.int_ena.val &= ~kCapIntBit;
        shared.overrun = true;
    } else {
        if (nowUs - shared.lastCaptureUs > kLongGapUs) {
            shared.edges.restart();  // the timer may have wrapped more than once
        }
        shared.lastCaptureUs = nowUs;
        if (edata->cap_edge == MCPWM_POS_EDGE) {
            shared.edges.onRise(edata->cap_value);
        } else {
            shared.edges.onFall(edata->cap_value);
        }
    }
    portEXIT_CRITICAL_ISR(&shared.mux);
    return false;
}

} // namespace

PulseCounter::PulseCounter(uint8_t inputPin) : pin_(inputPin) {}

bool PulseCounter::begin() {
    tickHz_ = static_cast<double>(rtc_clk_apb_freq_get());

    // Total: PCNT counts rising edges only.
    pcnt_config_t pcnt = {};
    pcnt.pulse_gpio_num = pin_;
    pcnt.ctrl_gpio_num = PCNT_PIN_NOT_USED;
    pcnt.lctrl_mode = PCNT_MODE_KEEP;
    pcnt.hctrl_mode = PCNT_MODE_KEEP;
    pcnt.pos_mode = PCNT_COUNT_INC;
    pcnt.neg_mode = PCNT_COUNT_DIS;
    pcnt.counter_h_lim = kPcntLimit;
    pcnt.counter_l_lim = -10;  // never reached: it only counts up
    pcnt.unit = kPcntUnit;
    pcnt.channel = PCNT_CHANNEL_0;
    if (pcnt_unit_config(&pcnt) != ESP_OK) return false;

    pcnt_set_filter_value(kPcntUnit, kPcntFilterTicks);
    pcnt_filter_enable(kPcntUnit);
    pcnt_event_disable(kPcntUnit, PCNT_EVT_L_LIM);
    pcnt_event_disable(kPcntUnit, PCNT_EVT_ZERO);
    pcnt_event_disable(kPcntUnit, PCNT_EVT_THRES_0);
    pcnt_event_disable(kPcntUnit, PCNT_EVT_THRES_1);
    pcnt_event_enable(kPcntUnit, PCNT_EVT_H_LIM);
    pcnt_counter_pause(kPcntUnit);
    pcnt_counter_clear(kPcntUnit);

    if (!ensurePcntIsrService()) return false;
    if (pcnt_isr_handler_add(kPcntUnit, onPcntLimit, nullptr) != ESP_OK) return false;
    pcnt_intr_enable(kPcntUnit);
    pcnt_counter_resume(kPcntUnit);

    // Frequency and duty: capture timestamps of the edges on the same pin.
    if (mcpwm_gpio_init(kCapUnit, MCPWM_CAP_0, pin_) != ESP_OK) return false;
    mcpwm_capture_config_t cap = {};
    cap.cap_edge = MCPWM_BOTH_EDGE;
    cap.cap_prescale = 1;
    cap.capture_cb = onCapture;
    cap.user_data = nullptr;
    if (mcpwm_capture_enable_channel(kCapUnit, kCapChannel, &cap) != ESP_OK) return false;

    prescale_ = 1;
    const int64_t now = esp_timer_get_time();
    lastTickUs_ = now;
    windowStartUs_ = now;
    lastTickTotal_ = total();
    return true;
}

uint64_t PulseCounter::total() {
    // Runs on the same core as the PCNT interrupt, so inside the critical
    // section the interrupt cannot run. If the counter has just wrapped and
    // its interrupt is still pending, the overflow is not added yet: add it
    // here. A small count tells that the wrap came before the read.
    portENTER_CRITICAL(&shared.mux);
    uint64_t overflow = shared.overflow;
    int16_t count = 0;
    pcnt_get_counter_value(kPcntUnit, &count);
    const bool wrapPending = (PCNT.int_st.val & (1u << kPcntUnit)) != 0;
    portEXIT_CRITICAL(&shared.mux);

    if (wrapPending && count < kPcntLimit / 2) overflow += kPcntLimit;
    return overflow + static_cast<uint64_t>(count < 0 ? 0 : count);
}

void PulseCounter::clear() {
    portENTER_CRITICAL(&shared.mux);
    pcnt_counter_clear(kPcntUnit);
    PCNT.int_clr.val = 1u << kPcntUnit;  // drop a wrap that has not been added yet
    shared.overflow = 0;
    portEXIT_CRITICAL(&shared.mux);
    lastTickTotal_ = 0;
}

bool PulseCounter::level() const {
    return gpio_get_level(static_cast<gpio_num_t>(pin_)) != 0;
}

void PulseCounter::applyPrescale(uint32_t prescale) {
    portENTER_CRITICAL(&shared.mux);
    // Not mcpwm_ll_capture_set_prescale(): it writes prescale - 1, which the
    // hardware takes as every 2·(prescale - 1) edges (see capturePrescaleField).
    HAL_FORCE_MODIFY_U32_REG_FIELD(MCPWM0.cap_chn_cfg[kCapIndex], capn_prescale, capturePrescaleField(prescale));
    // Both edges (duty) only without prescaler; the prescaler counts rising edges.
    mcpwm_ll_capture_enable_negedge(&MCPWM0, kCapIndex, prescale == 1);
    shared.edges.restart();  // the next interval must start on a capture made with the new setting
    shared.overrun = false;
    shared.capturesThisTick = 0;
    MCPWM0.int_clr.val = kCapIntBit;
    MCPWM0.int_ena.val |= kCapIntBit;
    portEXIT_CRITICAL(&shared.mux);
    prescale_ = prescale;
    windowStartUs_ = esp_timer_get_time();
}

void PulseCounter::update() {
    const int64_t now = esp_timer_get_time();

    if (now - lastTickUs_ >= kTickUs) {
        const int64_t dt = now - lastTickUs_;
        lastTickUs_ = now;

        // Rate from the PCNT total: it sees every edge whatever the prescaler.
        const uint64_t t = total();
        const double estimatedHz = t >= lastTickTotal_ ? static_cast<double>(t - lastTickTotal_) * 1e6 / dt : 0.0;
        lastTickTotal_ = t;

        bool overrun = false;
        portENTER_CRITICAL(&shared.mux);
        overrun = shared.overrun;
        shared.capturesThisTick = 0;
        portEXIT_CRITICAL(&shared.mux);

        uint32_t wanted = choosePrescale(estimatedHz, prescale_);
        if (estimatedHz == 0.0 && !last_.valid) {
            wanted = 1;  // no signal: be ready for a slow one, with duty
        }
        if (wanted != prescale_ || overrun) {
            applyPrescale(wanted);
        }
    }

    if (now - windowStartUs_ >= kWindowUs) {
        windowStartUs_ = now;
        CounterWindow window;
        bool got = false;
        portENTER_CRITICAL(&shared.mux);
        // Below one period per window, keep accumulating until a full
        // interval is in: the window then simply lasts longer.
        if (shared.edges.pendingIntervals() > 0) {
            window = shared.edges.take();
            got = true;
        }
        const int64_t lastCaptureUs = shared.lastCaptureUs;
        portEXIT_CRITICAL(&shared.mux);

        if (got) {
            last_ = keepDuty(last_, measureWindow(window, prescale_, tickHz_), prescale_);
        }

        // No capture for three capture intervals (at least 1.5 s, at most the
        // long-gap limit): the signal is gone.
        int64_t timeoutUs = 1500000;
        if (last_.valid) {
            timeoutUs = std::max<int64_t>(timeoutUs, static_cast<int64_t>(3e6 * last_.periodS * prescale_));
        }
        timeoutUs = std::min<int64_t>(timeoutUs, kLongGapUs);
        if (now - lastCaptureUs > timeoutUs) {
            last_ = CounterMeasurement{};
        }
    }
}
