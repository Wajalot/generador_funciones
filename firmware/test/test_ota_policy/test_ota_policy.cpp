#include <unity.h>

#include "OtaPolicy.h"

namespace {
constexpr OtaCheckTimings kTimings{30000, 120000};
}

void test_flashed_over_usb_does_nothing() {
    OtaCheck check(kTimings);
    for (uint32_t t = 0; t <= 200000; t += 1000) {
        TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(t, false, t > 3000));
    }
}

void test_accepted_after_settling() {
    OtaCheck check(kTimings);
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(0, true, false));
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(3000, true, true));  // joined at 3 s
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(32999, true, true));
    TEST_ASSERT_EQUAL(OtaCheckAction::MarkValid, check.step(33000, true, true));
    // Once only, and never a rollback afterwards.
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(34000, true, true));
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(200000, true, false));
}

void test_a_drop_restarts_the_wait() {
    OtaCheck check(kTimings);
    check.step(3000, true, true);
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(20000, true, false));  // dropped at 20 s
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(25000, true, true));   // back at 25 s
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(54999, true, true));
    TEST_ASSERT_EQUAL(OtaCheckAction::MarkValid, check.step(55000, true, true));
}

void test_fallback_counts_as_reachable() {
    // No lab network: the fallback comes up at 20 s; accepted at 50 s.
    OtaCheck check(kTimings);
    for (uint32_t t = 0; t < 20000; t += 500) {
        TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(t, true, false));
    }
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(20000, true, true));
    TEST_ASSERT_EQUAL(OtaCheckAction::MarkValid, check.step(50000, true, true));
}

void test_never_reachable_rolls_back() {
    OtaCheck check(kTimings);
    for (uint32_t t = 0; t < 120000; t += 1000) {
        TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(t, true, false));
    }
    TEST_ASSERT_EQUAL(OtaCheckAction::RollBack, check.step(120000, true, false));
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(121000, true, false));
}

void test_reachable_too_late_rolls_back() {
    // Up at 100 s: 30 s would end past the deadline, so it rolls back at 120 s.
    OtaCheck check(kTimings);
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(100000, true, true));
    TEST_ASSERT_EQUAL(OtaCheckAction::None, check.step(119999, true, true));
    TEST_ASSERT_EQUAL(OtaCheckAction::RollBack, check.step(120000, true, true));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_flashed_over_usb_does_nothing);
    RUN_TEST(test_accepted_after_settling);
    RUN_TEST(test_a_drop_restarts_the_wait);
    RUN_TEST(test_fallback_counts_as_reachable);
    RUN_TEST(test_never_reachable_rolls_back);
    RUN_TEST(test_reachable_too_late_rolls_back);
    return UNITY_END();
}
