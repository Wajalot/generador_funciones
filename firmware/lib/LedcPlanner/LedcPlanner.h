#pragma once

#include <cstdint>

// Chooses the LEDC timer divider and duty resolution for a target frequency.
// Pure logic (no Arduino / ESP-IDF) so it can be unit-tested on the host.
//
// LEDC output frequency:
//   f = clockHz * 256 / (divider * 2^bits)
// where divider is fixed-point 10.8 (8 fractional bits, 256 == 1.0) and bits
// is the duty resolution. For a given f, divider * 2^bits is fixed: more duty
// bits mean a smaller divider and coarser frequency steps. planLedc() picks
// the best trade-off (see the cost function in the .cpp).
//
// Why this exists: the Arduino ledc API takes an integer frequency (37.5 Hz
// became 37 Hz) and a fixed resolution (low frequencies failed silently).

struct LedcLimits {
    double clockHz = 80e6;                 // APB clock, derived from the crystal
    uint8_t maxBits = 20;                  // ESP32 classic: 20 (ESP32-S3: 14)
    uint32_t minDivider = 256;             // 1.0 in 10.8 fixed point
    uint32_t maxDivider = (1u << 18) - 1;  // 18-bit divider register
};

struct LedcPlan {
    bool ok = false;
    uint32_t divider = 0;   // 10.8 fixed point, as ledc_timer_set() expects
    uint8_t bits = 0;       // duty resolution
    double actualHz = 0.0;  // what the hardware will really output
};

// ok == false if the frequency cannot be produced (or is not a positive number).
LedcPlan planLedc(double targetHz, const LedcLimits& limits = LedcLimits{});

// Duty in hardware counts, 0 .. 2^bits (2^bits = always high on ESP32 LEDC).
// Out-of-range or NaN percentages are clamped to 0..100.
uint32_t dutyCounts(double percent, uint8_t bits);
double dutyPercentFromCounts(uint32_t counts, uint8_t bits);
