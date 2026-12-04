// Display-free input delivery to the stock popup and HUD on a live solo world.
return (action) => {
	const f = #include('./_seeded_gaian_round')(1);
	const game = f.game;
	const mocks = #include('./_ui_mocks');
	const view = mocks.display({width:800,height:600});
	view.ui.get_width = () => { return 800; };
	view.ui.get_height = () => { return 600; };
	const p = {modules:{menu:{on_close:(cb) => {},close_all:() => {}}},glsmac:{}};
	p.root = view.root; p.ui = view.ui; p.map = mocks.events(); p.game = game;
	const bar = #include('../default/ui/parts/game/bottom_bar/bottom_bar');
	const popup = #include('../default/ui/parts/game/popup/popup');
	p.modules.bottom_bar = bar; p.modules.popup = popup;
	popup.available_popups = ['preferences','base_screen','first_turn_warning']; popup.no_sliding = true;
	popup.init(p); bar.init(p);
	#include('../default/ui/parts/game/map_shortcuts')(p);
	#include('../default/ui/parts/game/auto_end_turn')(game,view.root);
	const preview = bar.pp.sections.object_preview;
	const first = f.selection_next(false);
	test.assert(first == f.scout.id,'The initial selected unit must be the ready human Scout');
	const selected = {}; selected.unit = game.um.get_unit(first);
	game.trigger('unit_select',selected);
	const prefs = popup.popup_defs.preferences;
	const menu = view.find('button','text','MENU');
	const complete = view.find('button','text','TURN COMPLETE');
	const year = view.find('text','text','Mission Year ' + #to_string(game.get_year()));
	const capital = f.scout.get_tile().get_base();
	const home_tile = f.scout.get_tile();
	const camera = test.map_zoom_control(home_tile.x,home_tile.y);
	const pref_rect = (button) => {
		const x = popup.popup.el.left + prefs.body.left + button.left;
		const y = popup.popup.el.top + popup.popup.el.header_height + prefs.body.top + button.top;
		return [x,y,x + button.width,y + button.height];
	};
	const inside = (x,y,box) => { return x >= box[0] && y >= box[1] && x < box[2] && y < box[3]; };
	const preferences_click = (x,y) => {
		for (b of prefs.body.children) {
			if (b.kind == 'button' && inside(x,y,pref_rect(b))) { return b.emit('click',{}); }
		}
		return false;
	};
	const capture = (point) => {
		const row = {action:action,point:point,viewport:[p.ui.get_width(),p.ui.get_height()],
			committed:{pause_at_end: !game.get_opening_state().automatic_end_turn,show_base_names:p.modules.preferences.enabled('SHOW BASE NAMES.')},
			panel:null};
		if (popup.is_shown()) {
			test.assert(popup.popup.id == 'preferences' && popup.popup.el.is_visible());
			const buttons = {}; const checks = [];
			let checkbox = null; let tab = '';
			for (b of prefs.body.children) {
				if (b.kind == 'button') {
					if (b.width <= 18) { checkbox = b; }
					else if (b.width == 438) {
						test.assert(checkbox != null);
						checks :+ {label:b.text + '',checked:checkbox.text == 'X',bounds:pref_rect(checkbox)};
						checkbox = null;
					} else {
						buttons[b.text] = {bounds:pref_rect(b),selected:b.active};
						if (b.active) { tab = b.text + ''; }
					}
				}
			}
			const frame = popup.popup.el;
			row.panel = {buttons:buttons,rows:checks,active_tab:tab,
				bounds:[frame.left,frame.top,frame.left + frame.width,frame.top + frame.height]};
		} else {
			const world = f.world_snapshot();
			const id = preview.selected_unit_id;
			row.selection = {active_mode:id == null ? 0 : 1,active_unit_runtime_id:id == null ? (0 - 1) : f.unit_runtime_id(id),
				modal_state:popup.is_shown() ? 1 : 0,owner_energy:game.get_player().get_energy_state().credits};
			row.world = world.world; row.energy_reserves = world.energy_reserves;
			row.controls = {menu:menu.text,turn_complete:complete.text}; row.year = #uppercase(year.text);
			if (point == 'map' || point == 'preferences-closed') {
				const name = capital.name; const project = capital.get_production_caption();
				const zoom = camera.state(p.ui.get_width(),p.ui.get_height(),world.world.map.width,world.world.map.height);
				const boxes = test.map_anchor_bounds(zoom.pitch,zoom.center_x,zoom.center_y,name,project);
				row.base_label = {label:#uppercase(name),bounds:boxes[0]};
				row.production_label = {label:#uppercase(project),bounds:boxes[1]};
			}
		}
		#print('PAUSE_REPLAY ' + #json_text_exact(row));
	};
	capture('map');
	test.assert(p.root.emit('keydown',{code:'P',modifiers:{ctrl:true}}));
	capture('preferences');
	test.assert(preferences_click(315,142),'Pause checkbox center missed the mounted row');
	capture('pause-checked');
	test.assert(preferences_click(190,action == 'ok' ? 297 : 320),'Preferences footer click missed');
	capture('preferences-closed');
	test.assert(preview.frame.emit('keydown',{code:'H',modifiers:{}}));
	f.process_events(); f.iterate();
	// Deliver eligible HUD timers across the reference's two-second pause using
	// a deterministic display clock. Event application always uses the game queue.
	for (let ms = 25; ms <= 2000; ms += 25) {
		for (timer of view.timers) {
			if (timer.running && (timer.interval == 0 || ms % timer.interval == 0)) { timer.tick(); }
		}
		f.process_events();
	}
	capture('after-hold');
	if (action == 'ok') {
		const frame = bar.pp.sections.mini_map.frame;
		const x = p.ui.get_width() - frame.right - frame.width + complete.left;
		const y = p.ui.get_height() - bar.height + frame.top + complete.top;
		test.assert(inside(674,417,[x,y,x + complete.width,y + complete.height]),'Turn Complete glyph center missed the HUD button');
		test.assert(complete.emit('click',{})); f.process_events();
		capture('after-turn-complete');
	}
	view.root.remove(); f.retire();
};
