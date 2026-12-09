#include <unity.h>

#include <cmath>
#include <cstdio>

#include "LedcPlanner.h"

namespace {
double relErr(const LedcPlan& p, double target) {
    return std::fabs(p.actualHz - target) / target;
}
} // namespace

void test_1khz_is_exact_with_high_resolution() {
    const LedcPlan p = planLedc(1000.0);
    TEST_ASSERT_TRUE(p.ok);
    TEST_ASSERT_EQUAL_DOUBLE(1000.0, p.actualHz);
    TEST_ASSERT_EQUAL_UINT8(15, p.bits);
    TEST_ASSERT_EQUAL_UINT32(625, p.divider);
}

void test_40khz_is_exact() {
    const LedcPlan p = planLedc(40000.0);
    TEST_ASSERT_TRUE(p.ok);
    TEST_ASSERT_EQUAL_DOUBLE(40000.0, p.actualHz);
    TEST_ASSERT_EQUAL_UINT8(10, p.bits);
}

// YF-S201: ~7.5 Hz per L/min. 5 L/min = 37.5 Hz (the old firmware gave 37 Hz),
// 1 L/min = 7.5 Hz (the old 10-bit setup could not reach it on the S3),
// 0.1 L/min = 0.75 Hz (small leak).
void test_fractional_flow_frequencies() {
    const double cases[] = {37.5, 7.5, 0.75};
    for (double f : cases) {
        const LedcPlan p = planLedc(f);
        TEST_ASSERT_TRUE(p.ok);
        TEST_ASSERT_TRUE(relErr(p, f) <= 2e-5);  // 20 ppm: crystal tolerance territory
        TEST_ASSERT_TRUE(p.bits >= 12);
    }
}

// Requirements over the whole 0.1 Hz .. 40 kHz range (log sweep):
//   up to 1 kHz: frequency error <= 0.02 % and duty resolution >= 11 bits
//   everywhere:  frequency error <= 0.1 %  and duty resolution >= 8 bits
void test_whole_range_requirements() {
    double worstLow = 0.0, worstAll = 0.0;
    uint8_t minBitsLow = 255, minBitsAll = 255;
    for (int i = 0; i <= 2000; ++i) {
        const double f = 0.1 * std::pow(400000.0, i / 2000.0);
        const LedcPlan p = planLedc(f);
        TEST_ASSERT_TRUE_MESSAGE(p.ok, "frequency not reachable");
        const double e = relErr(p, f);
        if (e > worstAll) worstAll = e;
        if (p.bits < minBitsAll) minBitsAll = p.bits;
        if (f <= 1000.0) {
            if (e > worstLow) worstLow = e;
            if (p.bits < minBitsLow) minBitsLow = p.bits;
        }
    }
    std::printf("worst error <=1kHz: %.2e (min bits %u); whole range: %.2e (min bits %u)\n",
                worstLow, minBitsLow, worstAll, minBitsAll);
    TEST_ASSERT_TRUE(worstLow <= 2e-4);
    TEST_ASSERT_TRUE(minBitsLow >= 11);
    TEST_ASSERT_TRUE(worstAll <= 1e-3);
    TEST_ASSERT_TRUE(minBitsAll >= 8);
}

void test_unreachable_or_invalid() {
    TEST_ASSERT_FALSE(planLedc(0.0).ok);
    TEST_ASSERT_FALSE(planLedc(-5.0).ok);
    TEST_ASSERT_FALSE(planLedc(NAN).ok);
    TEST_ASSERT_FALSE(planLedc(INFINITY).ok);
    TEST_ASSERT_FALSE(planLedc(0.05).ok);  // below ~0.075 Hz even at 20 bits
    TEST_ASSERT_FALSE(planLedc(50e6).ok);  // above 40 MHz (1 bit, divider 1.0)
}

void test_duty_counts() {
    TEST_ASSERT_EQUAL_UINT32(512, dutyCounts(50.0, 10));
    TEST_ASSERT_EQUAL_UINT32(1024, dutyCounts(100.0, 10));  // full on
    TEST_ASSERT_EQUAL_UINT32(0, dutyCounts(0.0, 10));
    TEST_ASSERT_EQUAL_UINT32(1024, dutyCounts(150.0, 10));
    TEST_ASSERT_EQUAL_UINT32(0, dutyCounts(-3.0, 10));
    TEST_ASSERT_EQUAL_UINT32(0, dutyCounts(NAN, 10));
    TEST_ASSERT_EQUAL_UINT32(1364, dutyCounts(33.3, 12));
    TEST_ASSERT_EQUAL_DOUBLE(50.0, dutyPercentFromCounts(512, 10));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_1khz_is_exact_with_high_resolution);
    RUN_TEST(test_40khz_is_exact);
    RUN_TEST(test_fractional_flow_frequencies);
    RUN_TEST(test_whole_range_requirements);
    RUN_TEST(test_unreachable_or_invalid);
    RUN_TEST(test_duty_counts);
    return UNITY_END();
}
