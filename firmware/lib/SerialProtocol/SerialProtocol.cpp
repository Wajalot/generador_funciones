#include "SerialProtocol.h"

#include <cctype>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <sstream>

namespace {

std::string toUpper(const std::string& s) {
    std::string out = s;
    for (char& c : out) {
        c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    }
    return out;
}

CommandVerb verbFromString(const std::string& upperVerb) {
    if (upperVerb == "PING") return CommandVerb::Ping;
    if (upperVerb == "FREQ") return CommandVerb::SetFrequency;
    if (upperVerb == "DUTY") return CommandVerb::SetDuty;
    if (upperVerb == "START") return CommandVerb::Start;
    if (upperVerb == "STOP") return CommandVerb::Stop;
    if (upperVerb == "STATUS") return CommandVerb::Status;
    if (upperVerb == "COUNT") return CommandVerb::Count;
    if (upperVerb == "BURST") return CommandVerb::Burst;
    if (upperVerb == "WIFI") return CommandVerb::WifiStatus;  // refined by its sub-command
    if (upperVerb == "VERSION") return CommandVerb::Version;
    if (upperVerb == "PROFILE") return CommandVerb::ProfileInfo;  // refined by its sub-command
    return CommandVerb::Unknown;
}

bool printable(const std::string& s) {
    for (unsigned char c : s) {
        if (c < 0x20 || c == 0x7f) return false;
    }
    return true;
}

bool allHex(const std::string& s) {
    for (unsigned char c : s) {
        if (!std::isxdigit(c)) return false;
    }
    return true;
}

// WIFI [<sub> [<text>]]. The text is everything after the single space that
// follows the sub-command, spaces included (network names may have them).
// WIFI alone is WIFI STATUS, as COUNT alone reads the counter.
void parseWifi(const std::string& line, Command& cmd) {
    static const char* const kBlanks = " \t";
    cmd.verb = CommandVerb::WifiStatus;
    cmd.argValid = false;
    const std::size_t verbStart = line.find_first_not_of(kBlanks);
    const std::size_t verbEnd = line.find_first_of(kBlanks, verbStart);
    const std::size_t subStart = verbEnd == std::string::npos ? std::string::npos
                                                              : line.find_first_not_of(kBlanks, verbEnd);
    if (subStart == std::string::npos) {
        cmd.argValid = true;  // WIFI alone
        return;
    }
    const std::size_t subEnd = line.find(' ', subStart);
    const std::string sub = toUpper(line.substr(subStart, subEnd == std::string::npos ? std::string::npos
                                                                                       : subEnd - subStart));
    const std::string text = subEnd == std::string::npos ? std::string() : line.substr(subEnd + 1);
    const bool blank = text.find_first_not_of(kBlanks) == std::string::npos;

    if (sub == "STATUS") {
        cmd.argValid = blank;
    } else if (sub == "CONNECT") {
        cmd.verb = CommandVerb::WifiConnect;
        cmd.argValid = blank;
    } else if (sub == "FORGET") {
        cmd.verb = CommandVerb::WifiForget;
        cmd.argValid = blank;
    } else if (sub == "SSID") {
        cmd.verb = CommandVerb::WifiSsid;
        cmd.textArg = text;
        cmd.argValid = !text.empty() && text.size() <= 32 && printable(text);
    } else if (sub == "PASS") {
        cmd.verb = CommandVerb::WifiPassword;
        cmd.textArg = text;
        cmd.argValid = printable(text) &&
                       (text.empty() || (text.size() >= 8 && text.size() <= 63) ||
                        (text.size() == 64 && allHex(text)));
    } else if (sub == "APPASS") {
        cmd.verb = CommandVerb::WifiApPassword;
        cmd.textArg = text;
        cmd.argValid = printable(text) && text.size() >= 8 && text.size() <= 63;
    } else if (sub == "OTAPASS") {
        // Empty turns the updates over WiFi off: without a key, nobody can send one.
        cmd.verb = CommandVerb::WifiOtaPassword;
        cmd.textArg = text;
        cmd.argValid = printable(text) && (text.empty() || (text.size() >= 8 && text.size() <= 63));
    }
    // Any other sub-command: WifiStatus with argValid false -> ERR BADARGS WIFI.
}

bool parseDouble(const std::string& token, double& out) {
    if (token.empty()) return false;
    char* end = nullptr;
    const double value = std::strtod(token.c_str(), &end);
    if (end == token.c_str() || *end != '\0') return false;
    if (!std::isfinite(value)) return false;  // strtod accepts "nan" and "inf"
    out = value;
    return true;
}

// A whole number in digits only, up to `max`.
bool parseWhole(const std::string& token, uint64_t max, uint64_t& out) {
    if (token.empty() || token.size() > 15) return false;
    uint64_t value = 0;
    for (char c : token) {
        if (c < '0' || c > '9') return false;
        value = value * 10 + static_cast<uint64_t>(c - '0');
    }
    if (value > max) return false;
    out = value;
    return true;
}

// PROFILE INFO | GET <i> | PUT <modified> <hz> <duty> <pulses> <deleted> <name>.
// The fields of PUT are separated by single spaces.
void parseProfile(const std::string& line, Command& cmd) {
    cmd.argValid = false;
    std::istringstream stream(line);
    std::string verb, sub;
    stream >> verb;
    if (!(stream >> sub)) return;
    sub = toUpper(sub);
    std::string token, extra;
    uint64_t number = 0;
    if (sub == "INFO") {
        cmd.argValid = !(stream >> extra);
    } else if (sub == "GET") {
        cmd.verb = CommandVerb::ProfileGet;
        cmd.argValid = (stream >> token) && !(stream >> extra) && parseWhole(token, 1000, number);
        cmd.numericArg = static_cast<double>(number);
    } else if (sub == "PUT") {
        cmd.verb = CommandVerb::ProfilePut;
        StoredProfile& p = cmd.profile;
        std::string modified, hz, duty, pulses, deleted;
        if (!(stream >> modified >> hz >> duty >> pulses >> deleted)) return;
        if (stream.get() != ' ') return;
        std::getline(stream, p.name);
        uint64_t count = 0, gone = 0;
        if (!parseWhole(modified, 999999999999999ULL, p.modified) ||
            !parseDouble(hz, p.frequencyHz) || !parseDouble(duty, p.dutyPercent) ||
            !parseWhole(pulses, 4294967295ULL, count) || !parseWhole(deleted, 1, gone)) {
            return;
        }
        p.pulses = static_cast<uint32_t>(count);
        p.deleted = gone == 1;
        cmd.argValid = !p.name.empty() && p.name.size() <= kMaxProfileName && printable(p.name);
    }
}

} // namespace

std::string formatProfile(const StoredProfile& p) {
    char numbers[112];
    snprintf(numbers, sizeof(numbers), "%llu %.17g %.17g %lu %d ", static_cast<unsigned long long>(p.modified),
             p.frequencyHz, p.dutyPercent, static_cast<unsigned long>(p.pulses), p.deleted ? 1 : 0);
    return numbers + p.name;
}

Command parseCommand(const std::string& line) {
    Command cmd;

    std::istringstream stream(line);
    std::string verbToken;
    stream >> verbToken;

    cmd.rawVerb = verbToken;
    cmd.verb = verbFromString(toUpper(verbToken));

    if (cmd.verb == CommandVerb::SetFrequency || cmd.verb == CommandVerb::SetDuty) {
        std::string argToken;
        if (stream >> argToken) {
            cmd.argValid = parseDouble(argToken, cmd.numericArg);
        } else {
            cmd.argValid = false;
        }
    } else if (cmd.verb == CommandVerb::Burst) {
        // A whole number of pulses, 1 .. 2^32 - 1, and nothing after it.
        std::string argToken;
        std::string extra;
        cmd.argValid = (stream >> argToken) && !(stream >> extra) && parseDouble(argToken, cmd.numericArg) &&
                       cmd.numericArg >= 1.0 && cmd.numericArg <= 4294967295.0 &&
                       cmd.numericArg == std::floor(cmd.numericArg);
    } else if (cmd.verb == CommandVerb::ProfileInfo) {
        parseProfile(line, cmd);
    } else if (cmd.verb == CommandVerb::WifiStatus) {
        parseWifi(line, cmd);
    } else if (cmd.verb == CommandVerb::Count) {
        // COUNT alone reads; COUNT CLEAR resets. Anything else is a bad argument.
        std::string argToken;
        std::string extra;
        if (!(stream >> argToken)) {
            cmd.argValid = true;
        } else if (toUpper(argToken) == "CLEAR" && !(stream >> extra)) {
            cmd.verb = CommandVerb::CountClear;
            cmd.argValid = true;
        } else {
            cmd.argValid = false;
        }
    }

    return cmd;
}
