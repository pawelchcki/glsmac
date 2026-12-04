#pragma once

#if defined( DEBUG ) || defined( FASTDEBUG )
namespace gse::tests::mocks { struct UnitBodyCensusFixture; }
#endif

// top level game object
// passed to scripts and everywhere, contains global state

#include <functional>
#include <atomic>
#include <thread>
#include <vector>
#include <array>

#include "common/Common.h"
#include "gse/Bindings.h"
#include "gse/GCWrappable.h"

#include "gse/GSE.h"
#include "gse/value/Object.h"

#include "util/Timer.h"

namespace ui {
class UI;
}

namespace task::main {
class Main;
}

namespace game::frontend {
class Game;
}

namespace game::backend {
namespace faction {
class Faction;
}
class State;
namespace persistence {
struct SavedWorld;
}
}

namespace console {
class Console;
}

CLASS2( GLSMAC, gse::GCWrappable, gse::Bindings )
	GLSMAC();
	~GLSMAC();

	void Iterate();

	WRAPDEFS_PTR( GLSMAC )

	void ShowLoader( const std::string& text );
	void SetLoaderText( const std::string& text );
	void HideLoader();

	void ShowError( const std::string& text, const std::function< void() >& on_close );
	void RecoverFromGameError();

	typedef std::function< void( GSE_CALLABLE, gse::value::object_properties_t& args ) > f_args_t;
	gse::Value* const TriggerObject( gse::GCWrappable* object, const std::string& event, const f_args_t& f_args = nullptr );

	void WithGSE( const std::function< void( GSE_CALLABLE ) >& f );

	void GetReachableObjects( std::unordered_set< gc::Object* >& reachable_objects ) override;

private:
#if defined( DEBUG ) || defined( FASTDEBUG )
	friend struct ::gse::tests::mocks::UnitBodyCensusFixture;
#endif
	gse::GSE* m_gse = nullptr;
	gse::context::GlobalContext* m_ctx = nullptr;
	gc::Space* m_gc_space = nullptr;

	gse::Value* m_wrapobj = nullptr;

	console::Console* m_console = nullptr;

	std::vector< gse::Value* > m_main_callables = {};

	ui::UI* m_ui = nullptr;

	typedef std::function< void() > f_t;
	std::atomic< std::thread* > m_load_thread = nullptr;
	f_t m_f_after_load = nullptr;
	std::atomic< bool > m_is_loading = false;
	bool m_is_loader_shown = false;
	std::string m_loader_text = "";
	uint8_t m_loader_dots = 0;
	util::Timer m_loader_dots_timer;
	void AsyncLoad( const std::string& text, const f_t& f, const f_t& f_after_load );

	// steps
	void S_Init( GSE_CALLABLE, const std::optional< std::string >& path );
	void S_Reset( GSE_CALLABLE );
	void S_Intro( GSE_CALLABLE );
	void S_MainMenu( GSE_CALLABLE );
	void S_Game( GSE_CALLABLE );

	void UpdateLoaderText();

	void Reset( GSE_CALLABLE );

	game::backend::State* m_state = nullptr;
	bool m_is_game_running = false;
	std::shared_ptr< const game::backend::persistence::SavedWorld > m_requested_save;
	void RequestSavedGame( GSE_CALLABLE, const std::string& filename, bool automatic, bool scenario, const std::string& edition = "candidate", bool editor_map = false, bool hotseat_only = false );
	void StartSavedGame( GSE_CALLABLE );

	void DeinitGameState( GSE_CALLABLE );
	void InitGameState( GSE_CALLABLE );
	void RandomizeSettings( GSE_CALLABLE );

	void AddSinglePlayerSlot( game::backend::faction::Faction* const faction, bool name_confirmed = false, const std::vector< game::backend::faction::Faction* >& roster = {}, bool random_human = false, const std::array< std::string, 6 >* identity = nullptr );
	void StartGame( GSE_CALLABLE );

	game::frontend::Game* m_game = nullptr;

	std::atomic< bool > m_reset_needed = false;

	void InitConsole();

private:
	friend class task::main::Main;
	void RunMain();

private:
	friend class gse::GSE;
	void AddToContext( gc::Space* const gc_space, gse::context::Context* ctx, gse::ExecutionPointer& ep ) override;

};
