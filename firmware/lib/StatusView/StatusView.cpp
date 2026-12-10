#include "StatusView.h"

#include <cmath>
#include <cstdio>

namespace {

void toDecimalComma(std::string& s) {
    for (char& c : s) {
        if (c == '.') c = ',';
    }
}

// Formats v (0 <= v) with `decimals` decimals; tells how many digits came
// out before the point, after rounding.
std::string fixed(double v, int decimals, int& integerDigits) {
    char buffer[32];
    snprintf(buffer, sizeof(buffer), "%.*f", decimals, v);
    std::string s(buffer);
    const std::size_t point = s.find('.');
    integerDigits = static_cast<int>(point == std::string::npos ? s.size() : point);
    return s;
}

} // namespace

std::string formatGrouped(uint64_t value) {
    std::string digits = std::to_string(value);
    std::string out;
    const int n = static_cast<int>(digits.size());
    for (int i = 0; i < n; ++i) {
        if (i > 0 && (n - i) % 3 == 0) out += '.';
        out += digits[i];
    }
    return out;
}

std::string formatFrequency(double hz) {
    if (!std::isfinite(hz) || hz <= 0.0) return "0 Hz";
    static const char* const kUnits[] = {"Hz", "kHz", "MHz"};
    int unit = 0;
    double v = hz;
    while (unit < 2 && v >= 1000.0) {
        v /= 1000.0;
        ++unit;
    }
    // Six significant digits: 1 to 3 before the point. Rounding can carry
    // into one more digit (9,999996 -> 10,0000) or into the next unit
    // (999,9996 Hz -> 1,00000 kHz): try again with the new size.
    int before = v < 10.0 ? 1 : v < 100.0 ? 2 : 3;
    std::string s;
    for (int attempt = 0; attempt < 3; ++attempt) {
        int got = 0;
        s = fixed(v, 6 - before, got);
        if (got <= before) break;
        if (got > 3 && unit < 2) {
            v /= 1000.0;
            ++unit;
            before = 1;
        } else {
            before = got;
        }
    }
    toDecimalComma(s);
    return s + " " + kUnits[unit];
}

std::string formatPercent(double percent) {
    char buffer[32];
    snprintf(buffer, sizeof(buffer), "%.2f %%", std::isfinite(percent) ? percent : 0.0);
    std::string s(buffer);
    toDecimalComma(s);
    return s;
}

StatusLines describeStatus(const StatusSnapshot& s) {
    StatusLines l;
    l.output = s.output;
    l.frequency = formatFrequency(s.frequencyHz);
    if (s.output == OutputState::Burst) {
        l.outputDetail = "Ráfaga " + formatGrouped(s.burstDone) + " de " + formatGrouped(s.burstTotal);
    } else {
        l.outputDetail = "Ciclo de trabajo " + formatPercent(s.dutyPercent);
    }

    if (s.counterValid) {
        l.inputFrequency = "Entrada " + formatFrequency(s.counterHz);
        // Without duty: above about 2 kHz the counter divides the edges and
        // only sees the rising ones.
        l.inputDuty = s.counterDutyValid ? "Ciclo de trabajo " + formatPercent(s.counterDutyPercent)
                                         : "Ciclo de trabajo: hasta 2 kHz";
    } else {
        l.inputFrequency = "Entrada: sin señal";
    }
    l.total = "Total " + formatGrouped(s.counterTotal) + (s.counterTotal == 1 ? " pulso" : " pulsos");

    std::string clients;
    if (s.tcpClients == 1) {
        clients = " · 1 cliente";
    } else if (s.tcpClients > 1) {
        clients = " · " + std::to_string(s.tcpClients) + " clientes";
    }
    if (s.lab == LabNetwork::Joined) {
        l.network = "IP " + s.labIp + clients;
        if (s.apOn) l.network += " · respaldo";
    } else if (s.apOn) {
        l.network = "Respaldo " + s.apSsid + " · IP " + s.apIp + clients;
    } else if (s.lab == LabNetwork::Joining) {
        l.network = "Buscando la red...";
    } else {
        l.network = "Sin WiFi";
    }
    return l;
}

StatusLines describeUpdate(UpdatePhase phase, unsigned percent, const std::string& network) {
    StatusLines l;
    l.output = OutputState::Stopped;  // an update stops the output first
    l.network = network;
    switch (phase) {
        case UpdatePhase::Receiving:
            l.updating = true;
            l.frequency = "Actualizando " + std::to_string(percent > 100 ? 100 : percent) + " %";
            l.outputDetail = "La salida está parada";
            l.inputFrequency = "Firmware nuevo por WiFi";
            l.inputDuty = "No desenchufes la placa";
            break;
        case UpdatePhase::Done:
            l.updating = true;
            l.frequency = "Actualizado";
            l.outputDetail = "Reiniciando...";
            break;
        case UpdatePhase::Failed:
            l.frequency = "Actualización fallida";
            l.outputDetail = "Sigue el firmware de antes";
            l.inputFrequency = "La salida está parada";
            break;
    }
    return l;
}
