const behavior = #include('./_behavior');
const make = () => {
	const initial = [];
	const bases = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
	for (let i = 0; i < 7; i++) {
		const rows = [];
		for (let j = 0; j < 8; j++) {
			const status = ((i == 0 && j == 2) || (i == 1 && j == 1)) ? 14 : 0;
			rows :+ [status,0,0,7,0,(0-1)];
		}
		const base = bases[i]; initial :+ [rows,100,[i],base[0],base[1]];
	}
	return #include('./_diplomacy_replay')(initial,false);
};

behavior.scenario('Retained diplomatic relationships and repeated Treaty, Vendetta, truce and surrender decisions', () => {
	test.assert(#js_call('tests/diplomacy','run',{}) == 8, 'Recorded friction responses and capital-guard policy');
	const f = make(); const game = f.game; const read = () => { return game.diplomacy.view(0); };
	const flags = () => { return game.diplomacy.flags(0,1) % 32; };
	f.reply('open'); f.reply('continue');
	const stale = read().revision - 1;
	game.event('diplomacy_action',{peer:1,action:'end_call',revision:stale}); f.process_events();
	test.assert(read().stage == 'business' && read().revision == stale + 1, 'Stale command leaves negotiation intact');
	f.reply('end_call');
	f.reply('open'); f.reply('continue');
	f.reply('cancel_treaty'); f.reply('cancel'); test.assert(flags() == 14);
	f.reply('cancel_treaty'); f.reply('confirm'); f.reply('continue'); test.assert(flags() == 12);
	f.reply('declare_vendetta'); f.reply('confirm'); f.reply('continue'); test.assert(flags() == 24);
	f.reply('open'); f.reply('continue'); f.reply('offer_truce'); f.reply('accept'); f.reply('continue');
	f.reply('decline'); f.reply('end_call'); test.assert(flags() == 12);
	f.reply('open'); f.reply('continue'); f.reply('declare_vendetta'); f.reply('confirm'); f.reply('continue');
	f.reply('open'); f.reply('continue'); f.reply('surrender'); f.reply('confirm');
	test.assert(flags() == 15); f.reply('continue'); f.reply('continue'); f.reply('continue'); f.reply('end_call');
	test.assert(flags() == 15 && game.diplomacy.flags(1,0) % 32 == 15);
	test.assert(game.get_relationship(0,1) == game.diplomacy.flags(0,1) && game.get_contacts() == [1]);
	const before = game.get_relationship(0,1);
	f.with_write(() => { game.set_relationship(0,1,before,0); });
	test.assert(game.get_contacts() == [] && game.diplomacy.flags(0,1) == 0 && game.get_relationship(1,0) % 32 == 15);
	f.retire();
});
behavior.scenario('Unit and base gifts change ownership through live events', () => {
	const f = make(); const game = f.game;
	f.reply('open'); f.reply('continue'); f.reply('proposal'); f.reply('gift'); f.reply('gift_unit');
	const first = game.diplomacy.view(0).choices; const initial_units = game.tm.get_tile(19,67).get_units(); const scout = initial_units[0];
	test.assert(scout.owner == 0);
	f.reply(first[1]); f.reply('continue');
	test.assert(game.um.get_unit(scout.id).owner == 1);
	f.reply('proposal'); f.reply('gift'); f.reply('gift_base');
	const next = game.diplomacy.view(0).choices; f.reply(next[1]); f.reply('continue'); f.reply('end_call');
	test.assert(game.tm.get_tile(19,67).get_base().get_owner().id == 1);
	f.retire();
});
behavior.scenario('Pact withdrawal returns both exposed Scouts to their own capitals', () => {
	const f = make(); const game = f.game;
	f.declare_relationship(0,1,[15,0,0,7,0,(0-1)]);
	f.declare_relationship(1,0,[15,0,0,7,0,(0-1)]);
	const our_units = game.tm.get_tile(19,67).get_units(); const ours = our_units[0].id;
	const their_units = game.tm.get_tile(1,3).get_units(); const theirs = their_units[0].id;
	f.place_diplomatic_unit(ours,2,4); f.place_diplomatic_unit(theirs,18,66);
	f.reply('open'); f.reply('continue'); f.reply('cancel_pact'); f.reply('dissolve');
	test.assert(game.um.get_unit(ours).get_tile().x == 2 && game.um.get_unit(theirs).get_tile().x == 18);
	f.reply('continue');
	const a = game.um.get_unit(ours).get_tile(); const b = game.um.get_unit(theirs).get_tile();
	test.assert(a.x == 19 && a.y == 67 && b.x == 1 && b.y == 3, 'Both exposed units survive and return');
	f.reply('continue'); f.reply('end_call'); f.retire();
});
behavior.scenario('Territorial protest retains a Truce unit and withdraws a Treaty partner', () => {
	const f = make(); const game = f.game;
	f.declare_relationship(0,1,[12,0,0,7,0,(0-1)]);
	f.declare_relationship(1,0,[12,0,0,7,0,(0-1)]);
	f.place();
	f.reply('open'); f.reply('continue'); f.reply('decline'); f.reply('decline'); f.reply('decline');
	test.assert(game.diplomacy.view(0).choices == ['end_call','proposal','protest_territory']);
	f.reply('protest_territory'); test.assert(game.diplomacy.view(0).stage == 'territory_refused');
	f.reply('continue'); test.assert(f.scout().x == 18 && f.scout().y == 66);
	f.reply('end_call'); f.reply('open'); f.reply('continue'); f.reply('propose_treaty');
	f.reply('accept'); f.reply('continue'); f.reply('continue'); f.reply('protest_territory');
	test.assert(game.diplomacy.view(0).stage == 'territory_withdraw' && f.scout().x == 18);
	f.reply('continue'); test.assert(f.scout().x == 1 && f.scout().y == 3);
	test.assert(game.diplomacy.flags(1,0) % 32 == 14);
	f.reply('end_call'); f.retire();
});
behavior.scenario('Pact units receive allied base repairs while the partner keeps control of its production', () => {
	const f = make(); const game = f.game;
	const units = game.tm.get_tile(19,67).get_units(); const scout = units[0];
	f.place_diplomatic_unit(scout.id,3,3);
	const step = {}; step.unit = scout; step.tile = game.tm.get_tile(1,3);
	game.event('move_unit',step); f.process_events();
	test.assert(scout.get_tile().x == 3);
	const support = #include('../default/game/terraforming_support');
	game.set('terraforming_support_rules',{version:1,bunker_defense_percent:25,sensor_defense_percent:25,repair_bonus:0.1});
	test.assert(support.repair_bonus(game,scout) == 0.0);
	const row = game.diplomacy.editor(0,1);
	game.event('diplomacy_edit',{from:0,kind:'status',changes:[{to:1,before:row.status,after:row.status + 16}],revision:row.revision});
	f.process_events();
	game.event('move_unit',step); f.process_events(); f.finish_unit_move(scout.id); f.process_events();
	test.assert(scout.get_tile().x == 1 && support.repair_bonus(game,scout) == 0.1);
	const intel = game.diplomacy.allied_report(0,1);
	test.assert(#sizeof(intel.bases) == 1 && #sizeof(intel.units) == 1 && intel.bases[0].population == 1);
	test.assert(scout.owner == 0 && game.tm.get_tile(1,3).get_base().get_owner().id == 1);
	f.retire();
});
