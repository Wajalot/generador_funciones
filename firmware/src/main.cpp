#include <Arduino.h>

#include "PulseGenerator.h"
#include "SerialProtocol.h"

namespace {
// GPIO chosen to avoid strapping pins and the octal PSRAM pins (26-32 on N16R8).
constexpr uint8_t kPulseOutputPin = 4;

PulseGenerator generator(kPulseOutputPin);

void printStatus() {
    Serial.printf("STATUS FREQ=%.2f DUTY=%.2f RUNNING=%d\n",
                  generator.frequencyHz(), generator.dutyPercent(), generator.running() ? 1 : 0);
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
            generator.setFrequencyHz(cmd.numericArg);
            Serial.printf("OK FREQ %.2f\n", generator.frequencyHz());
            break;

        case CommandVerb::SetDuty:
            if (!cmd.argValid) {
                Serial.println("ERR BADARGS DUTY");
                break;
            }
            generator.setDutyPercent(cmd.numericArg);
            Serial.printf("OK DUTY %.2f\n", generator.dutyPercent());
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
    generator.begin();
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
