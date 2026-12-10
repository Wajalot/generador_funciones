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

int verbOf(const char* line) {
    return static_cast<int>(parseCommand(line).verb);
}

void test_wifi_status_connect_forget() {
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiStatus), verbOf("WIFI STATUS"));
    TEST_ASSERT_TRUE(parseCommand("wifi status").argValid);
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiStatus), verbOf("WIFI"));
    TEST_ASSERT_TRUE(parseCommand("WIFI").argValid);
    TEST_ASSERT_TRUE(parseCommand("WIFI   ").argValid);
    TEST_ASSERT_TRUE(parseCommand("WIFI STATUS  ").argValid);
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiConnect), verbOf("WIFI CONNECT"));
    TEST_ASSERT_TRUE(parseCommand("Wifi Connect").argValid);
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiForget), verbOf("WIFI FORGET"));
    TEST_ASSERT_TRUE(parseCommand("WIFI FORGET").argValid);
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiForget), verbOf("wifi forget"));
}

void test_wifi_bad_sub_commands() {
    Command other = parseCommand("WIFI SCAN");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiStatus), static_cast<int>(other.verb));
    TEST_ASSERT_FALSE(other.argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI STATUS NOW").argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI CONNECT now").argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI FORGET all").argValid);
}

void test_wifi_ssid_keeps_spaces_and_case() {
    Command cmd = parseCommand("WIFI SSID Mi Red 2.4");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiSsid), static_cast<int>(cmd.verb));
    TEST_ASSERT_TRUE(cmd.argValid);
    TEST_ASSERT_EQUAL_STRING("Mi Red 2.4", cmd.textArg.c_str());

    // Only the single space after the sub-command is a separator.
    Command spaced = parseCommand("wifi ssid  lead");
    TEST_ASSERT_TRUE(spaced.argValid);
    TEST_ASSERT_EQUAL_STRING(" lead", spaced.textArg.c_str());

    TEST_ASSERT_TRUE(parseCommand("WIFI SSID 12345678901234567890123456789012").argValid);   // 32
    TEST_ASSERT_FALSE(parseCommand("WIFI SSID 123456789012345678901234567890123").argValid); // 33
    TEST_ASSERT_FALSE(parseCommand("WIFI SSID").argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI SSID ").argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI SSID bad\tname").argValid);
}

void test_wifi_passwords() {
    Command cmd = parseCommand("WIFI PASS a b c d e");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiPassword), static_cast<int>(cmd.verb));
    TEST_ASSERT_TRUE(cmd.argValid);
    TEST_ASSERT_EQUAL_STRING("a b c d e", cmd.textArg.c_str());

    TEST_ASSERT_TRUE(parseCommand("WIFI PASS").argValid);   // open network
    TEST_ASSERT_TRUE(parseCommand("WIFI PASS ").argValid);  // the same
    TEST_ASSERT_TRUE(parseCommand("WIFI PASS 12345678").argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI PASS 1234567").argValid);
    const std::string max63(63, 'x');
    const std::string too64(64, 'x');
    const std::string hex64(64, 'a');
    TEST_ASSERT_TRUE(parseCommand("WIFI PASS " + max63).argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI PASS " + too64).argValid);
    TEST_ASSERT_TRUE(parseCommand("WIFI PASS " + hex64).argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI PASS bad\x01pass").argValid);

    Command ap = parseCommand("WIFI APPASS 12345678");
    TEST_ASSERT_EQUAL(static_cast<int>(CommandVerb::WifiApPassword), static_cast<int>(ap.verb));
    TEST_ASSERT_TRUE(ap.argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI APPASS").argValid);  // the fallback is never open
    TEST_ASSERT_FALSE(parseCommand("WIFI APPASS 1234567").argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI APPASS " + hex64).argValid);
}

void test_wifi_ota_password() {
    Command ota = parseCommand("WIFI OTAPASS clave-de-ota 1");
    TEST_ASSERT_EQUAL(CommandVerb::WifiOtaPassword, ota.verb);
    TEST_ASSERT_TRUE(ota.argValid);
    TEST_ASSERT_EQUAL_STRING("clave-de-ota 1", ota.textArg.c_str());
    Command off = parseCommand("wifi otapass");
    TEST_ASSERT_EQUAL(CommandVerb::WifiOtaPassword, off.verb);
    TEST_ASSERT_TRUE(off.argValid);  // empty: updates over WiFi off
    TEST_ASSERT_TRUE(off.textArg.empty());
    TEST_ASSERT_FALSE(parseCommand("WIFI OTAPASS 1234567").argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI OTAPASS " + std::string(64, 'a')).argValid);
    TEST_ASSERT_FALSE(parseCommand("WIFI OTAPASS clave\tcon\ttab").argValid);
}

void test_version() {
    TEST_ASSERT_EQUAL(CommandVerb::Version, parseCommand("VERSION").verb);
    TEST_ASSERT_EQUAL(CommandVerb::Version, parseCommand("version").verb);
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_wifi_status_connect_forget);
    RUN_TEST(test_wifi_bad_sub_commands);
    RUN_TEST(test_wifi_ssid_keeps_spaces_and_case);
    RUN_TEST(test_wifi_passwords);
    RUN_TEST(test_wifi_ota_password);
    RUN_TEST(test_version);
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
