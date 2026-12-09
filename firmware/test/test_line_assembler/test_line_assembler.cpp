#include <unity.h>

#include <string>
#include <vector>

#include "LineAssembler.h"

namespace {

// Feeds a whole string; returns what came out, one entry per event:
// the line itself, or "<TOOLONG>".
std::vector<std::string> feedAll(LineAssembler& a, const std::string& bytes) {
    std::vector<std::string> out;
    for (char c : bytes) {
        switch (a.feed(c)) {
            case LineAssembler::Result::Line:
                out.push_back(a.line());
                break;
            case LineAssembler::Result::TooLong:
                out.push_back("<TOOLONG>");
                break;
            case LineAssembler::Result::None:
                break;
        }
    }
    return out;
}

void assertEvents(const std::vector<std::string>& expected, const std::vector<std::string>& got) {
    TEST_ASSERT_EQUAL_UINT(expected.size(), got.size());
    for (std::size_t i = 0; i < expected.size(); ++i) {
        TEST_ASSERT_EQUAL_STRING(expected[i].c_str(), got[i].c_str());
    }
}

} // namespace

void test_splits_lines_and_drops_cr() {
    LineAssembler a(200);
    assertEvents({"PING", "FREQ 100", "STATUS"}, feedAll(a, "PING\nFREQ 100\r\nSTATUS\n"));
}

void test_line_waits_for_newline() {
    LineAssembler a(200);
    assertEvents({}, feedAll(a, "PIN"));
    assertEvents({"PING"}, feedAll(a, "G\n"));
}

void test_ignores_empty_lines() {
    LineAssembler a(200);
    assertEvents({"PING"}, feedAll(a, "\n\r\n\nPING\n\r\n"));
}

void test_keeps_inner_spaces_and_cr() {
    LineAssembler a(200);
    assertEvents({"WIFI SSID  a b ", "x\ry"}, feedAll(a, "WIFI SSID  a b \nx\ry\n"));
}

void test_length_limit() {
    LineAssembler a(8);
    assertEvents({"12345678"}, feedAll(a, "12345678\n"));
    assertEvents({"12345678"}, feedAll(a, "12345678\r\n"));  // the '\r' does not count
    assertEvents({"<TOOLONG>"}, feedAll(a, "123456789\n"));
    assertEvents({"<TOOLONG>"}, feedAll(a, "12345678\rx\n"));
}

void test_too_long_line_is_dropped_whole() {
    LineAssembler a(8);
    // The tail of the long line must not run as a command of its own.
    assertEvents({"<TOOLONG>", "PING"}, feedAll(a, "0123456789STOP\nPING\n"));
    // One report per long line, however long it is.
    assertEvents({"<TOOLONG>", "PING"}, feedAll(a, std::string(5000, 'x') + "\nPING\n"));
}

void test_reset_drops_partial_line() {
    LineAssembler a(8);
    feedAll(a, "STO");
    a.reset();
    assertEvents({"PING"}, feedAll(a, "PING\n"));
    feedAll(a, "0123456789");  // overflowing when the client went away
    a.reset();
    assertEvents({"PING"}, feedAll(a, "PING\n"));
}

int main(int, char**) {
    UNITY_BEGIN();
    RUN_TEST(test_splits_lines_and_drops_cr);
    RUN_TEST(test_line_waits_for_newline);
    RUN_TEST(test_ignores_empty_lines);
    RUN_TEST(test_keeps_inner_spaces_and_cr);
    RUN_TEST(test_length_limit);
    RUN_TEST(test_too_long_line_is_dropped_whole);
    RUN_TEST(test_reset_drops_partial_line);
    return UNITY_END();
}
