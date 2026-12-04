return (p,action,city) => {
	const game = p.game; const tile = city.get_tile(); const popups = p.modules.popup;
	const turn = game.get_turn();
	if (action == 'NAME LANDMARK') {
		const previous = game.tm.get_landmark(tile.x,tile.y);
		popups.set('map_landmark',{mode:'name',previous:previous});
		popups.show('map_landmark',(value) => { if (#typeof(value) == 'String' && value != previous) {
			game.event('set_landmark',{turn:turn,x:tile.x,y:tile.y,previous:previous,name:value});
		} }); return;
	}
	if (action == 'INFO ON THIS SQUARE') {
		game.select_tile(tile);
		const yield = tile.get_resources(game.get_player());
		const lines = [city.name + ' (' + #to_string(tile.x) + ', ' + #to_string(tile.y) + ')'];
		for (key in yield) { lines :+ key + '  ' + #to_string(yield[key]); }
		popups.set('scenario_form',{mode:'list',title:'Info on This Square',labels:lines}); popups.show('scenario_form'); return;
	}
	if (action == 'SET DELIVERY ROUTE') {
		const choices = [{label:'No delivery route',value:0}]; const previous = city.delivery_base(); let selected = 0;
		for (target of game.bm.get_bases()) { if (target != city && target.get_owner().id == city.get_owner().id) {
			if (previous == target.id) { selected = #sizeof(choices); } choices :+ {label:target.name + '',value:target.id + 0};
		} }
		popups.set('unit_logistics',{title:'Set Delivery Route',choices:choices,selected:selected});
		popups.show('unit_logistics',(choice) => { if (#typeof(choice) == 'Object') {
			game.event('set_delivery_base',{turn:turn,base_id:city.id,previous:previous,destination:choice.value});
		} }); return;
	}
	const preview = p.modules.bottom_bar.pp.sections.object_preview;
	if (action == 'DISBAND/DESTRUCT') { preview.disband.open(); return; }
	const unit = preview.get_order_unit(false); if (unit == null) { return; }
	if (action == 'MOVE UNIT TO HERE') {
		if (unit.get_tile() != tile) { game.event('unit_terraform_plan',{unit_id:unit.id,command:'move_to',
			expected_epoch:unit.get_automation().epoch,target_x:tile.x,target_y:tile.y}); }
		return;
	}
	if (unit.get_tile() != tile) { return; }
	const choices = [];
	for (key in tile.terraforming) { if (tile.terraforming[key] == true) { choices :+ {label:#uppercase(key),value:key + ''}; } }
	if (#sizeof(choices) > 0) {
		popups.set('unit_logistics',{title:'Destroy Enhancement',choices:choices,selected:0});
		popups.show('unit_logistics',(choice) => { if (#typeof(choice) == 'Object') {
			game.event('destroy_enhancement',{turn:turn,unit_id:unit.id,x:tile.x,y:tile.y,improvement:choice.value});
		} });
	}
};
