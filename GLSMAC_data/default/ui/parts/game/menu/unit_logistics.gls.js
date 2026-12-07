return (menu, p) => {
	const open = (kind, selected_id) => {
		const id = #is_defined(selected_id) ? selected_id : menu.selected_unit_id;
		if (id == null && kind == 'edit_unit_home' && menu.game != null && menu.game.is_master() &&
			menu.scenario_editor_enabled() && menu.selected_tile != null && !p.modules.popup.is_shown()) {
			const choices = [];
			const stationed = menu.selected_tile.get_units();
			for (let i = #sizeof(stationed); i > 0; i--) {
				const actor = stationed[i-1];
				if (!actor.planet_owned) { choices :+ {label:actor.get_def().name,value:actor.id + 0}; }
			}
			if (#sizeof(choices) == 1) { return menu.unit_logistics(kind,choices[0].value); }
			if (#sizeof(choices) > 1) {
				menu.close_all();
				p.modules.popup.set('unit_logistics',{title:'Select Unit to Edit',choices:choices,selected:0,previews:true});
				p.modules.popup.show('unit_logistics',(choice) => { if (#typeof(choice) == 'Object') { menu.unit_logistics(kind,choice.value); } });
				return true;
			}
		}
		if (menu.game == null || id == null || !menu.game.get_um().has_unit(id) || p.modules.popup.is_shown()) { return false; }
		const game = menu.game; const unit = game.get_um().get_unit(id);
		const tile = unit.get_tile();
		const request = {unit_id:unit.id + 0, turn:game.get_turn() + 0, previous:unit.get_home_base_id(), x:tile.x + 0, y:tile.y + 0};
		const choices = []; let selected = 0;
		const editor = kind == 'edit_unit_home';
		if (editor) {
			if (!game.is_master() || !menu.scenario_editor_enabled() || unit.planet_owned) { return false; }
			choices :+ {label:'None', value:0};
			for (city of game.get_bm().get_bases()) {
				if (city.get_owner().id == unit.owner) {
					if (city.id == request.previous) { selected = #sizeof(choices); }
					choices :+ {label:city.name, value:city.id + 0};
				}
			}
		} else {
			if (unit.owner != game.get_player().id || game.is_turn_complete(unit.owner)) { return false; }
			if (kind == 'set_unit_home') {
				const city = tile.get_base();
				if (city == null || city.get_owner().id != unit.owner) { return false; }
				menu.close_all(); request.base_id = city.id + 0; game.event(kind, request); return true;
			}
			if (!unit.can_convoy || tile.get_base() != null || unit.movement <= 0.0 || unit.get_order() != 'NO_ORDERS') { return false; }
			const yields = tile.get_resources(game.get_player(unit.owner));
			for (resource of #include('../../../../game/crawler').resources) {
				if (yields[resource] > 0) { choices :+ {label:resource + '  ' + #to_string(yields[resource]) + ' per year', value:resource + ''}; }
			}
		}
		if (#sizeof(choices) == 0) { return false; }
		menu.close_all();
		const popup = p.modules.popup;
		const choose = () => {
			if (!game.get_um().has_unit(id) || game.get_um().get_unit(id) != unit || game.get_turn() != request.turn) { return; }
			popup.set('unit_logistics', {title:editor ? 'Select Home Base' : 'Supply Convoy', choices:choices, selected:selected});
			popup.show('unit_logistics', (choice) => {
				if (#typeof(choice) == 'Object') {
					if (editor) { request.base_id = choice.value; } else { request.resource = choice.value; }
					game.event(kind, request);
				}
			});
		};
		if (editor) {
			const city = tile.get_base();
			popup.set('unit_logistics', {title:'Editing Unit (' + (city == null ? unit.get_def().name : city.name) + ')',choices:[{label:'Home',value:'home'},{label:'Data',value:'data'},{label:'Morale',value:'morale'},{label:'Player',value:'player'},{label:'Flags',value:'flags'}],selected:0,editor:true});
			popup.show('unit_logistics', (action) => { if (#typeof(action) == 'Object') {
				if (action.value == 'home') { choose(); }
				else { #include('edit_vehicle')(game,popup,unit,request,action.value); }
			} });
		} else { choose(); }
		return true;
	};
	menu.unit_logistics = open;
	for (header of menu.headers) {
		for (entry of header.entries) {
			if (#is_defined(entry.logistics_action)) {
				const action = entry.logistics_action + ''; entry.open = () => { open(action); };
			}
			if (header.source == 'SCENARIO' && #is_defined(entry.label) && (#uppercase(entry.label) == 'EDIT UNIT...' || #uppercase(entry.label) == 'EDIT UNIT')) {
				entry.planet_edit = true; entry.open = () => { open('edit_unit_home'); };
			}
		}
	}
};
