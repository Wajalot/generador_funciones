#pragma once

#include <cstdint>
#include <string>

// What the status screen says, as text. Pure logic, tested on the PC: the
// drawing side (lib/StatusDisplay) only places these lines on the panel.
//
// Numbers in Spanish style: decimal comma and thousands with a dot. Text in
// UTF-8 (the screen fonts cover Latin-1: "RÁFAGA", "señal").

enum class OutputState : uint8_t { Stopped, Running, Burst };
enum class LabNetwork : uint8_t { Off, Joining, Joined };
// An update over WiFi (OTA): while it arrives, once it is in (the board is
// about to restart), and when it fails (the old firmware goes on).
enum class UpdatePhase : uint8_t { Receiving, Done, Failed };

// Everything the screen needs, read from the generator, the counter and the
// WiFi.
struct StatusSnapshot {
    OutputState output = OutputState::Stopped;
    double frequencyHz = 0.0;  // the real one, after quantization
    double dutyPercent = 0.0;
    uint64_t burstDone = 0;    // during a burst: pulses out so far
    uint64_t burstTotal = 0;   // and pulses asked for

    uint64_t counterTotal = 0;
    bool counterValid = false;  // a frequency is being measured
    double counterHz = 0.0;
    bool counterDutyValid = false;
    double counterDutyPercent = 0.0;

    LabNetwork lab = LabNetwork::Off;
    std::string labIp;
    bool apOn = false;
    std::string apSsid;
    std::string apIp;
    unsigned tcpClients = 0;
};

// The screen, top to bottom (Joseba's layout, 10/12/2026): what the
// generator puts out, on green while it runs and on red while it is stopped;
// what the counter reads, in three big rows; and the network on a band.
struct StatusLines {
    OutputState output = OutputState::Stopped;  // picks the top block's colour
    std::string frequency;     // "1,00000 kHz"
    std::string outputDetail;  // "Ciclo de trabajo 50,00 %"; during a burst, "Ráfaga 1.234 de 5.000"
    std::string inputFrequency;  // "Entrada 998,520 Hz", "Entrada: sin señal"
    std::string inputDuty;       // "Ciclo de trabajo 50,00 %", "Ciclo de trabajo: hasta 2 kHz", ""
    std::string total;           // "Total 12.345.678 pulsos"
    std::string network;         // "IP 10.50.0.11 · 2 clientes", "Respaldo generador-4238 · IP 192.168.4.1"
    bool updating = false;       // an update over WiFi is under way: the top block goes amber

    bool operator==(const StatusLines& o) const {
        return output == o.output && updating == o.updating && frequency == o.frequency &&
               outputDetail == o.outputDetail &&
               inputFrequency == o.inputFrequency && inputDuty == o.inputDuty && total == o.total &&
               network == o.network;
    }
    bool operator!=(const StatusLines& o) const { return !(*this == o); }
};

// 12345678 -> "12.345.678".
std::string formatGrouped(uint64_t value);

// Six significant digits, in Hz under 1 kHz, kHz under 1 MHz, MHz above:
// "0,75000 Hz", "37,5004 Hz", "225,002 Hz", "1,00000 kHz", "33,3333 kHz".
std::string formatFrequency(double hz);

// Two decimals and a space before the sign: "50,00 %".
std::string formatPercent(double percent);

StatusLines describeStatus(const StatusSnapshot& s);

// The screen during an update over WiFi; network is describeStatus()'s line.
StatusLines describeUpdate(UpdatePhase phase, unsigned percent, const std::string& network);
