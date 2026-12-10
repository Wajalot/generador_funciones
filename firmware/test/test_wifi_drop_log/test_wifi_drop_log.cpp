#include <unity.h>

#include "WifiDropLog.h"

namespace {
constexpr uint8_t kBeaconTimeout = 200;     // WIFI_REASON_BEACON_TIMEOUT
constexpr uint8_t kHandshakeTimeout = 15;   // WIFI_REASON_4WAY_HANDSHAKE_TIMEOUT
constexpr uint8_t kNoApFound = 201;         // WIFI_REASON_NO_AP_FOUND
constexpr uint8_t kAssocExpire = 4;         // WIFI_REASON_ASSOC_EXPIRE
}

void test_nothing_yet() {
    WifiDropLog log;
    const WifiDropStats& s = log.stats();
    TEST_ASSERT_EQUAL_UINT32(0, s.drops);
    TEST_ASSERT_EQUAL_UINT32(0, s.fails);
    TEST_ASSERT_FALSE(s.down);
    TEST_ASSERT_FALSE(s.haveDowntime);
}

void test_failed_joins_before_the_first_ip_are_fails() {
    WifiDropLog log;
    log.disconnected(1000, kNoApFound);
    log.disconnected(31000, kHandshakeTimeout);
    log.gotIp(62000);
    const WifiDropStats& s = log.stats();
    TEST_ASSERT_EQUAL_UINT32(0, s.drops);
    TEST_ASSERT_EQUAL_UINT32(2, s.fails);
    TEST_ASSERT_EQUAL_UINT8(kHandshakeTimeout, s.failReason);
    TEST_ASSERT_FALSE(s.haveDowntime);  // the first join is not a recovery
}

void test_a_drop_and_its_recovery() {
    WifiDropLog log;
    log.gotIp(5000);
    log.disconnected(600000, kBeaconTimeout);
    TEST_ASSERT_EQUAL_UINT32(1, log.stats().drops);
    TEST_ASSERT_EQUAL_UINT8(kBeaconTimeout, log.stats().dropReason);
    TEST_ASSERT_EQUAL_UINT32(600000, log.stats().dropAtMs);
    TEST_ASSERT_TRUE(log.stats().down);
    TEST_ASSERT_FALSE(log.stats().haveDowntime);

    // The quick retry fails; the next one, 30 s later, works.
    log.disconnected(603000, kHandshakeTimeout);
    log.gotIp(636500);
    const WifiDropStats& s = log.stats();
    TEST_ASSERT_EQUAL_UINT32(1, s.drops);
    TEST_ASSERT_EQUAL_UINT32(1, s.fails);
    TEST_ASSERT_EQUAL_UINT8(kHandshakeTimeout, s.failReason);
    TEST_ASSERT_FALSE(s.down);
    TEST_ASSERT_TRUE(s.haveDowntime);
    TEST_ASSERT_EQUAL_UINT32(36500, s.downtimeMs);
}

void test_the_last_drop_wins() {
    WifiDropLog log;
    log.gotIp(1000);
    log.disconnected(10000, kBeaconTimeout);
    log.gotIp(12000);
    log.disconnected(50000, kAssocExpire);
    log.gotIp(90000);
    const WifiDropStats& s = log.stats();
    TEST_ASSERT_EQUAL_UINT32(2, s.drops);
    TEST_ASSERT_EQUAL_UINT8(kAssocExpire, s.dropReason);
    TEST_ASSERT_EQUAL_UINT32(40000, s.downtimeMs);
}

void test_leaving_on_purpose_is_not_a_drop() {
    WifiDropLog log;
    log.gotIp(1000);
    log.leaving();  // WIFI CONNECT while joined
    log.disconnected(2000, WifiDropLog::kReasonLeaving);
    log.gotIp(4000);
    const WifiDropStats& s = log.stats();
    TEST_ASSERT_EQUAL_UINT32(0, s.drops);
    TEST_ASSERT_EQUAL_UINT32(0, s.fails);
    TEST_ASSERT_FALSE(s.haveDowntime);
}

void test_leaving_only_swallows_its_own_disconnection() {
    WifiDropLog log;
    log.gotIp(1000);
    log.leaving();
    // The driver had nothing to drop and said nothing; a real drop comes later.
    log.gotIp(1500);  // still up: the mark goes
    log.disconnected(9000, WifiDropLog::kReasonLeaving);
    TEST_ASSERT_EQUAL_UINT32(1, log.stats().drops);

    // A drop for another reason, right after leaving(), still counts.
    WifiDropLog other;
    other.gotIp(1000);
    other.leaving();
    other.disconnected(2000, kBeaconTimeout);
    TEST_ASSERT_EQUAL_UINT32(1, other.stats().drops);
    TEST_ASSERT_EQUAL_UINT8(kBeaconTimeout, other.stats().dropReason);
}

void test_a_retry_while_down_is_not_a_second_drop() {
    WifiDropLog log;
    log.gotIp(1000);
    log.disconnected(10000, kBeaconTimeout);
    log.leaving();  // WifiLink::join() drops the half-made attempt first
    log.disconnected(10050, WifiDropLog::kReasonLeaving);
    log.disconnected(14000, kNoApFound);
    const WifiDropStats& s = log.stats();
    TEST_ASSERT_EQUAL_UINT32(1, s.drops);
    TEST_ASSERT_EQUAL_UINT32(1, s.fails);
    TEST_ASSERT_TRUE(s.down);
    log.gotIp(45000);
    TEST_ASSERT_EQUAL_UINT32(35000, log.stats().downtimeMs);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_nothing_yet);
    RUN_TEST(test_failed_joins_before_the_first_ip_are_fails);
    RUN_TEST(test_a_drop_and_its_recovery);
    RUN_TEST(test_the_last_drop_wins);
    RUN_TEST(test_leaving_on_purpose_is_not_a_drop);
    RUN_TEST(test_leaving_only_swallows_its_own_disconnection);
    RUN_TEST(test_a_retry_while_down_is_not_a_second_drop);
    return UNITY_END();
}
