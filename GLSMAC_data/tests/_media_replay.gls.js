const has = (list,id) => { for (item of list) { if (item == id) { return true; } } return false; };
const audio = (kind, actions) => {
	const world = #include('./_media_map_fixture')();
	const f = #include('./_media_preferences_fixture')(world);
	for (id of actions) {
		let pcm = kind == 'main'; let frames = false;
		const opens = ['open-preferences','reopen-preferences','reopen-off','reopen-enabled','audio-open'];
		const applies = ['apply-off','apply-on','apply-sfx-setting','apply-audio','accept-settings','music-only-after-ok'];
		if (has(opens,id)) { f.open('audio'); }
		else if (has(applies,id)) { f.click('OK'); pcm = pcm || id == 'music-only-after-ok'; }
		else {
			switch (id) {
				case 'main-off': { f.click('MAIN ON'); break; }
				case 'main-on': { f.click('MAIN OFF'); break; }
				case 'music-off': { f.click('MUSIC ON'); break; }
				case 'voice-off': { f.click('VOICE ON'); break; }
				case 'sfx-off': { f.click('SFX ON'); break; }
				case 'music-only-before-ok': { f.click('MUSIC OFF'); pcm = true; break; }
				case 'enable-whole-unit': { f.click('WHOLE UNIT BLINKS.'); break; }
				case 'disable-whole-unit': { f.click('WHOLE UNIT BLINKS.'); break; }
				case 'stationary': { pcm = true; break; }
				case 'all-individual-off': { pcm = true; break; }
				case 'scout-move': { world.move_scout(); pcm = true; break; }
				case 'stock-map': { frames = true; break; }
				case 'enabled-map': { frames = true; break; }
				case 'restored-map': { frames = true; break; }
				case 'stock-auto-settings': { f.open('game'); break; }
				case 'pause-for-turns': { f.click('PAUSE AT END OF TURN.'); break; }
				case 'disable-tutorials': { f.click('TUTORIAL MESSAGES.'); break; }
				case 'map-original': { break; }
				default: { throw Error('Unsupported map media action ' + id); }
			}
		}
		f.capture(id,pcm,frames,id == 'scout-move');
	}
	const voice_on = f.voices.enabled; f.retire(); world.retire(); return voice_on;
};
const research = (enabled) => {
	const f = #include('./_research_ui_fixture')(false,true);
	const rules = f.game.get('technology_rules');
	// Declare the two selectable stock technologies in the otherwise synthetic
	// research fixture. The engine selects, awards and sequences both reports.
	rules[3].name = 'Applied Physics'; rules[3].prerequisites = [(0 - 1),(0 - 1)];
	rules[5].name = 'Doctrine: Mobility'; rules[5].prerequisites = [(0 - 1),(0 - 1)];
	f.with_write(() => { f.game.technologies.replace(#include('../default/game/technology_rules').plan(rules,f.game.get_players())); });
	f.game.set('technology_rules',rules);
	f.popup.popup_defs.research_voice.enabled = enabled;
	const pick = (target) => {
		for (r of f.dialog.rows) {
			if (r.id == target) { r.el.emit('click',{}); f.deliver(); return true; }
		}
		throw Error('Recorded technology unavailable: ' + #to_string(target));
	};
	let voice_window = 0;
	const capture = (id) => {
		const n = #sizeof(f.voices);
		const data = {id:id,request:n > 0 ? f.voices[n - 1] : '',surface:f.popup.is_shown() ? f.popup.popup.id : '',
			turn:f.game.get_turn(),target:f.game.get_research_state(f.owner.id).target_id};
		if (has(['ready-for-breakthrough','physics-breakthrough','next-goals','choose-mobility','monument-gallery'],id)) {
			let path = 'sounds/applied-physics.wav'; let active = false;
			for (sound of f.view.live('sound')) {
				if (sound.voice == true) { path = sound.sound; active = sound.plays > sound.stops; }
			}
			data.peak = test.voice_window_peak(path,active ? voice_window : (0 - 1));
			if (active) { voice_window++; }
		}
		const visible = [];
		if (data.surface == 'research') { for (r of f.dialog.rows) { visible :+ (r.el.text + ''); } }
		if (data.surface == 'research_monument') { visible :+ (f.popup.popup_defs.research_monument.button.text + ''); }
		data.labels = visible;
		#print('MEDIA_ROW ' + #json_text_exact(data));
	};
	test.assert(f.open()); capture('research-goals'); pick(3); capture('choose-physics');
	for (turn of [2,3,4]) { f.set_turn(turn); capture('end-turn-to-' + #to_string(turn)); }
	capture('ready-for-breakthrough');
	f.set_turn(5);
	f.command('advance_research',{player_id:f.owner.id + 0,turn_id:f.game.get_turn(),target_id:3,income:13,requirement:13},0);
	f.events.emit('research_breakthrough',{technology_id:3}); capture('physics-breakthrough');
	f.key('ENTER'); f.deliver(); capture('next-goals');
	pick(5); f.deliver(); capture('choose-mobility');
	f.key('ENTER'); f.deliver(); capture('monument-gallery');
	f.view.root.remove();
};
const title = (dismiss) => {
	const mocks = #include('./_ui_mocks');
	const view = mocks.display(); view.ui.get_width = () => { return 1024; };
	const i = {glsmac:{deinit:() => {},config:{}},steps:{}};
	i.ui = view.ui; i.root = view.root; i.glsmac.ui = view.ui;
	i.sliding = #include('../default/ui/parts/mainmenu/sliding')(i);
	i.popup = #include('../default/ui/parts/mainmenu/popup')(i);
	const manager = #include('../default/ui/parts/mainmenu/manager')('popup', i.popup); manager.data_stack = [];
	i.steps.credits = #include('../default/ui/parts/mainmenu/steps/credits');
	#include('../default/ui/parts/mainmenu/steps/main')(i);
	const menu = (id) => {
		const labels = []; const selected = [];
		for (b of view.live('button')) {
			labels :+ #uppercase(b.text);
			if (b.class == 'menublock-item-active') { selected :+ #uppercase(b.text); }
		}
		#print('MEDIA_ROW ' + #json_text_exact({id:id,entries:labels,selected:selected}));
	};
	menu('title');
	if (dismiss != '') {
		for (t of view.timers) { while (t.running) { t.tick(); } }
		view.find('button','text','View Credits').emit('mousedown',{});
		const slide = view.timers[#sizeof(view.timers) - 1]; while (slide.running) { slide.tick(); }
		const heading = view.find('text','text','GLSMAC');
		const clock = view.timers[#sizeof(view.timers) - 1]; const ys = [heading.top + 0];
		for (let j = 0; j < 60; j++) { test.assert(clock.tick()); ys :+ (heading.top + 0); }
		#print('MEDIA_ROW ' + #json_text_exact({id:'credits-motion',x:heading.left,ys:ys}));
		if (dismiss == 'escape') { const windows = view.live('window'); windows[0].emit('keydown',{code:'ESCAPE',modifiers:{}}); }
		else { view.find('panel','background','xopeninga.pcx:stretch()').emit('mousedown',{}); }
		test.assert(heading.removed && !clock.running);
		menu('return-to-title');
	}
	view.root.remove(); manager.data_stack = [];
};
return {audio:audio,research:research,title:title};
