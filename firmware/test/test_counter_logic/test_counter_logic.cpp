#include <unity.h>

#include <cmath>
#include <cstdint>

#include "CounterLogic.h"

namespace {
constexpr double kTickHz = 80e6;  // APB clock of the ESP32 capture timer

// Feeds an ideal square wave into the timer: `periods` full periods starting
// at tick `start`, with `periodTicks` and `highTicks`, capturing every
// `prescale`-th rising edge and, without prescaler, every falling edge too.
void feedSquare(EdgeTimer& t, uint32_t start, uint32_t periodTicks, uint32_t highTicks,
                uint32_t periods, uint32_t prescale) {
    for (uint32_t i = 0; i <= periods; i++) {
        const uint32_t rise = start + i * periodTicks;  // wraps like the hardware timer
        if (i % prescale == 0) t.onRise(rise);
        if (prescale == 1 && i < periods) t.onFall(rise + highTicks);
    }
}
} // namespace

void test_no_interval_is_not_a_measurement() {
    EdgeTimer t;
    t.onRise(1000);
    const CounterMeasurement m = measureWindow(t.take(), 1, kTickHz);
    TEST_ASSERT_FALSE(m.valid);
    TEST_ASSERT_FALSE(m.dutyValid);
}

void test_1khz_square_with_duty() {
    EdgeTimer t;
    feedSquare(t, 0, 80000, 20000, 1000, 1);  // 1 kHz, 25 %
    const CounterMeasurement m = measureWindow(t.take(), 1, kTickHz);
    TEST_ASSERT_TRUE(m.valid);
    TEST_ASSERT_EQUAL_DOUBLE(1000.0, m.frequencyHz);
    TEST_ASSERT_EQUAL_DOUBLE(0.001, m.periodS);
    TEST_ASSERT_TRUE(m.dutyValid);
    TEST_ASSERT_EQUAL_DOUBLE(25.0, m.dutyPercent);
}

// YF-S201 at 0.1 L/min: 0.75 Hz, the case a gate counter cannot measure.
void test_slow_flow_frequency() {
    EdgeTimer t;
    const uint32_t period = static_cast<uint32_t>(kTickHz / 0.75);  // 106666666 ticks
    feedSquare(t, 12345, period, period / 2, 1, 1);
    const CounterMeasurement m = measureWindow(t.take(), 1, kTickHz);
    TEST_ASSERT_TRUE(m.valid);
    TEST_ASSERT_DOUBLE_WITHIN(1e-6, 0.75, m.frequencyHz);
    TEST_ASSERT_DOUBLE_WITHIN(1e-4, 50.0, m.dutyPercent);
}

// The 32-bit timer wraps every ~53.7 s; an interval across the wrap must
// still come out right.
void test_interval_across_timer_wrap() {
    EdgeTimer t;
    feedSquare(t, 0xFFFFFFFFu - 30000u, 80000, 40000, 3, 1);
    const CounterMeasurement m = measureWindow(t.take(), 1, kTickHz);
    TEST_ASSERT_TRUE(m.valid);
    TEST_ASSERT_EQUAL_DOUBLE(1000.0, m.frequencyHz);
    TEST_ASSERT_EQUAL_DOUBLE(50.0, m.dutyPercent);
}

// With prescaler only every N-th rising edge is captured: the frequency is
// still exact, and there is no duty.
void test_prescaled_40khz() {
    EdgeTimer t;
    feedSquare(t, 777, 2000, 1000, 32 * 100, 32);  // 40 kHz, every 32nd edge
    const CounterMeasurement m = measureWindow(t.take(), 32, kTickHz);
    TEST_ASSERT_TRUE(m.valid);
    TEST_ASSERT_EQUAL_DOUBLE(40000.0, m.frequencyHz);
    TEST_ASSERT_FALSE(m.dutyValid);
}

// take() keeps the last edge: the interval that straddles two windows lands
// in the second one, so no time is lost between windows.
void test_windows_are_contiguous() {
    EdgeTimer t;
    t.onRise(0);
    t.onRise(80000);
    const CounterWindow first = t.take();
    TEST_ASSERT_EQUAL_UINT32(1, first.intervals);
    t.onRise(160000);
    const CounterWindow second = t.take();
    TEST_ASSERT_EQUAL_UINT32(1, second.intervals);
    TEST_ASSERT_EQUAL_UINT64(80000, second.periodTicks);
}

// A falling edge with no rising edge before it (the window opened in the
// middle of a pulse) is not a high time.
void test_fall_without_rise_is_ignored() {
    EdgeTimer t;
    t.onFall(500);
    t.onRise(1000);
    t.onFall(21000);
    t.onRise(81000);
    const CounterWindow w = t.take();
    TEST_ASSERT_EQUAL_UINT32(1, w.highPulses);
    TEST_ASSERT_EQUAL_UINT64(20000, w.highTicks);
}

void test_restart_forgets_the_last_edge() {
    EdgeTimer t;
    t.onRise(0);
    t.restart();
    t.onRise(5000000);  // would be a bogus 62.5 ms interval without the restart
    t.onRise(5080000);
    const CounterWindow w = t.take();
    TEST_ASSERT_EQUAL_UINT32(1, w.intervals);
    TEST_ASSERT_EQUAL_UINT64(80000, w.periodTicks);
}

void test_prescale_goes_up_at_once() {
    TEST_ASSERT_EQUAL_UINT32(1, choosePrescale(1500.0, 1));
    TEST_ASSERT_EQUAL_UINT32(2, choosePrescale(2500.0, 1));
    TEST_ASSERT_EQUAL_UINT32(32, choosePrescale(40000.0, 1));
    TEST_ASSERT_EQUAL_UINT32(256, choosePrescale(1e6, 1));
    TEST_ASSERT_EQUAL_UINT32(256, choosePrescale(40e6, 4));  // capped
}

void test_prescale_comes_down_with_hysteresis() {
    // At 4 and 3 kHz the capture rate is 750/s: not below 2000/4 = 500, so
    // it stays at 4, although 2 would do.
    TEST_ASSERT_EQUAL_UINT32(4, choosePrescale(3000.0, 4));
    // At 32 and 10 kHz: 312/s, below 500; down to 8 (1250/s). From 8 it
    // does not move again at 10 kHz, so there is no flapping.
    TEST_ASSERT_EQUAL_UINT32(8, choosePrescale(10000.0, 32));
    TEST_ASSERT_EQUAL_UINT32(8, choosePrescale(10000.0, 8));
    // At 32 and 1 kHz: 31/s, well below; back to 1 (both edges, duty again).
    TEST_ASSERT_EQUAL_UINT32(1, choosePrescale(1000.0, 32));
}

void test_prescale_register_field() {
    // Measured on the board: field v captures every 2·v edges.
    TEST_ASSERT_EQUAL_UINT32(0, capturePrescaleField(1));    // no prescaler, both edges
    TEST_ASSERT_EQUAL_UINT32(1, capturePrescaleField(2));
    TEST_ASSERT_EQUAL_UINT32(2, capturePrescaleField(4));
    TEST_ASSERT_EQUAL_UINT32(16, capturePrescaleField(32));  // 40 kHz
    TEST_ASSERT_EQUAL_UINT32(128, capturePrescaleField(kMaxCapturePrescale));
    TEST_ASSERT_TRUE(capturePrescaleField(kMaxCapturePrescale) <= 255);  // 8-bit field
    // Every prescaler choosePrescale() can return maps back exactly.
    for (uint32_t n = 2; n <= kMaxCapturePrescale; n *= 2) {
        TEST_ASSERT_EQUAL_UINT32(n, 2 * capturePrescaleField(n));
    }
}

void test_prescale_without_signal_keeps_current() {
    TEST_ASSERT_EQUAL_UINT32(8, choosePrescale(0.0, 8));
    TEST_ASSERT_EQUAL_UINT32(8, choosePrescale(NAN, 8));
    TEST_ASSERT_EQUAL_UINT32(1, choosePrescale(0.0, 0));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_no_interval_is_not_a_measurement);
    RUN_TEST(test_1khz_square_with_duty);
    RUN_TEST(test_slow_flow_frequency);
    RUN_TEST(test_interval_across_timer_wrap);
    RUN_TEST(test_prescaled_40khz);
    RUN_TEST(test_windows_are_contiguous);
    RUN_TEST(test_fall_without_rise_is_ignored);
    RUN_TEST(test_restart_forgets_the_last_edge);
    RUN_TEST(test_prescale_goes_up_at_once);
    RUN_TEST(test_prescale_comes_down_with_hysteresis);
    RUN_TEST(test_prescale_register_field);
    RUN_TEST(test_prescale_without_signal_keeps_current);
    return UNITY_END();
}
