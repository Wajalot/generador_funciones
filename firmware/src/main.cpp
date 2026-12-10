#include <Arduino.h>
#include <esp_log.h>

#include "CommandServer.h"
#include "LineAssembler.h"
#include "OtaService.h"
#include "ProfileService.h"
#include "PulseCounter.h"
#include "PulseGenerator.h"
#include "SerialProtocol.h"
#include "StatusDisplay.h"
#include "StatusView.h"
#include "WifiLink.h"

namespace {
// ideaspark ESP32 board: GPIO22 is free (the display uses 23, 18, 15, 2, 4
// and 32). GPIO27 stays free for a second channel/sync output.
constexpr uint8_t kPulseOutputPin = 22;
// Counter input: GPIO35 is input only, with no internal pull resistors, so
// it floats (and may count noise) with nothing connected.
constexpr uint8_t kCounterInputPin = 35;
// TCP port of the protocol: 5025 is the usual one for instruments that take
// text commands over a raw socket (SCPI). The lab firewall lets it through.
constexpr uint16_t kCommandPort = 5025;
// The board's screen: SPI on 23 (MOSI) and 18 (SCLK), CS 15, DC 2 (also the
// on-board LED, which flickers while the screen is written), RST 4 and the
// backlight on 32.
constexpr StatusDisplay::Pins kDisplayPins = {23, 18, 15, 2, 4, 32};
constexpr uint32_t kScreenPeriodMs = 200;  // at most 5 redraws a second, and only on changes
// Updates over WiFi: ArduinoOTA's usual port (UDP). The PC end (tools/ota.py)
// waits for the board on TCP 3233; the lab firewall has to let both through.
constexpr uint16_t kOtaPort = 3232;

// Set by scripts/version.py at build time.
#ifndef FIRMWARE_VERSION
#define FIRMWARE_VERSION "unknown"
#endif
#ifndef FIRMWARE_BUILT
#define FIRMWARE_BUILT "unknown"
#endif

void handleLine(const std::string& line, Print& out);
void showUpdate(UpdatePhase phase, unsigned percent);

PulseGenerator generator(kPulseOutputPin);
PulseCounter counter(kCounterInputPin);
WifiLink wifi;
CommandServer server(kCommandPort, kMaxLineLength, handleLine);
LineAssembler usbLines(kMaxLineLength);
StatusDisplay display(kDisplayPins);
ProfileService profiles;
OtaService ota(kOtaPort, [] { generator.stop(); }, showUpdate);

OutputState outputState(const PulseGenerator::BurstProgress& burst) {
    return burst.active         ? OutputState::Burst
         : generator.running() ? OutputState::Running
                               : OutputState::Stopped;
}

StatusSnapshot snapshot() {
    StatusSnapshot s;
    const PulseGenerator::BurstProgress burst = generator.burstProgress();
    s.output = outputState(burst);
    s.frequencyHz = generator.frequencyHz();
    s.dutyPercent = generator.dutyPercent();
    if (s.output == OutputState::Burst) {
        s.burstDone = burst.emitted;
        s.burstTotal = burst.requested;
    }

    const CounterMeasurement& m = counter.measurement();
    s.counterTotal = counter.total();
    s.counterValid = m.valid;
    s.counterHz = m.frequencyHz;
    s.counterDutyValid = m.valid && m.dutyValid;
    s.counterDutyPercent = m.dutyPercent;

    const WifiInfo w = wifi.info();
    s.lab = w.lab == WifiInfo::Lab::Joined    ? LabNetwork::Joined
          : w.lab == WifiInfo::Lab::Joining ? LabNetwork::Joining
                                            : LabNetwork::Off;
    s.labIp = w.ip.c_str();
    s.apOn = w.apOn;
    s.apSsid = w.apSsid;
    s.apIp = w.apIp.c_str();
    s.tcpClients = server.clients();
    return s;
}

// Called from inside OtaService::update() while an image arrives: the loop
// is blocked then, so the screen is drawn from here.
void showUpdate(UpdatePhase phase, unsigned percent) {
    display.show(describeUpdate(phase, percent, describeStatus(snapshot()).network));
}

void printStatus(Print& out) {
    // Reports what the hardware really outputs (quantized), not what was asked.
    // MODE and REQUESTED came later than the rest: clients read the fields by
    // name, so new ones go at the end.
    const PulseGenerator::BurstProgress burst = generator.burstProgress();
    const OutputState state = outputState(burst);
    const char* mode = state == OutputState::Burst     ? "BURST"
                     : state == OutputState::Running   ? "CONTINUOUS"
                                                       : "STOPPED";
    out.printf("STATUS FREQ=%.4f DUTY=%.3f RUNNING=%d BITS=%u BURST=%llu PULSES=%llu MODE=%s REQUESTED=%llu PREV=%lu\n",
                  generator.frequencyHz(), generator.dutyPercent(), generator.running() ? 1 : 0,
                  generator.dutyBits(), static_cast<unsigned long long>(burst.remaining()),
                  static_cast<unsigned long long>(burst.emitted), mode,
                  static_cast<unsigned long long>(burst.requested),
                  static_cast<unsigned long>(profiles.revision()));
}

void handleProfile(const Command& cmd, Print& out) {
    const ProfileList& list = profiles.list();
    if (cmd.verb == CommandVerb::ProfileInfo) {
        if (!cmd.argValid) {
            out.print("ERR BADARGS PROFILE\n");
            return;
        }
        out.printf("PROFILE INFO COUNT=%u REV=%lu MAX=%u\n", static_cast<unsigned>(list.size()),
                   static_cast<unsigned long>(profiles.revision()), static_cast<unsigned>(kMaxProfiles));
        return;
    }
    if (cmd.verb == CommandVerb::ProfileGet) {
        const std::size_t i = static_cast<std::size_t>(cmd.numericArg);
        if (!cmd.argValid || i >= list.size()) {
            out.print("ERR BADARGS PROFILE\n");
            return;
        }
        out.printf("PROFILE ITEM %u %s\n", static_cast<unsigned>(i), formatProfile(list.at(i)).c_str());
        return;
    }
    if (!cmd.argValid) {
        out.print("ERR BADARGS PROFILE\n");
        return;
    }
    if (generator.burstActive()) {  // a flash write, as with the WIFI settings
        out.print("ERR BUSY PROFILE\n");
        return;
    }
    switch (profiles.put(cmd.profile)) {
        case ProfileService::Put::Stored: out.print("OK PROFILE STORED\n"); break;
        case ProfileService::Put::Kept: out.print("OK PROFILE KEPT\n"); break;
        case ProfileService::Put::Full: out.print("ERR FULL PROFILE\n"); break;
        case ProfileService::Put::FlashError: out.print("ERR HW PROFILE\n"); break;
    }
}

void printCount(Print& out) {
    const CounterMeasurement& m = counter.measurement();
    const unsigned long long total = counter.total();
    char duty[16] = "-";
    if (m.valid && m.dutyValid) {
        snprintf(duty, sizeof(duty), "%.3f", m.dutyPercent);
    }
    out.printf("COUNT TOTAL=%llu FREQ=%.8g DUTY=%s LEVEL=%d\n", total, m.valid ? m.frequencyHz : 0.0,
                  duty, counter.level() ? 1 : 0);
}

const char* wifiSubCommand(CommandVerb verb) {
    switch (verb) {
        case CommandVerb::WifiSsid: return "SSID";
        case CommandVerb::WifiPassword: return "PASS";
        case CommandVerb::WifiApPassword: return "APPASS";
        case CommandVerb::WifiConnect: return "CONNECT";
        case CommandVerb::WifiForget: return "FORGET";
        case CommandVerb::WifiOtaPassword: return "OTAPASS";
        default: return nullptr;  // STATUS, or a sub-command that does not exist
    }
}

// WIFI ...: replies name the sub-command and never echo its text (it may be
// a password).
void handleWifi(const Command& cmd, Print& out) {
    const char* sub = wifiSubCommand(cmd.verb);
    if (!cmd.argValid) {
        out.printf("ERR BADARGS WIFI%s%s\n", sub ? " " : "", sub ? sub : "");
        return;
    }
    const bool writesFlash = cmd.verb == CommandVerb::WifiSsid || cmd.verb == CommandVerb::WifiPassword ||
                             cmd.verb == CommandVerb::WifiApPassword || cmd.verb == CommandVerb::WifiForget ||
                             cmd.verb == CommandVerb::WifiOtaPassword;
    // A flash write stops both cores' caches for a few milliseconds. The burst
    // interrupt runs from IRAM and would survive it, but there is no need to
    // test that during a burst.
    if (writesFlash && generator.burstActive()) {
        out.printf("ERR BUSY WIFI %s\n", sub);
        return;
    }
    bool ok = true;
    switch (cmd.verb) {
        case CommandVerb::WifiStatus:
            wifi.printStatus(out, server.port(), server.clients(), ota.state());
            return;
        case CommandVerb::WifiSsid:
            ok = wifi.setSsid(cmd.textArg);
            break;
        case CommandVerb::WifiPassword:
            ok = wifi.setPassword(cmd.textArg);
            break;
        case CommandVerb::WifiApPassword:
            ok = wifi.setApPassword(cmd.textArg);
            break;
        case CommandVerb::WifiConnect:
            if (!wifi.connect()) {
                out.print("ERR NOCONFIG WIFI CONNECT\n");
                return;
            }
            break;
        case CommandVerb::WifiForget:
            ok = wifi.forget();
            break;
        case CommandVerb::WifiOtaPassword:
            ok = wifi.setOtaPassword(cmd.textArg);
            if (ok) ota.setKey(cmd.textArg);
            break;
        default:
            break;
    }
    out.printf(ok ? "OK WIFI %s\n" : "ERR HW WIFI %s\n", sub);
}

void handleCommand(const Command& cmd, Print& out) {
    switch (cmd.verb) {
        case CommandVerb::Ping:
            out.print("PONG\n");
            break;

        case CommandVerb::Version:
            out.printf("VERSION FW=%s BUILT=%s SLOT=%s CHECK=%s\n", FIRMWARE_VERSION, FIRMWARE_BUILT, ota.slot(),
                       ota.check());
            break;

        case CommandVerb::SetFrequency:
            if (!cmd.argValid) {
                out.print("ERR BADARGS FREQ\n");
                break;
            }
            if (generator.burstActive()) {
                out.print("ERR BUSY FREQ\n");
                break;
            }
            if (!generator.setFrequencyHz(cmd.numericArg)) {
                out.print("ERR BADARGS FREQ\n");
                break;
            }
            out.printf("OK FREQ %.4f\n", generator.frequencyHz());
            break;

        case CommandVerb::SetDuty:
            if (!cmd.argValid) {
                out.print("ERR BADARGS DUTY\n");
                break;
            }
            if (generator.burstActive()) {
                out.print("ERR BUSY DUTY\n");
                break;
            }
            generator.setDutyPercent(cmd.numericArg);
            out.printf("OK DUTY %.3f\n", generator.dutyPercent());
            break;

        case CommandVerb::Start:
            // ERR HW: running anyway, but maybe one period late (never seen).
            out.print(generator.start() ? "OK START\n" : "ERR HW START\n");
            break;

        case CommandVerb::Stop:
            generator.stop();
            out.print("OK STOP\n");
            break;

        case CommandVerb::Status:
            printStatus(out);
            break;

        case CommandVerb::Burst: {
            if (!cmd.argValid) {
                out.print("ERR BADARGS BURST\n");
                break;
            }
            const uint32_t pulses = static_cast<uint32_t>(cmd.numericArg);
            switch (generator.startBurst(pulses)) {
                case BurstStart::Ok:
                    out.printf("OK BURST %lu\n", static_cast<unsigned long>(pulses));
                    break;
                case BurstStart::NoEdges:
                    out.print("ERR BADARGS BURST\n");  // duty at 0 or 100 %: no pulses to count
                    break;
                case BurstStart::DutyNotLoaded:
                    // Running anyway, maybe one period late; the count stays exact.
                    out.print("ERR HW BURST\n");
                    break;
            }
            break;
        }

        case CommandVerb::Count:
            if (!cmd.argValid) {
                out.print("ERR BADARGS COUNT\n");
                break;
            }
            printCount(out);
            break;

        case CommandVerb::CountClear:
            counter.clear();
            out.print("OK COUNT CLEAR\n");
            break;

        case CommandVerb::WifiStatus:
        case CommandVerb::WifiSsid:
        case CommandVerb::WifiPassword:
        case CommandVerb::WifiApPassword:
        case CommandVerb::WifiConnect:
        case CommandVerb::WifiForget:
        case CommandVerb::WifiOtaPassword:
            handleWifi(cmd, out);
            break;

        case CommandVerb::ProfileInfo:
        case CommandVerb::ProfileGet:
        case CommandVerb::ProfilePut:
            handleProfile(cmd, out);
            break;

        case CommandVerb::Unknown:
        default:
            out.printf("ERR UNKNOWN %s\n", cmd.rawVerb.c_str());
            break;
    }
}

void handleLine(const std::string& line, Print& out) {
    handleCommand(parseCommand(line), out);
}
} // namespace

void setup() {
    Serial.begin(115200);
    // The USB port carries the protocol: driver logs on it would break it.
    esp_log_level_set("*", ESP_LOG_NONE);
    if (!generator.begin()) {
        Serial.print("ERR INIT LEDC\n");
    }
    if (!counter.begin()) {
        Serial.print("ERR INIT COUNTER\n");
    }
    if (!display.begin()) {
        Serial.print("ERR INIT DISPLAY\n");
    }
    wifi.begin();
    profiles.begin();
    ota.begin(wifi.otaPassword());
}

void loop() {
    counter.update();
    generator.update();

    while (Serial.available() > 0) {
        switch (usbLines.feed(static_cast<char>(Serial.read()))) {
            case LineAssembler::Result::Line:
                handleLine(usbLines.line(), Serial);
                break;
            case LineAssembler::Result::TooLong:
                Serial.print("ERR TOOLONG\n");
                break;
            case LineAssembler::Result::None:
                break;
        }
    }

    wifi.update();
    server.update(wifi.radioOn());
    ota.update(wifi.radioOn(), generator.burstActive(), wifi.networkUp());

    static uint32_t lastScreenMs = 0;
    if (millis() - lastScreenMs >= kScreenPeriodMs) {
        lastScreenMs = millis();
        // A failed update stays on the screen a few seconds before the status.
        if (!ota.showingFailure(lastScreenMs)) display.show(describeStatus(snapshot()));
    }
}
