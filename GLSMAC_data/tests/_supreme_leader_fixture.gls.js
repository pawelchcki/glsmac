// Mount the shipping Commlink on the seven-player Council fixture. The drawer
// supplies the already-declared comm frequencies and the display collects controls.
return (f, target, contacts) => {
	const game = f.game; const view = #include('./_ui_mocks').display();
	const p = {}; p.game = game; p.root = view.root; p.ui = view.ui;
	const drawer = {is_open:false}; drawer.el = view.root.panel({});
	const menu = {menu_width:138,close_all:() => { drawer.is_open = false; }};
	menu.menus = {}; menu.menus.right_menu = drawer;
	menu.headers = [{source:'SCENARIO',entries:[{source_index:0}]}]; menu.game = game;
	p.modules = {bottom_bar:{height:256}}; p.modules.menu = menu;
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['commlink']; manager.no_sliding = true; p.modules.popup = manager;
	manager.init(p);
	#include('../default/ui/parts/game/menu/planet_editor')(menu,p);
	menu.show_commlink = () => { drawer.is_open = true; menu.draw_contacts(drawer, contacts); };
	#include('../default/ui/parts/game/commlink')(p);
	const dialog = manager.popup_defs.commlink;
	const click = (name) => { view.find('button','text',name).emit('click',{}); f.process_events(); };
	const after = {sizes:[f.capital.get_size()]};
	after.act = (id) => {
		switch (id) {
			case 'editor-warning': { menu.headers[0].entries[0].open(); break; }
			case 'editor-consent': { dialog.keydown({code:'DOWN',modifiers:{}}); break; }
			case 'editor-enabled': { click('OK'); break; }
			case 'editor-off': { menu.headers[0].entries[0].open(); break; }
			case 'grown-base': {
				for (let size = 1; size < target; size++) {
					game.event('edit_city',{base_id:f.capital.id,turn:game.get_turn(),size:size,production:f.capital.get_production(),kind:'increase',value:0});
					f.process_events(); after.sizes :+ f.capital.get_size();
				}
				break;
			}
			case 'open-commlink': { menu.show_commlink(); break; }
			case 'open-agenda': { click('Council'); break; }
			case 'highlight-supreme-leader': { dialog.keydown({code:'DOWN',modifiers:{}}); break; }
			case 'open-ballot': { click('OK'); break; }
			case 'cast-yea': { click('Yea'); break; }
			case 'close-result': { click('OK'); break; }
			case 'close-failed-result': { click('OK'); break; }
			case 'victory-notice': { click('OK'); break; }
			case 'victory-chronicle': { click('OK'); break; }
			case 'memorial': { click('Back'); break; }
		}
	};
	after.sample = () => {
		const r = {buttons:[],markers:[],weights:[],seats:[],tallies:[],contacts:[],populations:[0,0,0,0,0,0,0]};
		for (base of game.bm.get_bases()) { r.populations[base.get_owner().id] = base.get_size(); }
		if (#is_defined(drawer.controls)) {
			for (node of drawer.controls.children) {
				if (node.kind == 'button' && node.text != 'Council') { r.contacts :+ #lowercase(node.text); }
				if (node.kind == 'text') { r.commlink_votes = #uppercase(node.text); }
			}
		}
		r.editor = menu.scenario_editor_enabled(); r.editor_used = game.victory.view().cheated;
		r.screen = manager.is_shown() ? dialog.model.id : (drawer.is_open ? 'commlink' : 'map');
		if (manager.is_shown()) {
			const model = dialog.model; r.title = #uppercase(model.title); r.message = #uppercase(model.message);
			r.selected = dialog.selected + 0; r.lines = []; r.rows = [];
			for (row of model.rows) { r.rows :+ #uppercase(row); }
			if (#is_defined(model.lines)) { for (line of model.lines) { r.lines :+ #uppercase(line); } }
			for (btn of model.buttons) { r.buttons :+ #uppercase(btn.label); }
			if (#is_defined(model.effect)) { r.effect = #uppercase(model.effect); }
			if (#is_defined(model.tallies)) { for (line of model.tallies) { r.tallies :+ #uppercase(line); } }
			if (#is_defined(model.seats)) {
				for (seat of model.seats) {
					r.seats :+ #lowercase(seat.name); r.markers :+ #uppercase(seat.vote); const words = #split(seat.weight,' '); r.weights :+ #to_int(words[0]);
				}
				r.rectangles = [];
				const hud = dialog.council_hud; const left = (1024 - hud.width + 1) / 2; const top = 768 - hud.height - hud.bottom;
				for (node of hud.children) {
					if (node.kind == 'button') { r.rectangles :+ [left+node.left,top+node.top,left+node.left+node.width,top+node.top+node.height]; }
				}
			}
		}
		return r;
	};
	return after;
};
