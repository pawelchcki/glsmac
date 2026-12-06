const mask = (def) => { return #typeof(def.abilities) == 'Int' ? def.abilities : 0; };
return (e, psi) => {
	const attacker = e.data.attacker; const defender = e.data.defender;
	const a = attacker.get_def(); const d = defender.get_def();
	let city = null; let open = false; let amplifier = false; let perimeter = false;
	if (#typeof(defender.get_tile) == 'Callable') {
		const tile = defender.get_tile(); city = tile.get_base();
		open = tile.is_land == true && city == null && tile.rockiness <= 1 && tile.features.xenofungus != true;
		if (city != null && #typeof(city.has_facility) == 'Callable') {
			perimeter = attacker.is_land == true && (city.has_facility('PERIMETER_DEFENSE') || city.get_owner().get_faction().id == 'HIVE');
		}
	}
	if (psi && #typeof(e.game.get_bm) == 'Callable') {
		for (base of e.game.get_bm().get_bases()) {
			if (base.get_owner().id == defender.owner && base.has_facility('NEURAL_AMPLIFIER')) { amplifier = true; break; }
		}
	}
	const fast = attacker.is_land == true && (a.chassis == 1 || a.chassis == 2);
	const inputs = {
		attack:mask(a), defense:mask(d), psi:psi, airAttack:attacker.is_air == true, airTarget:defender.is_air == true,
		fastLand:fast, perimeter:perimeter, nerveGas:e.data.nerve_gas == true, neuralAmplifier:amplifier,
		nativeTarget:d.morale == 'NATIVE', defenderMorale:defender.morale + 0,
	};
	if (psi) { return #js_call('game/unit-abilities','combat',inputs); }
	let adjustment = 0; let citizen = false;
	if (#typeof(e.game.get_player) == 'Callable' && attacker.owner >= 0 && attacker.owner < 7) {
		const owner = e.game.get_player(attacker.owner);
		citizen = owner.type != 'computer' && owner.get_difficulty_level() == 'Citizen' && defender.owner < 7 && e.game.get_player(defender.owner).type == 'computer';
		adjustment = owner.get_social_state().ratings[4];
	}
	inputs.weapon = a.combat.offense + 0; inputs.armor = d.combat.defense + 0; inputs.attackerMorale = attacker.morale + 0;
	inputs.attackerPower = #round(attacker.health * 10.0 * #to_float(a.combat.reactor));
	inputs.defenderPower = #round(defender.health * 10.0 * #to_float(d.combat.reactor));
	inputs.moraleAdjustment = adjustment; inputs.citizenAttack = citizen; inputs.mobileInOpen = fast && open;
	inputs.infantryAtBase = attacker.is_land == true && city != null && !fast; inputs.transportTarget = d.weapon == 19;
	return #js_call('game/unit-abilities','fieldStrength',inputs);
};
