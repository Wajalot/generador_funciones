#include <unity.h>

#include "SerialProtocol.h"

void test_ping() {
    Command cmd = parseCommand("PING");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Ping), static_cast<int>(cmd.verb));
}

void test_freq_valid() {
    Command cmd = parseCommand("FREQ 1500.5");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::SetFrequency), static_cast<int>(cmd.verb));
    TEST_ASSERT_TRUE(cmd.argValid);
    TEST_ASSERT_EQUAL_DOUBLE(1500.5, cmd.numericArg);
}

void test_freq_missing_arg() {
    Command cmd = parseCommand("FREQ");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::SetFrequency), static_cast<int>(cmd.verb));
    TEST_ASSERT_FALSE(cmd.argValid);
}

void test_freq_garbage_arg() {
    Command cmd = parseCommand("FREQ abc");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::SetFrequency), static_cast<int>(cmd.verb));
    TEST_ASSERT_FALSE(cmd.argValid);
}

void test_freq_rejects_nan_and_inf() {
    TEST_ASSERT_FALSE(parseCommand("FREQ nan").argValid);
    TEST_ASSERT_FALSE(parseCommand("FREQ inf").argValid);
    TEST_ASSERT_FALSE(parseCommand("DUTY -inf").argValid);
}

void test_duty_valid() {
    Command cmd = parseCommand("DUTY 33.3");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::SetDuty), static_cast<int>(cmd.verb));
    TEST_ASSERT_TRUE(cmd.argValid);
    TEST_ASSERT_EQUAL_DOUBLE(33.3, cmd.numericArg);
}

void test_start_stop_status() {
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Start), static_cast<int>(parseCommand("START").verb));
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Stop), static_cast<int>(parseCommand("STOP").verb));
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Status), static_cast<int>(parseCommand("STATUS").verb));
}

void test_case_insensitive() {
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Ping), static_cast<int>(parseCommand("ping").verb));
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::SetFrequency), static_cast<int>(parseCommand("freq 100").verb));
}

void test_unknown_verb() {
    Command cmd = parseCommand("BLAH");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Unknown), static_cast<int>(cmd.verb));
    TEST_ASSERT_EQUAL_STRING("BLAH", cmd.rawVerb.c_str());
}

void test_empty_line() {
    Command cmd = parseCommand("");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Unknown), static_cast<int>(cmd.verb));
}

void test_count_read_and_clear() {
    Command read = parseCommand("COUNT");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Count), static_cast<int>(read.verb));
    TEST_ASSERT_TRUE(read.argValid);

    Command clear = parseCommand("count clear");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::CountClear), static_cast<int>(clear.verb));
    TEST_ASSERT_TRUE(clear.argValid);
}

void test_count_bad_args() {
    Command other = parseCommand("COUNT RESET");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Count), static_cast<int>(other.verb));
    TEST_ASSERT_FALSE(other.argValid);
    TEST_ASSERT_EQUAL_STRING("COUNT", other.rawVerb.c_str());

    Command trailing = parseCommand("COUNT CLEAR NOW");
    TEST_ASSERT_FALSE(trailing.argValid);
}

void test_burst_valid() {
    Command cmd = parseCommand("BURST 450");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::Burst), static_cast<int>(cmd.verb));
    TEST_ASSERT_TRUE(cmd.argValid);
    TEST_ASSERT_EQUAL_DOUBLE(450.0, cmd.numericArg);

    Command big = parseCommand("burst 4294967295");
    TEST_ASSERT_TRUE(big.argValid);
}

void test_burst_rejects_bad_counts() {
    TEST_ASSERT_FALSE(parseCommand("BURST").argValid);
    TEST_ASSERT_FALSE(parseCommand("BURST 0").argValid);
    TEST_ASSERT_FALSE(parseCommand("BURST -5").argValid);
    TEST_ASSERT_FALSE(parseCommand("BURST 2.5").argValid);
    TEST_ASSERT_FALSE(parseCommand("BURST 4294967296").argValid);
    TEST_ASSERT_FALSE(parseCommand("BURST abc").argValid);
    TEST_ASSERT_FALSE(parseCommand("BURST 10 20").argValid);
    TEST_ASSERT_FALSE(parseCommand("BURST nan").argValid);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_burst_valid);
    RUN_TEST(test_burst_rejects_bad_counts);
    RUN_TEST(test_count_read_and_clear);
    RUN_TEST(test_count_bad_args);
    RUN_TEST(test_ping);
    RUN_TEST(test_freq_valid);
    RUN_TEST(test_freq_missing_arg);
    RUN_TEST(test_freq_garbage_arg);
    RUN_TEST(test_freq_rejects_nan_and_inf);
    RUN_TEST(test_duty_valid);
    RUN_TEST(test_start_stop_status);
    RUN_TEST(test_case_insensitive);
    RUN_TEST(test_unknown_verb);
    RUN_TEST(test_empty_line);
    return UNITY_END();
}
