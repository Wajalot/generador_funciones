#include "PulseGenerator.h"

#include <algorithm>
#include <type_traits>

#include <driver/ledc.h>
#include <driver/pcnt.h>
#include <esp32-hal-cpu.h>
#include <esp_attr.h>
#include <esp_rom_gpio.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <hal/cpu_hal.h>
#include <soc/gpio_periph.h>
#include <soc/gpio_sig_map.h>
#include <soc/gpio_struct.h>
#include <soc/io_mux_reg.h>
#include <soc/ledc_struct.h>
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

// Longest wait for a duty to load when starting: 2^20 ticks at 80 MHz are
// 13.1 ms.
constexpr int64_t kDutyLoadTimeoutUs = 20000;

// The LEDC timer configuration register, as a plain (non-volatile) value.
using TimerConf = std::remove_cv_t<std::remove_reference_t<decltype(LEDC.timer_group[0].timer[0].conf)>>;

// State shared with the burst interrupt (in DRAM: the interrupt runs from IRAM).
struct BurstState {
    portMUX_TYPE mux = portMUX_INITIALIZER_UNLOCKED;
    bool active = false;  // a burst is running
    bool armed = false;   // the interrupt cuts it (false: startBurst() cuts it itself)
    bool cut = false;     // duty 0 is latched after pulse N, or the output was stopped
    uint32_t wraps = 0;
    BurstPlan plan;       // event of the arming pulse, N - lead
    uint16_t target = 0;  // counter value once pulse N has started (N % limit)
    uint32_t lead = 0;
    uint32_t waitCycles = 0;  // CPU cycles after which the wait for pulse N gives up
    int64_t cutUs = 0;
};
BurstState burst;

// LEDC registers written directly, as hal/ledc_ll.h does (that header does not
// build as C++). The driver calls run from flash and took 12-20 us (measured
// on 09/12/2026): too slow within a 25 us period.

// New duty, latched at the next timer overflow. The same writes as
// ledc_set_duty() + ledc_update_duty() (read from the driver's disassembly on
// 09/12/2026: increase 1, num 0, cycle 0, scale 0), without enabling the
// output. Not num 1 / cycle 1: that leaves a fade step pending for a cycle,
// and the hardware drops a duty_start written meanwhile (BURST 1 lost its cut).
IRAM_ATTR void writeDuty(uint32_t counts) {
    auto& ch = LEDC.channel_group[kMode].channel[kChannel];
    ch.duty.duty = counts << 4;  // integer part; the low 4 bits are a fraction
    ch.conf1.duty_inc = 1;       // no fade
    ch.conf1.duty_num = 0;
    ch.conf1.duty_cycle = 0;
    ch.conf1.duty_scale = 0;
    ch.conf1.duty_start = 1;
}

// Duty 0 from the next period on: the burst cut. Output enable first, then
// the duty, in the driver's order.
IRAM_ATTR void writeDutyZero() {
    LEDC.channel_group[kMode].channel[kChannel].conf0.sig_out_en = 1;
    writeDuty(0);
}

// Starting the output on a fresh period, with the first pulse at once and
// whole, takes two steps, because of how the LEDC behaves (all checked on the
// board on 09/12/2026):
// - A new duty only loads on a timer overflow; a timer reset does not load
//   it. After a burst cut (duty 0) or at power-up, the first period came out
//   empty: up to 10 s late at 0.1 Hz.
// - The end of the pulse is worked out when the duty loads, with the timer's
//   resolution at that moment: loading it through another, faster timer left
//   the first pulse a sliver. A resolution change only applies on an overflow;
//   a divider change applies at once.
// - With the output on, an overflow between the duty and the timer reset
//   stretched the first pulse by up to a period (seen at 40 kHz).
// So: (1) with the pin taken off the LEDC (driven low as a plain GPIO), the
// timer counts from 0 at 80 MHz with its own resolution until its overflow
// loads the duty: 2^bits ticks, 13 ms at most (20 bits); then it gets its
// divider back and stays held at 0. (2) With interrupts off, the pin goes back
// to the LEDC and the timer is released: the pulse starts there and then.

struct FreshStart {
    uint32_t timerConf = 0;  // the timer's own configuration, not held
    uint32_t pinRoute = 0;   // the pin's GPIO matrix output setting (the LEDC)
    bool loaded = false;     // the overflow loaded the duty (it always should)
};

// Step 1. Task context, interrupts on.
FreshStart loadDutyDetached(uint8_t pin, uint32_t counts) {
    auto& ch = LEDC.channel_group[kMode].channel[kChannel];
    auto& timer = LEDC.timer_group[kMode].timer[kTimer];
    FreshStart fs;
    fs.pinRoute = GPIO.func_out_sel_cfg[pin].val;
    if (pin < 32) {
        GPIO.out_w1tc = 1u << pin;
    } else {
        GPIO.out1_w1tc.val = 1u << (pin - 32);
    }
    esp_rom_gpio_connect_out_signal(pin, SIG_GPIO_OUT_IDX, false, false);

    ch.conf0.sig_out_en = 1;
    writeDuty(counts);

    TimerConf own;
    own.val = timer.conf.val;
    own.rst = 0;
    fs.timerConf = own.val;
    TimerConf fast = own;
    fast.clock_divider = 256;  // 1.0 (8 fraction bits): 80 MHz
    fast.pause = 0;
    TimerConf fastHeld = fast;
    fastHeld.rst = 1;
    TimerConf held = own;
    held.rst = 1;

    timer.conf.val = fastHeld.val;  // count from 0
    timer.conf.val = fast.val;
    // duty_start clears itself when the duty loads.
    const int64_t deadline = esp_timer_get_time() + kDutyLoadTimeoutUs;
    while (!(fs.loaded = ch.conf1.duty_start == 0 && (ch.duty_rd.duty_read >> 4) == counts) &&
           esp_timer_get_time() < deadline) {
    }
    timer.conf.val = held.val;  // own divider back, held at 0
    return fs;
}

// Step 2. Task context, interrupts off. The counter sits at 0, where the pulse
// begins (hpoint 0): the pin goes high as it returns to the LEDC and the timer
// runs one register write later.
//
// In IRAM, and not inlined into its flash callers: a flash cache miss between
// the two writes stalls the CPU for microseconds with the pin already high,
// and the first pulse comes out that much longer. It happened once the screen
// code pushed this path out of the cache: +4 us at 33-40 kHz (10/12/2026).
IRAM_ATTR __attribute__((noinline)) void releaseOutput(uint8_t pin, const FreshStart& fs) {
    GPIO.func_out_sel_cfg[pin].val = fs.pinRoute;
    LEDC.timer_group[kMode].timer[kTimer].conf.val = fs.timerConf;
}

// Watches the counter until pulse N starts and writes duty 0 right then, so
// it is latched within pulse N's period. With interrupts off: at most `lead`
// periods (about 50 us), or up to `waitCycles` if the output were not running.
IRAM_ATTR void cutOnPulseN() {
    const uint32_t start = cpu_hal_get_cycle_count();
    while (burstWaitStep(static_cast<uint16_t>(PCNT.cnt_unit[kBurstUnit].cnt_val), burst.target, burst.lead,
                         kBurstLimit) == BurstWait::Wait &&
           cpu_hal_get_cycle_count() - start < burst.waitCycles) {
    }
    writeDutyZero();  // a Late burst has N+1 pulses: the readback count (PULSES) shows it
    burst.cut = true;
    burst.cutUs = esp_timer_get_time();
}

// Runs from the PCNT interrupt service, installed in IRAM (see PcntService.h):
// no flash code, no driver calls, only registers and DRAM.
IRAM_ATTR void onBurstEvent(void*) {
    const bool limitEvent = PCNT.status_unit[kBurstUnit].h_lim_lat;
    const bool thresholdEvent = PCNT.status_unit[kBurstUnit].thres0_lat;
    portENTER_CRITICAL_ISR(&burst.mux);
    if (burst.active) {
        // Wraps count even after the cut: one can happen while waiting for pulse N.
        if (limitEvent) burst.wraps++;
        if (burst.armed && !burst.cut && burstEventFinishes(burst.plan, burst.wraps, limitEvent, thresholdEvent)) {
            cutOnPulseN();
        }
    }
    portEXIT_CRITICAL_ISR(&burst.mux);
}

// Pulses counted by the readback unit. Called from the loop task, on the
// same core as the PCNT interrupt: inside the critical section the interrupt
// cannot run, so a wrap still pending is added here (a small count tells the
// wrap came before the read). The lock is recursive: callers may hold it.
uint64_t readBurstCount() {
    portENTER_CRITICAL(&burst.mux);
    uint32_t wraps = burst.wraps;
    const int16_t count = static_cast<int16_t>(PCNT.cnt_unit[kBurstUnit].cnt_val);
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

BurstStart PulseGenerator::startBurst(uint32_t pulses) {
    const uint32_t counts = dutyCounts(requestedDutyPercent_, plan_.bits);
    if (pulses == 0 || counts == 0 || counts >= (1u << plan_.bits)) {
        return BurstStart::NoEdges;  // flat output: no edges to count
    }

    stop();  // output low; ends any previous burst

    // Arm the interrupt `lead` pulses before N (see BurstLogic.h). A burst no
    // longer than the lead (a couple of pulses above 10 kHz) is cut from here.
    const double periodS = 1.0 / plan_.actualHz;
    const uint32_t lead = burstLead(periodS);
    const bool armed = pulses > lead;
    const BurstPlan plan = planBurst(armed ? pulses - lead : 0, kBurstLimit);
    pcnt_counter_pause(kBurstUnit);
    if (armed && plan.threshold != 0) {
        pcnt_set_event_value(kBurstUnit, PCNT_EVT_THRES_0, static_cast<int16_t>(plan.threshold));
        pcnt_event_enable(kBurstUnit, PCNT_EVT_THRES_0);
    } else {
        pcnt_event_disable(kBurstUnit, PCNT_EVT_THRES_0);
    }
    pcnt_counter_clear(kBurstUnit);

    portENTER_CRITICAL(&burst.mux);
    PCNT.int_clr.val = 1u << kBurstUnit;  // drop an event left from before
    burst.plan = plan;
    burst.target = static_cast<uint16_t>(pulses % kBurstLimit);
    burst.lead = lead;
    // Waiting longer than lead + 2 periods means the output is not running.
    burst.waitCycles = static_cast<uint32_t>(std::min((lead + 2) * periodS * getCpuFrequencyMhz() * 1e6, 4e9));
    burst.wraps = 0;
    burst.cut = false;
    burst.armed = armed;
    burst.active = true;
    portEXIT_CRITICAL(&burst.mux);
    burstRequested_ = pulses;
    lastBurstEmitted_ = 0;
    pcnt_counter_resume(kBurstUnit);

    // Same as start(), without cancelling the burst just armed. A burst no
    // longer than the lead keeps interrupts off from the first pulse to pulse
    // N: at most `lead` periods, about 50 us.
    running_ = true;
    const FreshStart fs = loadDutyDetached(outputPin_, counts);
    portENTER_CRITICAL(&burst.mux);
    releaseOutput(outputPin_, fs);
    if (!armed) cutOnPulseN();
    portEXIT_CRITICAL(&burst.mux);
    return fs.loaded ? BurstStart::Ok : BurstStart::DutyNotLoaded;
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
    // Read the count before letting go: once inactive, the interrupt would
    // drop a wrap still pending.
    portENTER_CRITICAL(&burst.mux);
    const bool wasActive = burst.active;
    const uint64_t emitted = wasActive ? readBurstCount() : 0;
    burst.active = false;
    burst.cut = false;
    portEXIT_CRITICAL(&burst.mux);
    if (wasActive) {
        lastBurstEmitted_ = emitted;
    }
}

bool PulseGenerator::burstActive() const {
    portENTER_CRITICAL(&burst.mux);
    const bool active = burst.active;
    portEXIT_CRITICAL(&burst.mux);
    return active;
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

bool PulseGenerator::start() {
    const bool wasRunning = running_;
    endBurst();  // continuous output from now on
    running_ = true;
    if (wasRunning) {
        // Already on (continuous, or a burst turned continuous): keep the
        // phase. Turning the output off and on would add a glitch and an edge.
        applyDuty();
        return true;
    }
    const FreshStart fs = loadDutyDetached(outputPin_, dutyCounts(requestedDutyPercent_, plan_.bits));
    portENTER_CRITICAL(&burst.mux);
    releaseOutput(outputPin_, fs);
    portEXIT_CRITICAL(&burst.mux);
    return fs.loaded;
}

void PulseGenerator::stop() {
    running_ = false;
    // Unlike writing duty 0 (latched at the end of the period, up to 10 s at
    // 0.1 Hz), ledc_stop() forces the idle level right away. Marking the burst
    // as cut in the same critical section keeps its interrupt from turning
    // the output back on afterwards.
    portENTER_CRITICAL(&burst.mux);
    ledc_stop(kMode, kChannel, 0);
    if (burst.active) burst.cut = true;
    portEXIT_CRITICAL(&burst.mux);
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
