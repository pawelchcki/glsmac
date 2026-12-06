return {
	validate: (e) => {
		const data = e.data;
		if (e.caller != 0 || data.turn != e.game.get_turn()) { return 'Ecological upkeep requires the current host turn'; }
		if (#typeof(data.damage) != 'Int' || data.damage < 1 || data.damage > 1000000 ||
			#typeof(data.roll) != 'Int' || data.roll < 0 || data.roll >= 100) { return 'Invalid ecology response inputs'; }
		if (data.base.get('ecology_response_turn') == data.turn) { return 'Base ecology already processed this turn'; }
		if (#is_defined(data.x) != #is_defined(data.y)) { return 'Incomplete bloom position'; }
		if (#is_defined(data.x)) {
			const tile = e.game.get_tm().get_tile(data.x,data.y);
			if (data.roll >= data.damage || !tile.is_land || tile.features.xenofungus || tile.get_base() != null) { return 'Invalid bloom site'; }
		}
	},
	apply: (e) => {
		const data = e.data; const base = data.base; const player = base.get_owner().id;
		const tm = e.game.get_tm(); const old = tm.get_ecology_history(player);
		const receipt = {owner:player,turn:base.get('ecology_response_turn'),old:old,terrain:0,born:[],warming:false};
		const bloom = #is_defined(data.x);
		let clean = old.clean; if (bloom) { clean++; }
		const accumulated = old.accumulator + data.damage * 4 / 3;
		if (clean > 2147483647 || accumulated > 2147483647) { throw Error('Ecology history exhausted'); }
		if (bloom) {
			const features = tm.get_terrain_state(data.x,data.y).features;
			features.xenofungus = true;
			receipt.terrain = tm.apply_terrain([{x:data.x,y:data.y,features:features}],[]);
		}
		try {
			if (bloom && clean >= 7) {
				const tile = tm.get_tile(data.x,data.y);
				for (id of ['FungalTower','MindWorms']) {
					const unit = e.game.um.spawn_unit({def:id,owner:null,tile:tile,morale:1,health:1.0});
					receipt.born :+ unit.id;
				}
			}
			tm.set_ecology_history(player,clean,accumulated);
			// Scale the application warming trigger with the area under pressure.
			// Only the subsequent 20-step climate countdown is trace-verified.
			const capacity = tm.get_map_width() * tm.get_map_height() / 2;
			const climate = tm.get_climate();
			if (climate.pending == 0 && old.accumulator / capacity < accumulated / capacity) {
				tm.schedule_climate(1,0,climate.increment,climate.threshold,climate.sunspots);
				receipt.warming = true; receipt.old_climate = climate; receipt.new_climate = tm.get_climate();
			}
		} catch { : (err) => {
			for (id of receipt.born) { e.game.um.despawn_unit(id); }
			if (receipt.terrain > 0) { tm.rollback_terrain(receipt.terrain); }
			tm.set_ecology_history(player,old.clean,old.accumulator);
			throw Error('Ecological response failed: ' + err.reason);
		} }
		base.set('ecology_response_turn',data.turn);
		receipt.expected = tm.get_ecology_history(player);
		if (bloom) { e.game.trigger('fungal_bloom',{owner:player,base_name:base.name,x:data.x,y:data.y}); }
		return receipt;
	},
	rollback: (e) => {
		const receipt = e.applied; const tm = e.game.get_tm(); const base = e.data.base;
		if (base.get('ecology_response_turn') != e.data.turn || tm.get_ecology_history(receipt.owner) != receipt.expected) {
			throw Error('Stale ecology response');
		}
		if (receipt.warming && tm.get_climate() != receipt.new_climate) { throw Error('Climate has advanced since the outbreak'); }
		for (id of receipt.born) {
			if (!e.game.um.has_unit(id) || e.game.um.get_unit(id).get_tile() != tm.get_tile(e.data.x,e.data.y)) { throw Error('Wildlife already moved'); }
		}
		if (receipt.terrain > 0) { tm.validate_terrain_rollback(receipt.terrain); }
		for (id of receipt.born) { e.game.um.despawn_unit(id); }
		if (receipt.terrain > 0) { tm.rollback_terrain(receipt.terrain); }
		if (receipt.warming) {
			const climate = receipt.old_climate;
			tm.schedule_climate(climate.pending,climate.progress,climate.increment,climate.threshold,climate.sunspots);
		}
		tm.set_ecology_history(receipt.owner,receipt.old.clean,receipt.old.accumulator);
		if (#is_defined(receipt.turn)) { base.set('ecology_response_turn',receipt.turn); } else { base.unset('ecology_response_turn'); }
	},
};
