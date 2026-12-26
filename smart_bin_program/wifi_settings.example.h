// Copy this file to wifi_settings.h and fill in the copy. Git ignores the copy, so it stays on your laptop.
// After a change, load the program onto the chip again.
#pragma once

// The name of the hotspot, between the round brackets. Capital letters count
const char WIFI_NAME[] = R"(Name of the hotspot)";

// The password of the hotspot, between the round brackets
const char WIFI_PASSWORD[] = R"()";

// Any long text that nobody can guess. The web app reads it from here and proves to the chip that it knows it,
// so that nobody else on the hotspot can move the parts
const char LAPTOP_KEY[] = R"()";
