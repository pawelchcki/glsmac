// The opening controller receives synthetic FLIC metadata and declared UI text.
// Its frame and prompt transitions run on a live native first-base session.
const city = (f,emit) => {
	const screen = f.management; const chooser = screen.citizen_job;
	const sample = (id) => {
		const choosing = chooser.window != null;
		const state = {screen:choosing ? 'citizen' : (screen.is_open ? 'city' : 'map'),chooser:null,title:null};
		if (choosing) {
			const items = []; for (item of chooser.choices.items) { items :+ #uppercase(item[1]); }
			state.chooser = {selected:chooser.choices.value + '',jobs:items,doctor_effect:chooser.doctor_effect.text + ''};
		} else if (screen.is_open) { state.title = #uppercase(screen.base.name); }
		emit('citizen-' + id,state);
	};
	sample('first-city-map');
	const data = {}; data.base = f.base;
	screen.set(data); f.popup.show('base_screen',() => {}); sample('city-open');
	const strip = #include('../default/ui/parts/game/popup/base_screen/bottom_bar/middle_area');
	const portrait = strip.pops.children[0]; portrait.emit('mousedown',{button:'left',modifiers:{}});
	sample('job-open'); chooser.window.emit('keydown',{code:'UP',modifiers:{}}); sample('worker-focused');
	f.view.find('button','class','base-screen-citizen-job-cancel').emit('click',{}); sample('job-cancelled');
	f.escape(); sample('city-closed');
};
const pod = (emit) => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_isolated_player('GAIANS'); f.start_world(true);
	// The one-word synthetic narrative stays on one line. The display has no font atlas.
	const view = #include('./_ui_mocks').display({get_width:() => { return 64; }});
	view.ui.get_width = () => { return 1024; };
	let labels = '#LABELS\n'; for (let i=0;i<238;i++) { labels += 'Label\n'; }
	const docs = {}; docs['labels.txt'] = labels + '#END\n';
	docs['script.txt'] = '#PLANETFALL\n#caption Planetfall\nWelcome.\n#FIRSTBASE\n#caption First Base\nName your base.\n#END\n';
	docs['tutor.txt'] = '#LANDFALL\n#button Tour\nWelcome.\n#END\n';
	const durations = []; for (let frame=0;frame<30;frame++) { durations :+ 50; }
	const api = {load_smac_text:(name,format) => { return test.parse_smac_text(docs[name],format); },
		load_flic_info:(name) => {
			test.assert(name == 'drop_pod.flc');
			return {width:351,height:407,frames:#sizeof(durations),durations_ms:durations,palette_rgb:[[255,0,255]]};
		},focus_owned_base:(id) => {
			test.assert(id == f.game.get_opening_state().base_id);
			const values = test.map_pitches([]); const pitch = values[0]; const steps = test.map_view_steps(view.ui.get_width(),view.ui.get_height(),pitch);
			return {x:steps[0]*pitch/2,y:steps[1]*pitch/4};
		}};
	const p = {}; p.game = f.game; p.glsmac = api; p.ui = view.ui; p.root = view.root;
	const opening = #include('../default/ui/parts/game/opening'); opening.init(p);
	test.assert(opening.visible_phase == 'planetfall'); emit('pod-native-turn',f.game.get_turn());
	opening.confirm.emit('click',{}); f.process_events(); opening.refresh();
	const run = opening.landing; let last = (0 - 1);
	while (run.active) {
		test.assert(opening.visible_phase == 'landing' && opening.input == null && last < run.index);
		emit('pod-frame-'+#to_string(run.index),[run.sprite.left,run.sprite.top,run.sprite.width,run.sprite.height]);
		last = run.index + 0; run.timer.tick();
	}
	emit('pod-name-after-frames',last == #sizeof(durations)-1 && opening.visible_phase == 'first-base-name' && opening.input != null);
	opening.confirm.emit('click',{}); f.process_events(); f.opening_tick();
	emit('pod-first-city-turn',f.game.get_turn());
	view.root.remove(); f.retire();
};
return {city:city,pod:pod};
