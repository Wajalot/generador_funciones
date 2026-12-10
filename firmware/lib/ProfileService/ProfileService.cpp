#include "ProfileService.h"

#include <nvs.h>
#include <nvs_flash.h>

#include <cstdio>
#include <string>

#include "SerialProtocol.h"

namespace {

constexpr const char* kNamespace = "profiles";
constexpr const char* kRevisionKey = "rev";

void slotKey(char (&key)[8], std::size_t slot) {
    snprintf(key, sizeof(key), "p%u", static_cast<unsigned>(slot));
}

}  // namespace

void ProfileService::begin() {
    nvs_flash_init();  // already done by the framework; harmless
    nvs_handle_t handle;
    if (nvs_open(kNamespace, NVS_READONLY, &handle) != ESP_OK) return;  // nothing ever stored
    nvs_get_u32(handle, kRevisionKey, &revision_);
    for (std::size_t slot = 0; slot < kMaxProfiles; ++slot) {
        char key[8];
        slotKey(key, slot);
        char text[kMaxLineLength + 1];
        std::size_t length = sizeof(text);
        if (nvs_get_str(handle, key, text, &length) != ESP_OK) continue;
        // Stored as the line that put it, so one parser serves both.
        const Command cmd = parseCommand(std::string("PROFILE PUT ") + text);
        std::size_t index;
        if (cmd.argValid) list_.put(cmd.profile, index);
    }
    nvs_close(handle);
}

ProfileService::Put ProfileService::put(const StoredProfile& profile) {
    ProfileList next = list_;
    std::size_t slot = 0;
    switch (next.put(profile, slot)) {
        case ProfileList::Put::Kept: return Put::Kept;
        case ProfileList::Put::Full: return Put::Full;
        case ProfileList::Put::Stored: break;
    }
    nvs_handle_t handle;
    if (nvs_open(kNamespace, NVS_READWRITE, &handle) != ESP_OK) return Put::FlashError;
    char key[8];
    slotKey(key, slot);
    esp_err_t err = nvs_set_str(handle, key, formatProfile(profile).c_str());
    if (err == ESP_OK) err = nvs_set_u32(handle, kRevisionKey, revision_ + 1);
    if (err == ESP_OK) err = nvs_commit(handle);
    nvs_close(handle);
    if (err != ESP_OK) return Put::FlashError;
    list_ = next;
    ++revision_;
    return Put::Stored;
}
