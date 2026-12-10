#include "StatusDisplay.h"

#include <SPI.h>
#include <esp_timer.h>

namespace {

constexpr int16_t kWidth = 240;   // landscape
constexpr int16_t kHeight = 135;
constexpr uint8_t kRotation = 3;  // as Joseba has it on the bench, USB cable side; 1 turns it over
constexpr uint32_t kSpiHz = 40000000;
constexpr int16_t kMargin = 6;

constexpr uint16_t rgb(uint8_t r, uint8_t g, uint8_t b) {
    return static_cast<uint16_t>(((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3));
}

constexpr uint16_t kBackground = rgb(0, 0, 0);
constexpr uint16_t kText = rgb(255, 255, 255);
constexpr uint16_t kRunning = rgb(0, 130, 50);   // top block while the output runs (bursts too)
constexpr uint16_t kStopped = rgb(170, 20, 20);  // and while it is stopped
constexpr uint16_t kUpdating = rgb(180, 100, 0);  // during an update over WiFi
constexpr uint16_t kFooter = rgb(15, 40, 80);

// Layout, in pixels (Joseba's, 10/12/2026): on top, what the generator puts
// out, on green or red; below, what the counter reads, in three big rows;
// at the bottom, the network on a band.
constexpr int16_t kOutputHeight = 56;
constexpr int16_t kFrequencyBaseline = 30;
constexpr int16_t kOutputDetailBaseline = 50;
constexpr int16_t kInputFrequencyBaseline = 75;
constexpr int16_t kInputDutyBaseline = 94;
constexpr int16_t kTotalBaseline = 113;
constexpr int16_t kFooterTop = 117;
constexpr int16_t kFooterBaseline = 132;

// Biggest first; drawFitted() takes the first that fits.
const uint8_t* const kFrequencyFonts[] = {u8g2_font_logisoso24_tf, u8g2_font_logisoso22_tf,
                                          u8g2_font_logisoso20_tf};
const uint8_t* const kRowFonts[] = {u8g2_font_helvB14_tf, u8g2_font_helvB12_tf, u8g2_font_helvB10_tf};
const uint8_t* const kFooterFonts[] = {u8g2_font_helvB12_tf, u8g2_font_helvB10_tf, u8g2_font_helvR10_tf};

template <size_t N>
constexpr size_t count(const uint8_t* const (&)[N]) {
    return N;
}

} // namespace

StatusDisplay::StatusDisplay(const Pins& pins) : pins_(pins), tft_(pins.cs, pins.dc, pins.rst) {}

bool StatusDisplay::begin() {
    pinMode(pins_.backlight, OUTPUT);
    digitalWrite(pins_.backlight, LOW);  // dark until the first image is in
    // Only clock and data: the panel has no data-out line, so the default
    // MISO (GPIO19) stays free. The library's own SPI.begin() then does nothing.
    SPI.begin(pins_.sclk, -1, pins_.mosi, -1);
    tft_.init(135, 240);  // the library adds this panel's RAM offsets
    tft_.setSPISpeed(kSpiHz);
    tft_.setRotation(kRotation);
    tft_.fillScreen(kBackground);

    canvas_ = new (std::nothrow) GFXcanvas16(kWidth, kHeight);
    if (canvas_ == nullptr || canvas_->getBuffer() == nullptr) {
        delete canvas_;
        canvas_ = nullptr;
        return false;
    }
    text_.begin(*canvas_);
    text_.setFontMode(1);  // transparent: only the glyphs are drawn
    digitalWrite(pins_.backlight, HIGH);
    return true;
}

bool StatusDisplay::show(const StatusLines& lines) {
    if (canvas_ == nullptr || (drawn_ && lines == last_)) return false;
    const int64_t start = esp_timer_get_time();
    draw(lines);
    tft_.drawRGBBitmap(0, 0, canvas_->getBuffer(), kWidth, kHeight);
    lastDrawUs_ = static_cast<uint32_t>(esp_timer_get_time() - start);
    last_ = lines;
    drawn_ = true;
    return true;
}

void StatusDisplay::draw(const StatusLines& lines) {
    GFXcanvas16& c = *canvas_;
    const int16_t width = kWidth - 2 * kMargin;
    c.fillScreen(kBackground);

    const uint16_t top = lines.updating                       ? kUpdating
                       : lines.output == OutputState::Stopped ? kStopped
                                                              : kRunning;
    c.fillRect(0, 0, kWidth, kOutputHeight, top);
    drawFitted(lines.frequency, kMargin, kFrequencyBaseline, width, kFrequencyFonts, count(kFrequencyFonts), kText);
    drawFitted(lines.outputDetail, kMargin, kOutputDetailBaseline, width, kRowFonts, count(kRowFonts), kText);

    drawFitted(lines.inputFrequency, kMargin, kInputFrequencyBaseline, width, kRowFonts, count(kRowFonts), kText);
    drawFitted(lines.inputDuty, kMargin, kInputDutyBaseline, width, kRowFonts, count(kRowFonts), kText);
    drawFitted(lines.total, kMargin, kTotalBaseline, width, kRowFonts, count(kRowFonts), kText);

    c.fillRect(0, kFooterTop, kWidth, kHeight - kFooterTop, kFooter);
    drawFitted(lines.network, kMargin, kFooterBaseline, width, kFooterFonts, count(kFooterFonts), kText);
}

void StatusDisplay::drawFitted(const std::string& text, int16_t x, int16_t y, int16_t maxWidth,
                               const uint8_t* const* fonts, size_t fontCount, uint16_t color) {
    for (size_t i = 0; i < fontCount; ++i) {
        text_.setFont(fonts[i]);
        if (text_.getUTF8Width(text.c_str()) <= maxWidth || i + 1 == fontCount) break;
    }
    text_.setForegroundColor(color);
    text_.drawUTF8(x, y, text.c_str());
}
