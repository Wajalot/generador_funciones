#pragma once

#include <cstdint>

#include "ProfileList.h"

// ProfileList kept in flash (NVS, namespace "profiles"): one entry per slot
// and a revision number that grows with every change, which the apps watch in
// STATUS to know when to read the list again.
class ProfileService {
public:
    enum class Put { Stored, Kept, Full, FlashError };

    void begin();  // reads what is stored
    Put put(const StoredProfile& profile);
    const ProfileList& list() const { return list_; }
    uint32_t revision() const { return revision_; }

private:
    ProfileList list_;
    uint32_t revision_ = 0;
};
