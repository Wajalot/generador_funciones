#include <unity.h>

#include <cstdint>

#include "BurstLogic.h"

namespace {
constexpr uint16_t kLimit = 30000;

// Simulates the PCNT: counts `pulses` rising edges, raising the limit event
// at each wrap and the threshold event when the counter equals the threshold
// (it does so on every lap, like the hardware). Returns the edge number at
// which the burst logic says "finished", or 0 if it never does.
uint64_t finishingEdge(uint32_t requested, uint64_t edgesToSimulate) {
    const BurstPlan plan = planBurst(requested, kLimit);
    uint32_t wraps = 0;
    uint32_t counter = 0;
    for (uint64_t edge = 1; edge <= edgesToSimulate; edge++) {
        counter++;
        bool limitEvent = false;
        if (counter == kLimit) {
            counter = 0;
            wraps++;
            limitEvent = true;
        }
        const bool thresholdEvent = plan.threshold != 0 && counter == plan.threshold;
        if ((limitEvent || thresholdEvent) && burstEventFinishes(plan, wraps, limitEvent, thresholdEvent)) {
            return edge;
        }
    }
    return 0;
}
} // namespace

void test_plan_small_burst() {
    const BurstPlan p = planBurst(450, kLimit);  // about one litre on a YF-S201
    TEST_ASSERT_EQUAL_UINT32(0, p.fullWraps);
    TEST_ASSERT_EQUAL_UINT16(450, p.threshold);
}

void test_plan_exact_wrap() {
    const BurstPlan p = planBurst(60000, kLimit);
    TEST_ASSERT_EQUAL_UINT32(2, p.fullWraps);
    TEST_ASSERT_EQUAL_UINT16(0, p.threshold);
}

void test_plan_million() {
    const BurstPlan p = planBurst(1000000, kLimit);
    TEST_ASSERT_EQUAL_UINT32(33, p.fullWraps);
    TEST_ASSERT_EQUAL_UINT16(10000, p.threshold);
}

void test_finishes_exactly_on_the_nth_edge() {
    TEST_ASSERT_EQUAL_UINT64(1, finishingEdge(1, 10));
    TEST_ASSERT_EQUAL_UINT64(450, finishingEdge(450, 1000));
    TEST_ASSERT_EQUAL_UINT64(29999, finishingEdge(29999, 40000));
    TEST_ASSERT_EQUAL_UINT64(30000, finishingEdge(30000, 40000));
    TEST_ASSERT_EQUAL_UINT64(30001, finishingEdge(30001, 40000));
    TEST_ASSERT_EQUAL_UINT64(60000, finishingEdge(60000, 70000));
    // The threshold event repeats on every lap; only the last lap counts.
    TEST_ASSERT_EQUAL_UINT64(1000000, finishingEdge(1000000, 1100000));
}

void test_pulses_counted() {
    TEST_ASSERT_EQUAL_UINT64(0, burstPulses(0, 0, kLimit));
    TEST_ASSERT_EQUAL_UINT64(450, burstPulses(0, 450, kLimit));
    TEST_ASSERT_EQUAL_UINT64(1000000, burstPulses(33, 10000, kLimit));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_plan_small_burst);
    RUN_TEST(test_plan_exact_wrap);
    RUN_TEST(test_plan_million);
    RUN_TEST(test_finishes_exactly_on_the_nth_edge);
    RUN_TEST(test_pulses_counted);
    return UNITY_END();
}
