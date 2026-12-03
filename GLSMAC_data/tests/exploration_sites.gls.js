const behavior = #include('./_behavior');
const command = #include('../default/game/event/explore_site');
for (feature of ['monolith', 'unity_pod']) {
	const name = feature + '';
	behavior.scenario('site exploration and rollback at a ' + name, () => {
		const f = #include('./_research_fixture')(false);
		const unit = f.game.get_um().get_unit(f.unit_id);
		const tile = unit.get_tile(); const tm = f.game.get_tm();
		const data = {unit_id: unit.id, x: tile.x, y: tile.y, turn: f.game.get_turn()};
		const features = #clone(tile.features); features[name] = true;
		const e = {caller: unit.owner}; e.game = f.game; e.data = data;
		f.with_write(() => { tm.apply_terrain([{x: tile.x, y: tile.y, features: features}], []); });
		const before = unit.morale + 0;
		data.choice = name == 'monolith' ? 'upgrade' : 'pod';
		test.assert(!#is_defined(command.validate(e)));
		if (name == 'unity_pod') {
			const drawn = command.resolve(e); test.assert(drawn.kind == 'research' || drawn.kind == 'survey' || drawn.kind == 'energy');
			const choices = f.game.get('technology_rules');
			for (tech of choices) {
				if (f.game.technologies.available(tech.id,unit.owner + 1,true)) { e.resolved = {kind:'research',discovery:tech.id + 0}; break; }
			}
		}
		f.with_write(() => { e.applied = command.apply(e); });
		test.assert(#is_defined(command.validate(e)));
		if (name == 'monolith') {
			test.assert(unit.morale == before + 1 && unit.monolith_upgrade);
		} else {
			test.assert(!unit.get_tile().features.unity_pod);
			test.assert(f.game.technologies.has_tech(e.resolved.discovery, unit.owner + 1));
		}
		f.with_write(() => { command.rollback(e); });
		test.assert(!#is_defined(command.validate(e)));
		if (name == 'monolith') {
			test.assert(unit.morale == before && !unit.monolith_upgrade);
			data.choice = 'repair'; f.with_write(() => { const injured = f.game.get_um().get_unit(f.unit_id); injured.health = 0.5; e.applied = command.apply(e); });
			test.assert(unit.health == 1.0); f.with_write(() => { command.rollback(e); });
			test.assert(unit.health == 0.5);
		} else {
			test.assert(unit.get_tile().features.unity_pod);
			test.assert(!f.game.technologies.has_tech(e.resolved.discovery, unit.owner + 1));
			const previous = f.game.get_known_tiles(unit.owner,false);
			e.resolved = {kind:'survey'}; f.with_write(() => { e.applied = command.apply(e); });
			test.assert(#sizeof(f.game.get_known_tiles(unit.owner,false)) > #sizeof(previous));
			f.with_write(() => { command.rollback(e); }); test.assert(f.game.get_known_tiles(unit.owner,false) == previous);
			const player = f.game.get_player(unit.owner);
			if (!player.get_energy_state().initialized) { f.with_write(() => { player.initialize_energy(10); }); }
			const credits = player.get_energy_state().credits + 0;
			e.resolved = {kind:'energy',credits:25}; f.with_write(() => { e.applied = command.apply(e); });
			test.assert(player.get_energy_state().credits == credits + 25); f.with_write(() => { command.rollback(e); });
			test.assert(player.get_energy_state().credits == credits);
		}
	});
}
