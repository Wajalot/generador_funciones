#pragma once

#include <string>

// Text line protocol for controlling the pulse generator over serial.
// One command per line, verb first, arguments space-separated:
//
//   PING                 -> PONG
//   FREQ <hz>             -> OK FREQ <actual hz>   (0.1-40000, clamped; decimals allowed)
//   DUTY <percent 0-100>  -> OK DUTY <actual percent>
//   START                 -> OK START
//   STOP                  -> OK STOP
//   STATUS                -> STATUS FREQ=<hz> DUTY=<percent> RUNNING=<0|1> BITS=<duty bits>
//
// Replies carry the values the hardware really produces after quantization,
// which can differ slightly from the requested ones.
//
// Unknown verb   -> ERR UNKNOWN <verb>
// Bad arguments  -> ERR BADARGS <verb>
//
// Deliberately minimal for now; designed to grow (SWEEP, MOD, ...) without
// breaking existing commands.

enum class CommandVerb {
    Unknown,
    Ping,
    SetFrequency,
    SetDuty,
    Start,
    Stop,
    Status,
};

struct Command {
    CommandVerb verb = CommandVerb::Unknown;
    std::string rawVerb;   // as received, for error messages
    double numericArg = 0.0;
    bool argValid = false; // true if numericArg was parsed successfully
};

// Parses a single line (without trailing newline) into a Command.
// Never throws; malformed input yields CommandVerb::Unknown or argValid=false.
Command parseCommand(const std::string& line);
