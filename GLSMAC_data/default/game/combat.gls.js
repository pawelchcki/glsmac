const support = #include('./terraforming_support');
const combatant = (game, unit) => {
	const def = unit.get_def(); const model = def.combat;
	let social = 0; let planet = 0; let faction = 0;
	if (#typeof(game.get_player) == 'Callable' && #typeof(unit.owner) == 'Int' && unit.owner >= 0 && unit.owner < 7) {
		const player = game.get_player(unit.owner);
		if (#typeof(game.get)=='Callable') {
			const bonuses=game.get('faction_combat_morale');
			if (#typeof(bonuses)=='Object') {
				const bonus=bonuses[player.get_faction().id]; if (#is_defined(bonus)) { faction=bonus + 0; }
			}
		}
		if (#typeof(player.get_social_state) == 'Callable') {
			const ratings = player.get_social_state().ratings;
			social = ratings[4] + 0; planet = ratings[7] + 0;
		}
	}
	return {offense:#is_defined(model) ? model.offense + 0 : 0, defense:#is_defined(model) ? model.defense + 0 : 0,
		morale:unit.morale + 0, social:social, faction:faction, planet:planet,
		flags:#is_defined(def.ability_flags) ? def.ability_flags + 0 : 0,
		land:unit.is_land == true, air:unit.is_air == true,
		mobile:#is_defined(def.movement_per_turn) && def.movement_per_turn > 1.0};
};
const has = (unit, mask) => {
	const flags = unit.get_def().ability_flags;
	return #is_defined(flags) && (flags / mask) % 2 == 1;
};
return {
	has:has,
	strength:(e, psi, duel) => {
		const a = e.data.attacker; const d = e.data.defender;
		const tile = #typeof(d.get_tile) == 'Callable' ? d.get_tile() : null;
		const base = tile != null ? tile.get_base() : null;
		const src = #typeof(a.get_tile) == 'Callable' ? a.get_tile() : null;
		const height = tile != null && src != null && #is_defined(src.elevation) && #is_defined(tile.elevation) ?
			(src.elevation / 1000) - (tile.elevation / 1000) : 0;
		const cover = support.defense(e.game,d);
		let amplifier = false; let perimeter = false;
		if (base != null && base.get_owner().id == d.owner) {
			perimeter = base.has_facility('PERIMETER_DEFENSE') || base.get_owner().get_faction().id == 'HIVE';
		}
		if (psi && #typeof(e.game.get_bm) == 'Callable') {
			for (city of e.game.get_bm().get_bases()) {
				if (city.get_owner().id == d.owner && city.has_facility('NEURAL_AMPLIFIER')) { amplifier = true; break; }
			}
		}
		return #js_call('game/combat','strength',{
			attacker:combatant(e.game,a), defender:combatant(e.game,d), psi:psi, duel:duel == true,
			base:base != null, perimeter:perimeter, neuralAmplifier:amplifier, transportTarget:d.get_def().weapon == 19,
			height:height, river:src != null && tile != null && src.features.river != true && tile.features.river == true,
			rough:tile != null && tile.rockiness >= 3, fungus:tile != null && tile.features.xenofungus == true,
			fortified:cover.bunker_percent, sensor:cover.sensor_percent, gas:e.data.nerve_gas == true});
	},
};
