#include "CounterLogic.h"

CounterMeasurement measureWindow(const CounterWindow& window, uint32_t prescale, double tickHz) {
    CounterMeasurement m;
    if (window.intervals == 0 || window.periodTicks == 0 || prescale == 0 || tickHz <= 0.0) {
        return m;
    }

    const double periods = static_cast<double>(window.intervals) * prescale;
    const double periodTicks = static_cast<double>(window.periodTicks) / periods;
    m.valid = true;
    m.periodS = periodTicks / tickHz;
    m.frequencyHz = tickHz / periodTicks;

    if (prescale == 1 && window.highPulses > 0) {
        const double highTicks = static_cast<double>(window.highTicks) / window.highPulses;
        double duty = 100.0 * highTicks / periodTicks;
        if (duty < 0.0) duty = 0.0;
        if (duty > 100.0) duty = 100.0;
        m.dutyValid = true;
        m.dutyPercent = duty;
    }
    return m;
}

CounterMeasurement keepDuty(const CounterMeasurement& previous, CounterMeasurement current, uint32_t prescale) {
    if (prescale == 1 && current.valid && !current.dutyValid && previous.valid && previous.dutyValid) {
        current.dutyValid = true;
        current.dutyPercent = previous.dutyPercent;
    }
    return current;
}

uint32_t choosePrescale(double estimatedHz, uint32_t currentPrescale, double maxCapturesPerSecond) {
    if (currentPrescale < 1) currentPrescale = 1;
    if (currentPrescale > kMaxCapturePrescale) currentPrescale = kMaxCapturePrescale;
    if (!(estimatedHz > 0.0) || !(maxCapturesPerSecond > 0.0)) {
        // No signal (or nonsense): keep what there is; the next estimate decides.
        return currentPrescale;
    }

    // Smallest power of two that keeps the capture rate under the maximum.
    uint32_t ideal = 1;
    while (ideal < kMaxCapturePrescale && estimatedHz / ideal > maxCapturesPerSecond) {
        ideal *= 2;
    }

    if (ideal > currentPrescale) return ideal;  // too many captures: go up now
    if (ideal < currentPrescale && estimatedHz / currentPrescale < maxCapturesPerSecond / 4.0) {
        return ideal;                           // well below: come down
    }
    return currentPrescale;
}
