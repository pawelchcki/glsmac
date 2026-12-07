const mocks = #include('./_ui_mocks');
return (world) => {
	const view = mocks.display();
	view.ui.get_width = () => { return 1024; };
	const state = {main:true, sfx:true, music:true, blink:false};
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}}};
	p.ui = view.ui; p.root = view.root; p.game = world.game;
	p.glsmac = {
		audio_levels: (enabled,main,sfx,music,voice) => { state.main = enabled; },
		sfx_enabled: (v) => { if (#is_defined(v)) { state.sfx = v; } return state.sfx; },
		music_enabled: (v) => { if (#is_defined(v)) { state.music = v; } return state.music; },
		map_display_preferences: (names,whole,edge,production) => { state.blink = whole; },
	};
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['preferences','research_voice']; manager.no_sliding = true; manager.init(p);
	#include('../default/ui/parts/game/map_audio')(p);
	const bed = view.find('sound','sound','sounds/map-ambience.wav');
	const step = view.find('sound','sound','sounds/scout-step.wav');
	test.assert(bed.repeat && bed.plays == 1 && !#is_defined(step.autoplay));
	const prefs = manager.popup_defs.preferences;
	const rect = (el) => {
		const popup = manager.popups.preferences.el;
		const x = popup.left + 3 + el.left; const y = popup.top + prefs.body.top + el.top;
		return [x,y,x + el.width,y + el.height];
	};
	const snapshot = () => {
		if (!manager.is_shown()) { return null; }
		const buttons = {}; const sliders = []; const checks = [];
		for (b of prefs.body.children) {
			if (b.kind == 'button' && b.width > 18 && b.width < 438) {
				buttons[b.text] = {bounds:rect(b),active:b.active == true};
			} else if (b.kind == 'scrollbar') {
				sliders :+ {bounds:rect(b),value:#round(b.value),range:[#round(b.min),#round(b.max)]};
			} else if (b.kind == 'button' && b.width == 438) {
				checks :+ [b.text + '',prefs.draft[b.text] == true];
			}
		}
		return {buttons:buttons,sliders:sliders,checks:checks};
	};
	const f = {};
	f.open = (page) => { test.assert(p.modules.preferences.open(page)); };
	f.click = (text) => {
		for (b of prefs.body.children) { if (b.kind == 'button' && b.text == text) { return b.emit('click',{}); } }
		throw Error('Active Preferences control missing: ' + text);
	};
	f.capture = (id,pcm,frames,moved) => {
		const row = {id:id,panel:snapshot(),world:world.world_view(),whole:state.blink};
		if (pcm) { row.window = test.map_audio_window(bed.sound,step.sound,state.main,state.music,state.sfx,moved && step.plays == 1); }
		if (frames) {
			row.frames = test.unit_blink_frames(state.blink);
			const bases = world.game.bm.get_bases(); const tile = bases[0].get_tile();
			const pitches = test.map_pitches([]); const pitch = pitches[0];
			const origin = test.map_view_steps(view.ui.get_width(),view.ui.get_height(),pitch);
			row.camera = {target_tile_xy:[tile.x,tile.y],top_left_tile_xy:[tile.x - origin[0],tile.y - origin[1]],
				pixels_per_tile_xy:[pitch,pitch / 2],pixels_per_half_tile_xy:[pitch / 2,pitch / 4]};
		}
		#print('MEDIA_ROW ' + #json_text_exact(row));
	};
	f.voices = manager.popup_defs.research_voice;
	f.retire = () => { view.root.remove(); };
	return f;
};
