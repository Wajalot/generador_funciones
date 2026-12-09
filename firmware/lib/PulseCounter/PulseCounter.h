#pragma once

#include <cstdint>

#include "CounterLogic.h"

// Pulse counter and frequency meter on one input pin of a classic ESP32.
//
// - PCNT unit 0 counts every rising edge, with no CPU load; its 16-bit
//   counter is extended to 64 bits in an interrupt. That is the total.
// - MCPWM0 capture channel 0 timestamps the edges with the 80 MHz APB clock
//   for the reciprocal frequency measurement (lib/CounterLogic): both edges
//   (frequency and duty) below ~2 kHz, every N-th rising edge above it.
//
// Both peripherals read the same pin through the GPIO matrix. There is one
// instance, because the peripherals are fixed (PCNT unit 0, MCPWM0 capture 0).
// All methods must be called from the same task, the one that called begin()
// (the Arduino loop): the interrupts are allocated on its core, and total()
// relies on that to read the counter consistently.
class PulseCounter {
public:
    explicit PulseCounter(uint8_t inputPin);

    bool begin();

    // Housekeeping: adjusts the capture prescaler, re-arms the capture
    // interrupt after an overload and closes the measurement window every
    // second. Call it often from loop().
    void update();

    uint64_t total();  // rising edges since begin() or the last clear()
    void clear();

    // Last measurement; invalid when there is no signal (or not yet two edges).
    const CounterMeasurement& measurement() const { return last_; }
    bool level() const;               // current logic level of the input
    uint32_t prescale() const { return prescale_; }

private:
    void applyPrescale(uint32_t prescale);

    uint8_t pin_;
    uint32_t prescale_ = 1;
    double tickHz_ = 80e6;
    int64_t lastTickUs_ = 0;
    uint64_t lastTickTotal_ = 0;
    int64_t windowStartUs_ = 0;
    CounterMeasurement last_;
};
