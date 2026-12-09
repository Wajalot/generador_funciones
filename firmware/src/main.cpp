#include <Arduino.h>

#include "PulseCounter.h"
#include "PulseGenerator.h"
#include "SerialProtocol.h"

namespace {
// ideaspark ESP32 board: GPIO22 is free (the display uses 23, 18, 15, 2, 4
// and 32). GPIO27 stays free for a second channel/sync output.
constexpr uint8_t kPulseOutputPin = 22;
// Counter input: GPIO35 is input only, with no internal pull resistors, so
// it floats (and may count noise) with nothing connected.
constexpr uint8_t kCounterInputPin = 35;

PulseGenerator generator(kPulseOutputPin);
PulseCounter counter(kCounterInputPin);

void printStatus() {
    // Reports what the hardware really outputs (quantized), not what was asked.
    Serial.printf("STATUS FREQ=%.4f DUTY=%.3f RUNNING=%d BITS=%u BURST=%llu PULSES=%llu\n",
                  generator.frequencyHz(), generator.dutyPercent(), generator.running() ? 1 : 0,
                  generator.dutyBits(), static_cast<unsigned long long>(generator.burstRemaining()),
                  static_cast<unsigned long long>(generator.burstEmitted()));
}

void printCount() {
    const CounterMeasurement& m = counter.measurement();
    const unsigned long long total = counter.total();
    char duty[16] = "-";
    if (m.valid && m.dutyValid) {
        snprintf(duty, sizeof(duty), "%.3f", m.dutyPercent);
    }
    Serial.printf("COUNT TOTAL=%llu FREQ=%.8g DUTY=%s LEVEL=%d\n", total, m.valid ? m.frequencyHz : 0.0,
                  duty, counter.level() ? 1 : 0);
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
            if (generator.burstActive()) {
                Serial.println("ERR BUSY FREQ");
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
            if (generator.burstActive()) {
                Serial.println("ERR BUSY DUTY");
                break;
            }
            generator.setDutyPercent(cmd.numericArg);
            Serial.printf("OK DUTY %.3f\n", generator.dutyPercent());
            break;

        case CommandVerb::Start:
            // ERR HW: running anyway, but maybe one period late (never seen).
            Serial.println(generator.start() ? "OK START" : "ERR HW START");
            break;

        case CommandVerb::Stop:
            generator.stop();
            Serial.println("OK STOP");
            break;

        case CommandVerb::Status:
            printStatus();
            break;

        case CommandVerb::Burst: {
            if (!cmd.argValid) {
                Serial.println("ERR BADARGS BURST");
                break;
            }
            const uint32_t pulses = static_cast<uint32_t>(cmd.numericArg);
            switch (generator.startBurst(pulses)) {
                case BurstStart::Ok:
                    Serial.printf("OK BURST %lu\n", static_cast<unsigned long>(pulses));
                    break;
                case BurstStart::NoEdges:
                    Serial.println("ERR BADARGS BURST");  // duty at 0 or 100 %: no pulses to count
                    break;
                case BurstStart::DutyNotLoaded:
                    // Running anyway, maybe one period late; the count stays exact.
                    Serial.println("ERR HW BURST");
                    break;
            }
            break;
        }

        case CommandVerb::Count:
            if (!cmd.argValid) {
                Serial.println("ERR BADARGS COUNT");
                break;
            }
            printCount();
            break;

        case CommandVerb::CountClear:
            counter.clear();
            Serial.println("OK COUNT CLEAR");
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
    if (!counter.begin()) {
        Serial.println("ERR INIT COUNTER");
    }
}

void loop() {
    static std::string lineBuffer;

    counter.update();
    generator.update();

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
