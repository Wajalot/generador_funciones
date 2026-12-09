#include <Arduino.h>

#include "PulseGenerator.h"
#include "SerialProtocol.h"

namespace {
// CYD (ESP32-2432S028): IO22 is free and exposed on connector CN1
// (GND, IO22, IO27, 3V3). IO27 stays free for a second channel/sync output.
constexpr uint8_t kPulseOutputPin = 22;

PulseGenerator generator(kPulseOutputPin);

void printStatus() {
    // Reports what the hardware really outputs (quantized), not what was asked.
    Serial.printf("STATUS FREQ=%.4f DUTY=%.3f RUNNING=%d BITS=%u\n", generator.frequencyHz(),
                  generator.dutyPercent(), generator.running() ? 1 : 0, generator.dutyBits());
}

void handleCommand(const Command& cmd) {
    switch (cmd.verb) {
        case CommandVerb::Ping:
            Serial.println("PONG");
            break;

        case CommandVerb::SetFrequency:
            if (!cmd.argValid) {
                Serial.println("ERR BADARGS FREQ");
                break;
            }
            if (!generator.setFrequencyHz(cmd.numericArg)) {
                Serial.println("ERR BADARGS FREQ");
                break;
            }
            Serial.printf("OK FREQ %.4f\n", generator.frequencyHz());
            break;

        case CommandVerb::SetDuty:
            if (!cmd.argValid) {
                Serial.println("ERR BADARGS DUTY");
                break;
            }
            generator.setDutyPercent(cmd.numericArg);
            Serial.printf("OK DUTY %.3f\n", generator.dutyPercent());
            break;

        case CommandVerb::Start:
            generator.start();
            Serial.println("OK START");
            break;

        case CommandVerb::Stop:
            generator.stop();
            Serial.println("OK STOP");
            break;

        case CommandVerb::Status:
            printStatus();
            break;

        case CommandVerb::Unknown:
        default:
            Serial.printf("ERR UNKNOWN %s\n", cmd.rawVerb.c_str());
            break;
    }
}
} // namespace

void setup() {
    Serial.begin(115200);
    if (!generator.begin()) {
        Serial.println("ERR INIT LEDC");
    }
}

void loop() {
    static std::string lineBuffer;

    while (Serial.available() > 0) {
        const char c = static_cast<char>(Serial.read());
        if (c == '\n') {
            if (!lineBuffer.empty() && lineBuffer.back() == '\r') {
                lineBuffer.pop_back();
            }
            if (!lineBuffer.empty()) {
                handleCommand(parseCommand(lineBuffer));
            }
            lineBuffer.clear();
        } else {
            lineBuffer += c;
        }
    }
}
