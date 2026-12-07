return (menu,p) => {
	let enabled = false; const controls = []; let rocky = false; let brush = 0; let flat = false;
	menu.scenario_editor_enabled = () => { return enabled; };
	menu.set_scenario_editor_enabled = (value) => {
		enabled = value;
		const game = menu.game;
		if (enabled && game != null && #is_defined(game.victory) && !game.victory.view().cheated) {
			game.event('edit_scenario',{kind:'editor_used',before:false,after:true,turn:game.get_turn()});
		}
		for (entry of controls) { entry.dark = !enabled; }
		for (child of ['left_menu_editor','left_menu_scenario']) {
			if (#is_defined(menu.menus[child])) {
				for (item of menu.menus[child].items) {
					if (#is_defined(item.entry.planet_edit)) { item.el.color = enabled ? 'rgb(176, 212, 235)' : 'black'; }
				}
			}
		}
	};
	const edit = (index) => {
		if (menu.game == null || !menu.game.is_master() || !#is_defined(p.modules.popup)) { return; }
		const popup = p.modules.popup;
		if (index == (0-1)) {
			popup.set('planet_editor',{mode:'activate',enabled:enabled});
			popup.show('planet_editor',(answer) => { if (answer == true) { menu.set_scenario_editor_enabled(!enabled); } });
			return;
		}
		if (!enabled) { return; }
		if (index == 2 || index == 3) { rocky = index == 3; menu.close_all(); return; }
		if (index == 15) {
			popup.set('scenario_form',{mode:'list',title:'Change Brush Size',selected:brush,
				labels:['Single Square','Cross','Radius 1','Radius 2','Radius 3','Radius 4','Radius 5','Radius 6','Radius 7','Radius 8']});
			popup.show('scenario_form',(answer) => { if (#typeof(answer) == 'Object') { brush = answer.selected; } });
			return;
		}
		if (index == 16) { flat = !flat; p.process_message(flat ? 'Map set to FLAT.' : 'Map set to ROUND.'); return; }
		let tile = menu.selected_tile;
		if (tile == null && menu.selected_unit_id != null && menu.game.um.has_unit(menu.selected_unit_id)) {
			tile = menu.game.um.get_unit(menu.selected_unit_id).get_tile();
		}
		if (tile == null) { return; }
		const request = {x:tile.x + 0,y:tile.y + 0};
		const send = (action) => {
			request.action = action;
			const order = {caller:0,data:request}; order.game = menu.game;
			if (!#is_defined(#include('../../../../game/event/edit_planet_terrain').validate(order))) { menu.game.event('edit_planet_terrain',request); }
		};
		if (index == 9 || index == 10) {
			popup.set('planet_editor',{mode:index == 9 ? 'place' : 'remove'});
			popup.show('planet_editor',(answer) => { if (answer == true) { send(index == 9 ? 'place_sargasso' : 'remove_sargasso'); } });
		} else { menu.close_all(); send(rocky ? (index == 12 ? 'rockier' : 'smoother') : (index == 12 ? 'raise' : 'lower')); }
	};
	// Naming and erasure are normal Map commands, also available outside the editor.
	const name_landmark = (mode) => {
		if (menu.game == null || !#is_defined(p.modules.popup)) { return; }
		const tile = menu.selected_tile;
		if (tile == null) { return; }
		const tm = menu.game.get_tm(); const previous = tm.get_landmark(tile.x,tile.y);
		if (mode == 'erase' && previous == '') { return; }
		const request = {turn:menu.game.get_turn() + 0,x:tile.x + 0,y:tile.y + 0,previous:previous};
		p.modules.popup.set('map_landmark',{mode:mode,previous:previous});
		p.modules.popup.show('map_landmark',(value) => {
			if (#typeof(value) == 'String' && value != previous) { request.name = value; menu.game.event('set_landmark',request); }
		});
	};
	for (header of menu.headers) {
		for (entry of header.entries) {
			if (#is_defined(entry.source_index)) {
				const index = entry.source_index + 0;
				if (header.source == 'MAP' && #is_defined(entry.label)) {
					const label = #uppercase(entry.label);
					if (label == 'NAME LANDMARK') { entry.open = () => { name_landmark('name'); }; }
					if (label == 'ERASE LANDMARK') { entry.open = () => { name_landmark('erase'); }; }
				}
				if ((header.source == 'SCENARIO' && index == 5) || entry.planet_edit == true) { entry.planet_edit = true; controls :+ entry; }
				if (header.source == 'SCENARIO' && index == 0) { entry.open = () => { edit(0-1); }; }
				if (header.source == 'EDITOR' && (index == 2 || index == 3 || index == 15 || index == 16 || index == 9 || index == 10 || index == 12 || index == 13)) {
					entry.open = () => { edit(index); }; entry.planet_edit = true; controls :+ entry;
				}
			}
		}
	}
};
