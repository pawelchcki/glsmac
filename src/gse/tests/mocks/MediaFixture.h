#pragma once

#include "audio/PcmMonitor.h"
#include <string>

namespace gse::tests::mocks {

audio::PcmMonitor::Window SampleVoiceWindow( const std::string& path, int window );

audio::PcmMonitor::Window SampleMapAudio( const std::string& music, const std::string& effect, bool main_on,
										  bool music_on, bool sfx_on, bool moved );

}// namespace gse::tests::mocks
