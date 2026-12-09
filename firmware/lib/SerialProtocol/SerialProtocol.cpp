#include "SerialProtocol.h"

#include <cctype>
#include <cmath>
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
    return CommandVerb::Unknown;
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

} // namespace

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
