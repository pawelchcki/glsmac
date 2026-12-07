#pragma once
#include <string>
#include <string_view>

namespace game::backend::turn {
// Stored bytes consist of a random 16-byte salt and a SHA3-256 verifier.
std::string SetSeatPassword( std::string_view password );
bool CheckSeatPassword( std::string_view password, std::string_view record );
}// namespace game::backend::turn
