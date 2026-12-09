#include "LedcPlanner.h"

#include <cmath>

LedcPlan planLedc(double targetHz, const LedcLimits& limits) {
    LedcPlan best;
    if (!(targetHz > 0.0) || !std::isfinite(targetHz)) return best;

    double bestCost = 0.0;
    for (uint8_t bits = 1; bits <= limits.maxBits; ++bits) {
        const double counts = static_cast<double>(1u << bits);
        const double ideal = limits.clockHz * 256.0 / (targetHz * counts);
        if (ideal < limits.minDivider - 0.5 || ideal > limits.maxDivider + 0.5) continue;

        const auto divider = static_cast<uint32_t>(std::llround(ideal));
        if (divider < limits.minDivider || divider > limits.maxDivider) continue;

        const double actual = limits.clockHz * 256.0 / (static_cast<double>(divider) * counts);
        const double freqError = std::fabs(actual - targetHz) / targetHz;
        // Cost: relative frequency error plus a quarter of the duty step.
        // E.g. 10 duty bits (0.1 % steps) "cost" the same as 0.024 % of
        // frequency error. Frequency accuracy dominates, but we don't throw
        // away duty resolution for a negligible frequency gain.
        const double cost = freqError + 0.25 / counts;

        if (!best.ok || cost < bestCost) {
            best.ok = true;
            best.divider = divider;
            best.bits = bits;
            best.actualHz = actual;
            bestCost = cost;
        }
    }
    return best;
}

uint32_t dutyCounts(double percent, uint8_t bits) {
    double p = percent;
    if (!(p >= 0.0)) p = 0.0;  // also catches NaN
    if (p > 100.0) p = 100.0;
    return static_cast<uint32_t>(std::llround(p / 100.0 * static_cast<double>(1u << bits)));
}

double dutyPercentFromCounts(uint32_t counts, uint8_t bits) {
    return 100.0 * static_cast<double>(counts) / static_cast<double>(1u << bits);
}
