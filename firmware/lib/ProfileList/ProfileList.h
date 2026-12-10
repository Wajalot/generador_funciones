#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

// The saved settings (profiles) the apps share through the board. The board
// does not run them: it only keeps them, so that the phone and the PC end up
// with the same ones. Pure logic, tested on the PC; ProfileService keeps it
// in flash.
//
// A profile is known by its name. The newest change wins: `modified` is the
// time of the change in the app's clock (ms since 1970). A deleted profile
// stays as a mark, so that an app that still has it does not bring it back.

constexpr std::size_t kMaxProfileName = 64;  // bytes of UTF-8
constexpr std::size_t kMaxProfiles = 48;     // deleted marks included

struct StoredProfile {
    uint64_t modified = 0;
    double frequencyHz = 0.0;
    double dutyPercent = 0.0;
    uint32_t pulses = 0;  // 0: continuous
    bool deleted = false;
    std::string name;
};

class ProfileList {
public:
    enum class Put {
        Stored,  // new or newer: kept in slot `index`
        Kept,    // the one here is as new or newer: nothing changes
        Full,    // no room, and no deleted mark to drop
    };

    Put put(const StoredProfile& profile, std::size_t& index) {
        for (std::size_t i = 0; i < items_.size(); ++i) {
            if (items_[i].name != profile.name) continue;
            if (profile.modified <= items_[i].modified) return Put::Kept;
            items_[i] = profile;
            index = i;
            return Put::Stored;
        }
        if (items_.size() < kMaxProfiles) {
            index = items_.size();
            items_.push_back(profile);
            return Put::Stored;
        }
        // Full: the oldest deleted mark makes room.
        std::size_t oldest = items_.size();
        for (std::size_t i = 0; i < items_.size(); ++i) {
            if (items_[i].deleted && (oldest == items_.size() || items_[i].modified < items_[oldest].modified)) {
                oldest = i;
            }
        }
        if (oldest == items_.size()) return Put::Full;
        items_[oldest] = profile;
        index = oldest;
        return Put::Stored;
    }

    std::size_t size() const { return items_.size(); }
    const StoredProfile& at(std::size_t i) const { return items_[i]; }

private:
    std::vector<StoredProfile> items_;
};
