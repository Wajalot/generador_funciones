#pragma once

#include <Arduino.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>
#include <U8g2_for_Adafruit_GFX.h>

#include "StatusView.h"

// The ideaspark board's 1.14" ST7789 panel (135x240, used landscape): shows
// the StatusLines that lib/StatusView writes.
//
// The image is built in memory (a GFXcanvas16, 65 KB of RAM) and sent to the
// panel in one go, so nothing flickers. It is only redrawn when a line
// changes. Sending it takes the loop a few milliseconds; the bursts do not
// depend on the loop (they are cut from an interrupt).
//
// Fonts: U8g2's, which cover Latin-1 (Adafruit's cover ASCII only).
class StatusDisplay {
public:
    struct Pins {
        int8_t mosi;
        int8_t sclk;
        int8_t cs;
        int8_t dc;
        int8_t rst;
        int8_t backlight;
    };

    explicit StatusDisplay(const Pins& pins);

    // Starts the panel and lights it; false if the image buffer did not fit
    // in memory (then show() does nothing).
    bool begin();

    // Draws the lines if they changed since the last call; true if it drew.
    bool show(const StatusLines& lines);

    // How long the last redraw took, building and sending, in microseconds.
    uint32_t lastDrawUs() const { return lastDrawUs_; }

private:
    void draw(const StatusLines& lines);
    // Draws text with the first font that fits in maxWidth.
    void drawFitted(const std::string& text, int16_t x, int16_t y, int16_t maxWidth, const uint8_t* const* fonts,
                    size_t fontCount, uint16_t color);

    Pins pins_;
    Adafruit_ST7789 tft_;
    GFXcanvas16* canvas_ = nullptr;
    U8G2_FOR_ADAFRUIT_GFX text_;
    StatusLines last_;
    bool drawn_ = false;
    uint32_t lastDrawUs_ = 0;
};
