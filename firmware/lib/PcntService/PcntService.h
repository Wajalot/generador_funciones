#pragma once

#include <driver/pcnt.h>

// The PCNT interrupt service is shared by every PCNT unit (the counter input
// and the burst readback). Installing it twice works, but ESP-IDF prints an
// error line on the serial port, where the PC is listening for replies.
// This installs it once, whoever asks first. Call it from one task only.
inline bool ensurePcntIsrService() {
    static bool installed = false;
    if (installed) return true;
    const esp_err_t err = pcnt_isr_service_install(0);  // not in IRAM: handlers may use flash
    installed = (err == ESP_OK || err == ESP_ERR_INVALID_STATE);
    return installed;
}
