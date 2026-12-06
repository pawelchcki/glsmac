const mask = (def) => { return #typeof(def.abilities) == 'Int' ? def.abilities : 0; };
const has_bit = (flags, bit) => {
	let divisor = 1;
	let i = 0;
	while (i < bit) {
		divisor = divisor * 2;
		i = i + 1;
	}
	return (flags / divisor) % 2 == 1;
};
const to_tactical_abilities = (flags) => {
	let out = 0;
	if (has_bit(flags, 11)) { out = out + 1; }
	if (has_bit(flags, 18)) { out = out + 2; }
	if (has_bit(flags, 9)) { out = out + 4; }
	if (has_bit(flags, 8)) { out = out + 8; }
	if (has_bit(flags, 5)) { out = out + 16; }
	if (has_bit(flags, 17)) { out = out + 32; }
	if (has_bit(flags, 20)) { out = out + 128; }
	if (has_bit(flags, 24)) { out = out + 256; }
	if (has_bit(flags, 25)) { out = out + 512; }
	if (has_bit(flags, 15)) { out = out + 1024; }
	return out;
};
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
	const a_mask = mask(a); const d_mask = mask(d);
	const inputs = {
		attack:a_mask, defense:d_mask, psi:psi, airAttack:attacker.is_air == true, airTarget:defender.is_air == true,
		fastLand:fast, perimeter:perimeter, nerveGas:e.data.nerve_gas == true, neuralAmplifier:amplifier,
		nativeTarget:d.morale == 'NATIVE', defenderMorale:defender.morale + 0,
	};
	if (psi) {
		const res = #js_call('game/unit-abilities','combat',inputs);
		res.traced = TracedRules.combat.tactical_strength({
			attacker: {
				triad: attacker.is_air == true ? 2 : (attacker.is_land == true ? 0 : 1),
				speed: fast ? 2 : 1,
				weapon: (0 - 1),
				armor: 1,
				morale: attacker.morale + 0,
				abilities: to_tactical_abilities(a_mask),
			},
			defender: {
				triad: defender.is_air == true ? 2 : (defender.is_land == true ? 0 : 1),
				speed: 1,
				weapon: 1,
				armor: (0 - 1),
				morale: defender.morale + 0,
				abilities: to_tactical_abilities(d_mask),
				is_wild: d.morale == 'NATIVE',
			},
			base_population: city != null ? 1 : 0,
			facilities: perimeter ? 4 : 0,
			project: amplifier ? 2 : 0,
		});
		return res;
	}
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
	const field = #js_call('game/unit-abilities','fieldStrength',inputs);
	field.traced = TracedRules.combat.tactical_strength({
		attacker: {
			triad: attacker.is_air == true ? 2 : (attacker.is_land == true ? 0 : 1),
			speed: fast ? 2 : 1,
			weapon: a.combat.offense + 0,
			armor: a.combat.defense + 0,
			reactor: a.combat.reactor + 0,
			morale: attacker.morale + 0,
			social_morale: adjustment,
			abilities: to_tactical_abilities(a_mask),
		},
		defender: {
			triad: defender.is_air == true ? 2 : (defender.is_land == true ? 0 : 1),
			speed: 1,
			weapon: d.weapon == 19 ? 0 : (d.combat.offense + 0),
			armor: d.combat.defense + 0,
			reactor: d.combat.reactor + 0,
			morale: defender.morale + 0,
			abilities: to_tactical_abilities(d_mask),
			is_wild: d.morale == 'NATIVE',
		},
		base_population: city != null ? 1 : 0,
		facilities: perimeter ? 4 : 0,
	});
	return field;
};
