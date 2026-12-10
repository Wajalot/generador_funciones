#include "OtaService.h"

#include <ArduinoOTA.h>
#include <esp_ota_ops.h>

namespace {
constexpr uint32_t kFailureShowMs = 5000;  // how long the screen says an update failed
// How long the board waits for the next piece of the image, three times over
// before it gives up. ArduinoOTA's 1 s was too short: the WiFi to the board
// loses packets now and then (8 % of 100 pings once, with an RSSI of -45 dBm),
// TCP's retransmissions back off, and an update died at 4 % (10/12/2026).
constexpr int kReceiveTimeoutMs = 10000;
}

// The framework accepts a pending image as soon as it boots unless this says
// "later" (esp32-hal-misc.c, weak). Here OtaCheck decides, in update().
extern "C" bool verifyRollbackLater() {
    return true;
}

OtaService::OtaService(uint16_t port, StartFn onStart, PhaseFn onPhase)
    : port_(port), onStart_(std::move(onStart)), onPhase_(std::move(onPhase)) {}

OtaService::~OtaService() = default;

void OtaService::begin(const std::string& key) {
    key_ = key;
    const esp_partition_t* running = esp_ota_get_running_partition();
    if (running != nullptr) slot_ = running->label;
    esp_ota_img_states_t state;
    if (running != nullptr && esp_ota_get_state_partition(running, &state) == ESP_OK) {
        // Flashed over USB, the slot has no state (the call fails): Usb.
        image_ = state == ESP_OTA_IMG_PENDING_VERIFY ? Image::Pending
               : state == ESP_OTA_IMG_VALID         ? Image::Accepted
                                                    : Image::Usb;
    }
}

void OtaService::setKey(const std::string& key) {
    key_ = key;
    close();  // update() opens it again with the new key, if there is one
}

void OtaService::open() {
    ota_.reset(new ArduinoOTAClass());
    ota_->setPort(port_);
    ota_->setMdnsEnabled(false);  // the PC uses the IP; mDNS is not needed
    ota_->setPassword(key_.c_str());
    ota_->setRebootOnSuccess(true);
    ota_->setTimeout(kReceiveTimeoutMs);
    ota_->onStart([this] {
        started_ = true;
        lastPercent_ = 0;
        if (onStart_) onStart_();
        if (onPhase_) onPhase_(UpdatePhase::Receiving, 0);
    });
    ota_->onProgress([this](unsigned int done, unsigned int total) {
        const unsigned percent = total > 0 ? static_cast<unsigned>(uint64_t(done) * 100 / total) : 0;
        if (percent == lastPercent_) return;  // about 100 redraws in all, a few ms each
        lastPercent_ = percent;
        if (onPhase_) onPhase_(UpdatePhase::Receiving, percent);
    });
    ota_->onEnd([this] {
        if (onPhase_) onPhase_(UpdatePhase::Done, 100);
    });
    ota_->onError([this](ota_error_t) {
        // A wrong key or a bad invitation fail before onStart: nothing changed,
        // nothing to show. ArduinoOTA may report one failure twice.
        if (!started_) return;
        started_ = false;
        failed_ = true;
        failedAtMs_ = millis();
        if (onPhase_) onPhase_(UpdatePhase::Failed, lastPercent_);
    });
    ota_->begin();
}

void OtaService::close() {
    ota_.reset();  // its destructor closes the UDP socket
}

void OtaService::update(bool radioOn, bool busy, bool networkUp) {
    radioOn_ = radioOn;
    busy_ = busy;
    const bool want = radioOn && !busy && !key_.empty();
    if (want && !ota_) open();
    if (!want && ota_) close();
    if (ota_) ota_->handle();  // blocks while an image arrives

    // Reachable: the network is up and, but for a burst, the service listens.
    switch (check_.step(millis(), image_ == Image::Pending, networkUp && radioOn && !key_.empty())) {
        case OtaCheckAction::MarkValid:
            if (esp_ota_mark_app_valid_cancel_rollback() == ESP_OK) image_ = Image::Accepted;
            break;
        case OtaCheckAction::RollBack:
            esp_ota_mark_app_invalid_rollback_and_reboot();  // does not return if there is an older image
            break;
        case OtaCheckAction::None:
            break;
    }
}

const char* OtaService::state() const {
    if (key_.empty()) return "NOKEY";
    if (!radioOn_) return "OFF";
    if (busy_) return "BUSY";
    return "ON";
}

const char* OtaService::check() const {
    switch (image_) {
        case Image::Pending: return "PENDING";
        case Image::Accepted: return "OK";
        case Image::Usb: break;
    }
    return "-";
}

bool OtaService::showingFailure(uint32_t nowMs) const {
    return failed_ && nowMs - failedAtMs_ < kFailureShowMs;
}
