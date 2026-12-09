#include <unity.h>

#include "WifiPolicy.h"

namespace {

WifiSnapshot snap(uint32_t nowMs, bool joined = false, uint8_t stations = 0, bool haveNetwork = true,
                  bool haveApKey = true) {
    WifiSnapshot s;
    s.nowMs = nowMs;
    s.haveNetwork = haveNetwork;
    s.haveApKey = haveApKey;
    s.joined = joined;
    s.apStations = stations;
    return s;
}

} // namespace

void test_joins_at_power_up_and_retries() {
    WifiPolicy p;
    p.restart(1000);
    WifiDecision d = p.step(snap(1000));
    TEST_ASSERT_TRUE(d.joinNow);
    TEST_ASSERT_FALSE(d.apOn);
    TEST_ASSERT_FALSE(p.step(snap(1200)).joinNow);   // the first try is still going
    TEST_ASSERT_FALSE(p.step(snap(30999)).joinNow);
    TEST_ASSERT_TRUE(p.step(snap(31000)).joinNow);   // 30 s later
    TEST_ASSERT_FALSE(p.step(snap(31200)).joinNow);
}

void test_fallback_after_the_delay() {
    WifiPolicy p;
    p.restart(0);
    p.step(snap(0));
    TEST_ASSERT_FALSE(p.step(snap(19999)).apOn);
    TEST_ASSERT_TRUE(p.step(snap(20000)).apOn);
    TEST_ASSERT_TRUE(p.step(snap(25000)).apOn);
}

void test_fallback_goes_down_once_joined_and_empty() {
    WifiPolicy p;
    p.restart(0);
    p.step(snap(0));
    TEST_ASSERT_TRUE(p.step(snap(20000)).apOn);
    // Joined while someone is on the fallback: it stays up for them.
    TEST_ASSERT_TRUE(p.step(snap(21000, true, 1)).apOn);
    TEST_ASSERT_TRUE(p.step(snap(22000, true, 2)).apOn);
    // They leave: down.
    TEST_ASSERT_FALSE(p.step(snap(23000, true, 0)).apOn);
    // Someone joining the (down) fallback later changes nothing.
    TEST_ASSERT_FALSE(p.step(snap(24000, true, 0)).apOn);
}

void test_loss_rejoins_at_once_and_falls_back_later() {
    WifiPolicy p;
    p.restart(0);
    p.step(snap(0));
    p.step(snap(3000, true));
    p.step(snap(100000, true));
    // Lost at 100 s: rejoin right away, fallback 20 s after the last good step.
    WifiDecision d = p.step(snap(100200));
    TEST_ASSERT_TRUE(d.joinNow);
    TEST_ASSERT_FALSE(d.apOn);
    TEST_ASSERT_FALSE(p.step(snap(119999)).apOn);
    TEST_ASSERT_TRUE(p.step(snap(120000)).apOn);
}

void test_slow_retries_with_guests_on_the_fallback() {
    WifiPolicy p;
    p.restart(0);
    p.step(snap(0));                                   // try at 0
    TEST_ASSERT_TRUE(p.step(snap(20000)).apOn);
    TEST_ASSERT_TRUE(p.step(snap(30000)).joinNow);     // nobody on it: every 30 s
    TEST_ASSERT_FALSE(p.step(snap(60000, false, 1)).joinNow);  // a guest: every 5 min
    TEST_ASSERT_FALSE(p.step(snap(329999, false, 1)).joinNow);
    TEST_ASSERT_TRUE(p.step(snap(330000, false, 1)).joinNow);
    // The guest leaves: back to 30 s, counted from the last try.
    TEST_ASSERT_FALSE(p.step(snap(359999)).joinNow);
    TEST_ASSERT_TRUE(p.step(snap(360000)).joinNow);
}

void test_no_network_means_fallback_only() {
    WifiPolicy p;
    p.restart(0);
    WifiDecision d = p.step(snap(0, false, 0, false));
    TEST_ASSERT_FALSE(d.joinNow);
    TEST_ASSERT_TRUE(d.apOn);
    TEST_ASSERT_FALSE(p.step(snap(60000, false, 0, false)).joinNow);
}

void test_fallback_is_never_open() {
    WifiPolicy p;
    p.restart(0);
    TEST_ASSERT_FALSE(p.step(snap(0, false, 0, false, false)).apOn);
    p.restart(0);
    p.step(snap(0, false, 0, true, false));
    TEST_ASSERT_FALSE(p.step(snap(60000, false, 0, true, false)).apOn);
    // The key arrives: up at the next step.
    TEST_ASSERT_TRUE(p.step(snap(60200, false, 0, true, true)).apOn);
}

void test_connect_from_the_fallback_keeps_it_up() {
    WifiPolicy p;
    p.restart(0);
    TEST_ASSERT_TRUE(p.step(snap(0, false, 1, false)).apOn);  // set up from the phone
    // Network stored, WIFI CONNECT: join now, and the phone keeps its link.
    p.restart(50000);
    WifiDecision d = p.step(snap(50000, false, 1));
    TEST_ASSERT_TRUE(d.joinNow);
    TEST_ASSERT_TRUE(d.apOn);
    TEST_ASSERT_TRUE(p.step(snap(54000, true, 1)).apOn);   // joined; the phone reads it
    TEST_ASSERT_FALSE(p.step(snap(60000, true, 0)).apOn);  // and leaves
}

void test_connect_while_joined_switches_networks() {
    // Joined to the old network; WIFI CONNECT with a new one stored.
    WifiPolicy p;
    p.restart(0);
    p.step(snap(0));
    p.step(snap(3000, true));
    p.restart(60000);
    // The radio still reports the old link: the join must happen anyway
    // (this one went unnoticed on the board, 09/12/2026).
    WifiDecision d = p.step(snap(60000, true));
    TEST_ASSERT_TRUE(d.joinNow);
    TEST_ASSERT_FALSE(p.step(snap(60100, true)).joinNow);  // once, not every step
    TEST_ASSERT_FALSE(p.step(snap(60200)).joinNow);        // the old link drops
    // The new network does not answer: fallback 20 s after the old link
    // was last seen, retries every 30 s from the forced join.
    TEST_ASSERT_FALSE(p.step(snap(80099)).apOn);
    TEST_ASSERT_TRUE(p.step(snap(80100)).apOn);
    TEST_ASSERT_FALSE(p.step(snap(89999)).joinNow);
    TEST_ASSERT_TRUE(p.step(snap(90000)).joinNow);
}

void test_millis_wrap() {
    WifiPolicy p;
    const uint32_t nearWrap = 0xFFFFFFFFu - 5000u;
    p.restart(nearWrap);
    TEST_ASSERT_TRUE(p.step(snap(nearWrap)).joinNow);
    TEST_ASSERT_FALSE(p.step(snap(nearWrap + 10000u)).apOn);  // wrapped, 10 s later
    TEST_ASSERT_TRUE(p.step(snap(nearWrap + 20000u)).apOn);
    TEST_ASSERT_TRUE(p.step(snap(nearWrap + 30000u)).joinNow);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_joins_at_power_up_and_retries);
    RUN_TEST(test_fallback_after_the_delay);
    RUN_TEST(test_fallback_goes_down_once_joined_and_empty);
    RUN_TEST(test_loss_rejoins_at_once_and_falls_back_later);
    RUN_TEST(test_slow_retries_with_guests_on_the_fallback);
    RUN_TEST(test_no_network_means_fallback_only);
    RUN_TEST(test_fallback_is_never_open);
    RUN_TEST(test_connect_from_the_fallback_keeps_it_up);
    RUN_TEST(test_connect_while_joined_switches_networks);
    RUN_TEST(test_millis_wrap);
    return UNITY_END();
}
