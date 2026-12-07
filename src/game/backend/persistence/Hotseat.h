#pragma once

#include <array>
#include <string>

namespace game::backend::persistence {

// Two local human seats in the observed Classic handoff. Empty passwords
// are valid, so first arrival is distinct from an enrolled passwordless seat.
class Hotseat {
public:
	size_t seat = 0;
	bool covered = true;
	bool IsNew() const { return !m_enrolled.at( seat ); }
	bool Unlock( const std::string& password, const std::string& confirmation );
	void Pass() {
		seat = 1 - seat;
		covered = true;
	}
	std::string Serialize() const;
	void Deserialize( const std::string& bytes );

private:
	std::array< bool, 2 > m_enrolled{};
	std::array< std::string, 2 > m_verifiers;
};

}// namespace game::backend::persistence
