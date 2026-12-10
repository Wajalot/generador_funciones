#include <unity.h>

#include <string>

#include "ProfileList.h"
#include "SerialProtocol.h"

void setUp() {}
void tearDown() {}

static StoredProfile profile(const char* name, uint64_t modified, bool deleted = false) {
    StoredProfile p;
    p.name = name;
    p.modified = modified;
    p.frequencyHz = 75.0;
    p.dutyPercent = 50.0;
    p.deleted = deleted;
    return p;
}

static void test_newest_change_wins() {
    ProfileList list;
    std::size_t i = 99;
    TEST_ASSERT_TRUE(list.put(profile("a", 10), i) == ProfileList::Put::Stored);
    TEST_ASSERT_EQUAL(0, i);
    TEST_ASSERT_TRUE(list.put(profile("a", 10, true), i) == ProfileList::Put::Kept);
    TEST_ASSERT_TRUE(list.put(profile("a", 9, true), i) == ProfileList::Put::Kept);
    TEST_ASSERT_FALSE(list.at(0).deleted);
    TEST_ASSERT_TRUE(list.put(profile("a", 11, true), i) == ProfileList::Put::Stored);
    TEST_ASSERT_TRUE(list.at(0).deleted);
    TEST_ASSERT_EQUAL(1, list.size());
}

static void test_full_drops_the_oldest_deleted_mark() {
    ProfileList list;
    std::size_t i = 0;
    for (std::size_t n = 0; n < kMaxProfiles; ++n) {
        list.put(profile(std::to_string(n).c_str(), 100 + n), i);
    }
    TEST_ASSERT_TRUE(list.put(profile("new", 500), i) == ProfileList::Put::Full);
    list.put(profile("7", 600, true), i);
    list.put(profile("3", 700, true), i);
    TEST_ASSERT_TRUE(list.put(profile("new", 800), i) == ProfileList::Put::Stored);
    TEST_ASSERT_EQUAL(7, i);
    TEST_ASSERT_EQUAL(kMaxProfiles, list.size());
}

static void test_put_line_round_trip() {
    const Command cmd = parseCommand("PROFILE PUT 1765360000000 0.1 33.3 450 0 Riego · zona  2 ");
    TEST_ASSERT_TRUE(cmd.verb == CommandVerb::ProfilePut);
    TEST_ASSERT_TRUE(cmd.argValid);
    TEST_ASSERT_TRUE(cmd.profile.modified == 1765360000000ULL);
    TEST_ASSERT_EQUAL_STRING("Riego · zona  2 ", cmd.profile.name.c_str());
    const Command again = parseCommand("PROFILE PUT " + formatProfile(cmd.profile));
    TEST_ASSERT_TRUE(again.argValid);
    TEST_ASSERT_TRUE(again.profile.frequencyHz == 0.1);
    TEST_ASSERT_TRUE(again.profile.dutyPercent == 33.3);
    TEST_ASSERT_EQUAL_UINT32(450, again.profile.pulses);
    TEST_ASSERT_EQUAL_STRING(cmd.profile.name.c_str(), again.profile.name.c_str());
}

static void test_longest_line_fits() {
    StoredProfile p = profile("", 999999999999999ULL);
    p.name.assign(kMaxProfileName, 'x');
    p.frequencyHz = 1234.5678901234567;
    p.dutyPercent = 0.00012345678901234567;
    p.pulses = 4294967295u;
    TEST_ASSERT_TRUE(("PROFILE PUT " + formatProfile(p)).size() <= kMaxLineLength);
}

static void test_bad_lines() {
    const char* bad[] = {
        "PROFILE",           "PROFILE LIST",       "PROFILE INFO 1",        "PROFILE GET",
        "PROFILE GET -1",    "PROFILE GET 1.5",    "PROFILE PUT 1 2 3 0 0", "PROFILE PUT 1 2 3 0 0 ",
        "PROFILE PUT 1 x 3 0 0 a",                 "PROFILE PUT 1 2 3 0 2 a",
        "PROFILE PUT 1 2 3 4294967296 0 a",        "PROFILE PUT -1 2 3 0 0 a",
    };
    for (const char* line : bad) {
        TEST_ASSERT_FALSE_MESSAGE(parseCommand(line).argValid, line);
    }
    TEST_ASSERT_FALSE(parseCommand("PROFILE PUT 1 2 3 0 0 " + std::string(65, 'x')).argValid);
    TEST_ASSERT_TRUE(parseCommand("profile info").argValid);
    TEST_ASSERT_TRUE(parseCommand("PROFILE GET 3").argValid);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(test_newest_change_wins);
    RUN_TEST(test_full_drops_the_oldest_deleted_mark);
    RUN_TEST(test_put_line_round_trip);
    RUN_TEST(test_longest_line_fits);
    RUN_TEST(test_bad_lines);
    return UNITY_END();
}
