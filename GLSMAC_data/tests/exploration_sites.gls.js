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
			// A resolved land vehicle award adds a single independent unit.
			f.with_write(() => {
				f.game.um.define_unit('UnityRover',{name:'Unity Rover',morale:'SYNTHETIC',type:'static',
					movement_type:'land',movement_per_turn:2,render:{type:'sprite',file:'synthetic.pcx',x:0,y:0,w:1,h:1,cx:0,cy:0}});
			});
			// Exercise the host draw with a controlled RNG and the real design
			// registry and scenario rules. The event is applied to the live game.
			const draw = {caller:unit.owner,data:data,game:{random:{get_int:(lo,hi) => { return hi; }}}};
			draw.game.get = (key) => { return key == 'technology_rules' ? undefined : f.game.get(key); };
			draw.game.get_player = f.game.get_player; draw.game.tm = tm; draw.game.um = f.game.um;
			const count = #sizeof(f.game.um.get_units()); e.resolved = command.resolve(draw);
			test.assert(e.resolved.kind == 'rover');
			f.with_write(() => { e.applied = command.apply(e); });
			const recovered = f.game.um.get_unit(e.applied.rover);
			test.assert(#sizeof(f.game.um.get_units()) == count + 1 && !tile.features.unity_pod);
			test.assert(recovered.def == 'UnityRover' && recovered.owner == unit.owner && recovered.get_tile() == tile);
			test.assert(recovered.get_home_base_id() == 0 && recovered.movement == 2.0);
			f.with_write(() => { recovered.set_order('HOLD'); });
			let stale = false;
			try { f.with_write(() => { command.rollback(e); }); } catch { : (err) => { stale = true; } }
			test.assert(stale && f.game.um.has_unit(recovered.id) && !tile.features.unity_pod);
			f.with_write(() => { recovered.set_order('NO_ORDERS'); });
			f.with_write(() => { command.rollback(e); });
			test.assert(#sizeof(f.game.um.get_units()) == count && tile.features.unity_pod);
			draw.game.tm = {get_tile:(x,y) => { return {is_land:false}; }};
			test.assert(command.resolve(draw).kind != 'rover'); draw.game.tm = tm;
			f.game.set('scenario_settings',{rules:512}); let rejected = false;
			test.assert(command.resolve(draw).kind != 'rover');
			try { f.with_write(() => { command.apply(e); }); } catch { : (err) => { rejected = true; } }
			test.assert(rejected && #sizeof(f.game.um.get_units()) == count && tile.features.unity_pod);
		}
	});
}
