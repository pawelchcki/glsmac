const behavior = #include('./_behavior');
const round_seed = 1;
const mocks = #include('./_ui_mocks');
behavior.scenario('Dogpile passes an intact covered turn between Hive and Spartans', () => {
	const fixture = () => {
		const f = test.natural_startup_fixture(64,64,'flat-arid');
		#include('./_ai_opening_world')(f,true);
		const techs = #clone(f.game.get('technology_rules'));
		// Supply two additional installed display names in the synthetic catalogue.
		techs[7].name = 'Superconductor'; techs[8].name = 'Nonlinear Mathematics';
		techs[16].name = 'Advanced Military Algorithms';
		f.game.set('technology_rules',techs);
		f.game.on('event_result',(e) => {
			if (!e.success) { throw Error('Dogpile event failed: ' + e.name); }
		});
		return f;
	};
	const emit = (key,value) => { #print('DOGPILE ' + #json_text_exact([key,value])); };
	const census = (game,id) => {
		const players = []; const bases = []; const units = []; const tiles = [];
		for (p of game.get_players()) { players :+ p.get_faction().id + ''; }
		for (b of game.bm.get_bases()) {
			bases :+ [b.get_owner().get_faction().id,b.name,b.get_tile().x,b.get_tile().y,b.get_size()];
		}
		for (u of game.um.get_units()) {
			const vehicle = u.get_editor_data();
			units :+ [game.get_player(u.owner).get_faction().id,u.get_def().name,u.get_tile().x,u.get_tile().y,
				vehicle.moves,u.get_order(),#include('../default/game/unit_home')(game,u),vehicle.damage,u.def,u.get_terraforming().action];
		}
		for (let y = 0; y < game.tm.get_map_height(); y++) {
			for (let x = y % 2; x < game.tm.get_map_width(); x += 2) {
				const t = game.tm.get_tile(x,y); const count = #sizeof(t.get_units());
				if (t.get_base() != null || count > 0) { tiles :+ [x + 0,y + 0,t.get_base() != null,count]; }
			}
		}
		emit(id,[players,bases,units,tiles,game.tm.get_map_width(),game.tm.get_map_height()]);
	};
	const seat = (game,label) => {
		const s = game.get_hotseat_handoff();
		emit(label,[s.leader,s.covered,game.get_year(),game.get_player().get_energy_state().credits]);
	};
	const handoff = (f) => {
		const v = mocks.display(); const p = {glsmac:{}}; p.root = v.root; p.ui = v.ui; p.game = f.game;
		p.modules = {menu:{close_all:() => {},headers:[{objectives:{}}],menus:{left_menu:{el:v.root}}},bottom_bar:{height:256}};
		const popup = #include('../default/ui/parts/game/popup/popup');
		popup.available_popups = ['commlink','intelligence','first_turn_warning']; popup.no_sliding = true;
		p.modules.popup = popup; popup.init(p);
		#include('../default/ui/parts/game/victory')(p);
		let exited = false; p.glsmac.exit = () => { exited = true; };
		#include('../default/ui/parts/game/hotseat_handoff')(p,v.root);
		const warn = (key,yes) => {
			popup.show('first_turn_warning',(accepted) => { if (accepted) { f.game.event('complete_turn',{}); } });
			const current = (suffix) => {
				const cancel = v.find('button','text','Cancel.'); const confirm = v.find('button','text','Yes, end the turn.');
				emit(key + suffix,[#uppercase(cancel.text),cancel.active,#uppercase(confirm.text),confirm.active]);
			};
			current('-default');
			if (yes) { v.find('button','text','Yes, end the turn.').emit('click',{}); current('-yes'); }
			popup.popup.el.emit('keydown',{code:'ENTER',modifiers:{}});
			f.process_events();
		};
		const objectives = (label) => {
			const guide = v.find('button','text','CLOSE');
			const command = p.modules.menu.headers[0].objectives;
			test.assert(command.open() && guide.is_removed());
			const panel = popup.popup_defs.commlink;
			emit(label,[panel.model.title,panel.model.rows]);
			panel.model.buttons[0].run(0);
		};
		return {warn:warn,objectives:objectives,find:v.find,live:v.live,exited:() => { return exited; },remove:v.root.remove,current:() => { return popup.popup_defs.commlink; },profile:() => { return p.modules.intelligence; }};
	};
	const covered = (ui,label) => {
		const veil = ui.find('window','background','black');
		const texts = []; const buttons = [];
		for (node of veil.children[0].children) {
			if (node.is_visible() && node.kind == 'text') { texts :+ node.text + ''; }
			if (node.is_visible() && node.kind == 'button') { buttons :+ #uppercase(node.text); }
		}
		emit(label,[texts,buttons,veil.left == 0 && veil.right == 0 && veil.top == 0 && veil.bottom == 0]);
	};
	const f = fixture();
	if (!f.game.has_save('PBEM.SAV')) {
		f.initialize_dogpile(); f.start_world();
		const ui = handoff(f); const game = f.game;
		covered(ui,'hive-covered'); ui.find('input','password',true).emit('input',{}); f.process_events();
		ui.objectives('hive-review'); census(game,'hive-world'); emit('hive-tiles',f.terrain_flag_census()); seat(game,'hive-map');
		test.assert(#sizeof(game.bm.get_bases()) == 21 && #sizeof(game.um.get_units()) == 64);
		emit('hive-objectives',#include('../default/game/world/dogpile').controlled(game,game.get('scenario_settings')));
		ui.warn('hive-cancel',false); seat(game,'hive-cancelled'); ui.warn('hive-warning',true);
		covered(ui,'spartan-covered'); census(game,'sender-world');
		const save = ui.find('button','text','Save and Exit');
		save.emit('click',{}); emit('draft',ui.find('input','max_length',255).value);
		ui.find('button','text','CANCEL').emit('click',{}); covered(ui,'cancelled');
		save.emit('click',{}); const field = ui.find('input','max_length',255);
		const root_lists = ui.live('choicelist'); const root_list = root_lists[0];
		emit('root-list',root_list.items); root_list.emit('select',{value:'saves'});
		field.emit('input',{}); emit('folder-draft',field.value);
		field.value = 'PBEM.SAV'; field.emit('input',{});
		test.assert(ui.exited() && game.has_save('PBEM.SAV')); ui.remove();
	}
	const g = fixture();
	const menu = mocks.menu_popup(); menu.m.popup = menu.popup; menu.m.glsmac.game = g.game;
	let loaded = false; menu.m.glsmac.load_hotseat = (name) => { g.load_hotseat(name); loaded = true; };
	#include('../default/ui/parts/mainmenu/steps/hotseat_load')(menu.m);
	const lists = menu.view.live('choicelist'); emit('load-selected',lists[0].value);
	menu.view.find('button','text','OK').emit('click',{}); test.assert(loaded); menu.view.root.remove();
	const ui = handoff(g); const game = g.game;
	covered(ui,'recipient-covered'); census(game,'recipient-world');
	ui.find('input','password',true).emit('input',{}); g.process_events(); seat(game,'spartan-map');
	emit('spartan-objectives',#include('../default/game/world/dogpile').controlled(game,game.get('scenario_settings')));
	ui.objectives('spartan-review'); census(game,'spartan-world'); emit('spartan-tiles',g.terrain_flag_census());
	test.assert(game.get_year() == 2251 && game.get_player().get_energy_state().credits == 486);
	// A conventional reinforcement reaching its friendly HQ has already paid
	// for its last edge. Compare the settled budget with that native readback.
	const arrivals = [];
	game.on('ai_unit_action',(action) => {
		if (action.action == 'move') {
			const actor = game.um.get_unit(action.unit_id); const base = actor.get_tile().get_base();
			if (base != null && base.get_owner().id == actor.owner && base.has_facility('HEADQUARTERS') &&
				actor.get_def().combat.kind == 'conventional') {
				arrivals :+ [actor.id + 0,base.id + 0,actor.movement + 0.0];
			}
		}
	});
	g.set_round_seed(round_seed);
	ui.warn('spartan-warning',true); covered(ui,'next-hive-covered');
	ui.find('input','password',true).emit('input',{}); g.process_events(); seat(game,'next-hive');
	test.assert(#sizeof(arrivals) > 0);
	for (arrival of arrivals) {
		const actor = game.um.get_unit(arrival[0]);
		test.assert(actor.get_tile().get_base().id == arrival[1] && actor.movement == arrival[2]);
	}
	const call = ui.current(); const report = (key) => { emit(key,[call.model.title,call.model.message,call.model.rows,call.selected]); };
	report('invitation'); call.select(2); report('profile-selected'); call.model.buttons[0].run(2);
	const profile = ui.profile(); emit('profile',[profile.title,profile.leader,profile.agreement,profile.energy,profile.bases,profile.technologies,profile.votes,profile.models,profile.relationships,profile.overview]);
	profile.finish(true); report('profile-closed'); call.model.buttons[0].run(0); report('greeting'); call.model.buttons[0].run(0); report('reply');
	census(game,'next-world'); ui.remove(); g.retire();
});
