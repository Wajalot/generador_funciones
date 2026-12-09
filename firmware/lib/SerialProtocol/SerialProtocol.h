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
//   BURST <n>             -> OK BURST <n>   (exactly n pulses at the current FREQ and DUTY,
//                            then the output stays low; n = 1..4294967295; needs a duty
//                            strictly between 0 and 100 %, or ERR BADARGS BURST)
//   STATUS                -> STATUS FREQ=<hz> DUTY=<percent> RUNNING=<0|1> BITS=<duty bits>
//                            BURST=<pulses still to go, 0 if none> PULSES=<pulses emitted by the
//                            current or last burst, read back from the output pin>
//   COUNT                 -> COUNT TOTAL=<n> FREQ=<hz> DUTY=<percent|-> LEVEL=<0|1>
//                            (counter input: rising edges since the last clear, measured
//                            frequency, 0 without signal, and duty, "-" when not measured)
//   COUNT CLEAR           -> OK COUNT CLEAR   (the total goes back to 0)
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
    Count,       // COUNT: read the counter
    CountClear,  // COUNT CLEAR: reset its total
    Burst,       // BURST <n>: exactly n pulses
};

struct Command {
    CommandVerb verb = CommandVerb::Unknown;
    std::string rawVerb;   // as received, for error messages
    double numericArg = 0.0;
    bool argValid = false; // true if the arguments were valid (numeric or word)
};

// Parses a single line (without trailing newline) into a Command.
// Never throws; malformed input yields CommandVerb::Unknown or argValid=false.
Command parseCommand(const std::string& line);
