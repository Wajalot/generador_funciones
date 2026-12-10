#pragma once

#include <cstddef>
#include <string>

#include "ProfileList.h"

// Text line protocol for controlling the pulse generator over serial.
// One command per line, verb first, arguments space-separated:
//
//   PING                 -> PONG
//   VERSION              -> VERSION FW=<git describe, -dirty if built with uncommitted changes>
//                            BUILT=<build time> SLOT=<app partition running> CHECK=<OK|PENDING|->
//                            (CHECK: an image that arrived over the air is PENDING until it
//                            proves it can reach the network, then OK; - if flashed over USB.
//                            Read the fields by name)
//   FREQ <hz>             -> OK FREQ <actual hz>   (0.1-40000, clamped; decimals allowed)
//   DUTY <percent 0-100>  -> OK DUTY <actual percent>
//   START                 -> OK START   (stopped: starts on a fresh period; running or in a
//                            burst: goes on as continuous, keeping the phase)
//   STOP                  -> OK STOP    (also cancels a burst)
//   BURST <n>             -> OK BURST <n>   (exactly n pulses at the current FREQ and DUTY,
//                            then the output stays low; n = 1..4294967295; needs a duty
//                            strictly between 0 and 100 %, or ERR BADARGS BURST. While it
//                            runs, FREQ and DUTY answer ERR BUSY: STOP it first)
//   STATUS                -> STATUS FREQ=<hz> DUTY=<percent> RUNNING=<0|1> BITS=<duty bits>
//                            BURST=<pulses still to go, 0 if none> PULSES=<pulses emitted by the
//                            current or last burst, read back from the output pin>
//                            MODE=<STOPPED|CONTINUOUS|BURST> REQUESTED=<pulses asked for in the
//                            current or last burst, 0 if none yet> PREV=<profiles revision>
//                            (BURST is already 0 during the last pulse of a burst, which can be
//                            long at low frequencies: MODE says whether it is still running.
//                            Read the fields by name: new ones are added at the end)
//   COUNT                 -> COUNT TOTAL=<n> FREQ=<hz> DUTY=<percent|-> LEVEL=<0|1>
//                            (counter input: rising edges since the last clear, measured
//                            frequency, 0 without signal, and duty, "-" when not measured)
//   COUNT CLEAR           -> OK COUNT CLEAR   (the total goes back to 0)
//   WIFI [STATUS]         -> WIFI ... (one line of KEY=value fields, described in
//                            firmware/README.md; the network name goes last, as it may have
//                            spaces)
//   WIFI SSID <name>      -> OK WIFI SSID     (everything after the single space, 1-32 bytes)
//   WIFI PASS [<key>]     -> OK WIFI PASS     (empty for an open network; 8-63 characters, or 64
//                                              hex digits; never echoed back)
//   WIFI APPASS <key>     -> OK WIFI APPASS   (the board's own fallback network, 8-63 characters)
//   WIFI OTAPASS [<key>]  -> OK WIFI OTAPASS  (key of the updates over WiFi, 8-63 characters;
//                                              empty turns them off; at once)
//   WIFI CONNECT          -> OK WIFI CONNECT  (joins the stored network now;
//                                              ERR NOCONFIG WIFI CONNECT if there is none)
//   WIFI FORGET           -> OK WIFI FORGET   (drops the stored network; the fallback stays)
//                            The settings are kept in flash (NVS) and used at power-up.
//
//   PROFILE INFO          -> PROFILE INFO COUNT=<n> REV=<revision> MAX=<slots>
//   PROFILE GET <i>       -> PROFILE ITEM <i> <fields>   (i = 0 .. COUNT-1)
//   PROFILE PUT <fields>  -> OK PROFILE STORED, or OK PROFILE KEPT if the one stored with
//                            that name is as new or newer; ERR FULL PROFILE with no room.
//                            <fields>: <modified ms> <hz> <duty> <pulses, 0 continuous>
//                            <deleted 0|1> <name> (the name is everything after the single
//                            space, 1-64 bytes). See ProfileList: the apps share their
//                            profiles through the board. REV is also PREV in STATUS.
//
// Replies carry the values the hardware really produces after quantization,
// which can differ slightly from the requested ones.
//
// Unknown verb   -> ERR UNKNOWN <verb>
// Bad arguments  -> ERR BADARGS <verb>
// Line too long  -> ERR TOOLONG   (over kMaxLineLength characters; the line is dropped)
// Not now        -> ERR BUSY <verb>   (FREQ or DUTY during a burst, and the WIFI settings,
//                                       and PROFILE PUT, which write to flash; sent by the firmware, which
//                                       knows the state; the parser does not)
// Hardware       -> ERR HW <verb>     (START or BURST: the LEDC did not load the duty in
//                                       time; never seen. The output runs anyway, maybe
//                                       one period late; a burst still counts exactly.
//                                       WIFI settings: the flash write failed)
// WIFI errors name the sub-command too (ERR BADARGS WIFI PASS) but never echo its text.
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
    WifiStatus,
    WifiSsid,
    WifiPassword,
    WifiApPassword,
    WifiConnect,
    WifiForget,
    WifiOtaPassword,  // WIFI OTAPASS [<key>]: the key of the updates over WiFi (OTA)
    Version,          // VERSION: which firmware is running
    ProfileInfo,
    ProfileGet,       // numericArg: the index
    ProfilePut,       // profile
};

// Longest command line accepted, without the newline.
constexpr std::size_t kMaxLineLength = 200;

struct Command {
    CommandVerb verb = CommandVerb::Unknown;
    std::string rawVerb;   // as received, for error messages
    double numericArg = 0.0;
    bool argValid = false; // true if the arguments were valid (numeric or word)
    std::string textArg;   // WIFI SSID / PASS / APPASS / OTAPASS: the text, spaces included
    StoredProfile profile; // PROFILE PUT
};

// The <fields> of PROFILE PUT and PROFILE ITEM.
std::string formatProfile(const StoredProfile& profile);

// Parses a single line (without trailing newline) into a Command.
// Never throws; malformed input yields CommandVerb::Unknown or argValid=false.
Command parseCommand(const std::string& line);
