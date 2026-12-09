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

void test_lead_by_frequency() {
    TEST_ASSERT_EQUAL_UINT32(0, burstLead(1.0 / 0.1));     // 0.1 Hz
    TEST_ASSERT_EQUAL_UINT32(0, burstLead(1.0 / 1000));    // 1 kHz: a whole millisecond
    TEST_ASSERT_EQUAL_UINT32(0, burstLead(1.0 / 9999));    // just under 10 kHz
    TEST_ASSERT_EQUAL_UINT32(1, burstLead(1.0 / 10001));   // just over: 1 x 99.99 us
    TEST_ASSERT_EQUAL_UINT32(1, burstLead(1.0 / 20000));   // 1 x 50 us
    TEST_ASSERT_EQUAL_UINT32(2, burstLead(1.0 / 25000));   // 2 x 40 us
    TEST_ASSERT_EQUAL_UINT32(2, burstLead(1.0 / 40000));   // 2 x 25 us
    TEST_ASSERT_EQUAL_UINT32(0, burstLead(0.0));
    TEST_ASSERT_EQUAL_UINT32(0, burstLead(-1.0));
}

void test_wait_steps() {
    // Waiting for pulse 450 from pulse 448 (lead 2).
    TEST_ASSERT(burstWaitStep(448, 450, 2, kLimit) == BurstWait::Wait);
    TEST_ASSERT(burstWaitStep(449, 450, 2, kLimit) == BurstWait::Wait);
    TEST_ASSERT(burstWaitStep(450, 450, 2, kLimit) == BurstWait::Cut);
    TEST_ASSERT(burstWaitStep(451, 450, 2, kLimit) == BurstWait::Late);
    // Lead 0: the interrupt comes on pulse N itself.
    TEST_ASSERT(burstWaitStep(450, 450, 0, kLimit) == BurstWait::Cut);
    TEST_ASSERT(burstWaitStep(451, 450, 0, kLimit) == BurstWait::Late);
    // Across a wrap: N = 30001 (target 1) from pulse 29999.
    TEST_ASSERT(burstWaitStep(29999, 1, 2, kLimit) == BurstWait::Wait);
    TEST_ASSERT(burstWaitStep(0, 1, 2, kLimit) == BurstWait::Wait);
    TEST_ASSERT(burstWaitStep(1, 1, 2, kLimit) == BurstWait::Cut);
    TEST_ASSERT(burstWaitStep(2, 1, 2, kLimit) == BurstWait::Late);
    // N = 60000 (target 0): pulse N shows as 0 on the counter.
    TEST_ASSERT(burstWaitStep(29998, 0, 2, kLimit) == BurstWait::Wait);
    TEST_ASSERT(burstWaitStep(29999, 0, 2, kLimit) == BurstWait::Wait);
    TEST_ASSERT(burstWaitStep(0, 0, 2, kLimit) == BurstWait::Cut);
    TEST_ASSERT(burstWaitStep(1, 0, 2, kLimit) == BurstWait::Late);
}

namespace {
// The whole cut: arm on pulse N - lead (as the firmware does), then look at
// the counter after every edge. Returns the edge on which it cuts, or 0.
uint64_t cuttingEdge(uint32_t pulses, uint32_t lead) {
    const uint32_t arming = pulses - lead;
    if (finishingEdge(arming, arming) != arming) return 0;
    const uint16_t target = static_cast<uint16_t>(pulses % kLimit);
    for (uint64_t edge = arming; edge <= pulses + 2; edge++) {
        const uint16_t counter = static_cast<uint16_t>(edge % kLimit);
        const BurstWait step = burstWaitStep(counter, target, lead, kLimit);
        if (step == BurstWait::Cut) return edge;
        if (step == BurstWait::Late) return 0;
    }
    return 0;
}
} // namespace

void test_cuts_exactly_on_the_nth_edge() {
    const uint32_t counts[] = {3, 450, 1000, 29999, 30000, 30001, 30002, 60000, 100000, 1000000};
    for (uint32_t lead = 0; lead <= 2; lead++) {
        for (uint32_t n : counts) {
            TEST_ASSERT_EQUAL_UINT64(n, cuttingEdge(n, lead));
        }
    }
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
    RUN_TEST(test_lead_by_frequency);
    RUN_TEST(test_wait_steps);
    RUN_TEST(test_cuts_exactly_on_the_nth_edge);
    RUN_TEST(test_pulses_counted);
    return UNITY_END();
}
