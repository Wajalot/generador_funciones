#pragma once

#include <driver/pcnt.h>
#include <esp_intr_alloc.h>

// The PCNT interrupt service is shared by every PCNT unit (the counter input
// and the burst readback). Installing it twice works, but ESP-IDF prints an
// error line on the serial port, where the PC is listening for replies.
// This installs it once, whoever asks first. Call it from one task only.
//
// It goes in IRAM (ESP_INTR_FLAG_IRAM) so that a flash write (NVS, WiFi
// settings) cannot hold it back: the burst cut has microseconds to act.
// So every handler added with pcnt_isr_handler_add() must be IRAM_ATTR and
// touch only registers and DRAM: no driver calls, no flash constants.
inline bool ensurePcntIsrService() {
    static bool installed = false;
    if (installed) return true;
    const esp_err_t err = pcnt_isr_service_install(ESP_INTR_FLAG_IRAM);
    installed = (err == ESP_OK || err == ESP_ERR_INVALID_STATE);
    return installed;
}
