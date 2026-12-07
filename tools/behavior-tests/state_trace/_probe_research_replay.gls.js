const rival_case = rival_input == 1;
const fixture = #include('./_probe_operations_fixture')(rival_case,sites,false);
const f = fixture.f; const game = f.game; const victim = fixture.victim;
const tile = fixture.tile; const spawn_probe = fixture.spawn_probe; let unit_id = fixture.id;
const operations = fixture.operations; const send = fixture.send; const popup = fixture.popup;
const acknowledge = fixture.acknowledge; const tech = fixture.tech; const players = game.get_players();
for (action of actions) {
	switch (action.kind) {
		case 'replay-probe-encounter-to-mission-menu': { send('begin'); break; }
		case 'select-research-mission': {
			for (button of fixture.controls()) { if (button.name == 'Procure Research Data') { button.click(); } }
			test.assert(popup.selected == 1,'second mission highlighted'); break;
		}
		case 'confirm-research-mission': { acknowledge(); break; }
		case 'acknowledge-extraction': { acknowledge(); break; }
		case 'acknowledge-acquisition': { acknowledge(); break; }
		case 'acknowledge-loss': { acknowledge(); break; }
		case 'move-gaian-scout-out-of-capital': { break; }
		case 'stage-and-read-back-hive-probe-and-local-knowledge': {
			// Declared editor placement of the same prototype in this fixture.
			f.with_write(() => {
				game.um.despawn_unit(game.um.get_unit(unit_id));
				game.set_relationship(0,1,game.get_relationship(0,1),24);
				game.set_relationship(1,0,game.get_relationship(1,0),24);
			}); unit_id = spawn_probe(sites.probe_adjacent); break;
		}
		case 'end-turn-and-observe-hive-probe': { game.event('complete_turn',{}); f.process_events(); break; }
		case 'acknowledge-original-download-notice': { acknowledge(); break; }
		default: { throw Error('Unsupported action ' + action.kind); }
	}
	for (reference of checkpoints) {
		if (reference.action != action.id) { continue; }
		const current = operations.pending(game);
		const stage = current == null ? 'map' : current.stage;
		test.assert(stage == reference.stage, action.id + ' ' + stage);
		test.assert(fixture.shown() == (stage != 'map') && (!fixture.shown() || popup.stage == stage), action.id + ' mounted popup');
		test.assert(game.get_turn() == reference.turn, action.id + ' turn');
		let mask = 0; let bit = 2;
		for (p of players) { if (game.technologies.has_tech(tech,p.id + 1)) { mask += bit; } bit = bit * 2; }
		test.assert(mask == reference.mask, action.id + ' technology holders');
		let position = [];
		if (game.um.has_unit(unit_id)) {
			const team = game.um.get_unit(unit_id); position = [team.get_tile().x,team.get_tile().y,team.morale];
		}
		test.assert(position == reference.unit,action.id + ' probe coordinates and morale');
		if (!rival_case) {
			let count = game.get('probe_thefts_1_0'); if (!#is_defined(count)) { count = 0; }
			test.assert(count == reference.count, action.id + ' theft count');
			test.assert((victim.get('probe_research_targeted') == true) == (reference.targeted == 1), action.id + ' victim base flag');
		}
		#print('PROBE_CHECKPOINT ' + action.id);
	}
}
