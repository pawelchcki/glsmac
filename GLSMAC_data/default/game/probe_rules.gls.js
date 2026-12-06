const parse = (document) => {
	// Prototype 6 is the source-granted land Probe Team. Small synthetic
	// component sets can omit that prototype entirely.
	const rows = document.rows('UNITS');
	if (#sizeof(rows) < 8) { return null; }
	const row = rows[7]; if (#sizeof(row) < 8 || #uppercase(#trim(row[0])) != 'PROBE TEAM') { return null; }
	for (chassis of document.rows('CHASSIS')) {
		if (#trim(chassis[0]) == #trim(row[1])) {
			const movement = #to_int(#trim(chassis[8]));
			if (movement < 1 || movement > 8 || #trim(chassis[9]) != '0') { throw Error('Unsupported Probe Team chassis'); }
			return {id:'ProbeTeam', name:#trim(row[0]), movement:movement, weapon_mode:11,
				prerequisite:#trim(row[7]), combat:{kind:'civilian', offense:0, defense:1, reactor:1}};
		}
	}
	throw Error('Probe Team chassis not found');
};
const configure = (game, grants, definition) => {
	game.set('probe_operation', null);
	game.set('probe_enabled', definition != null);
	game.set('starting_colony_pods',grants.pods);
	game.set('starting_combat_grants',#is_defined(grants.combat) ? grants.combat : {});
	game.set('starting_probe_teams',definition != null ? grants.probes : {});
	if (definition == null) { return; }
	game.on('event_result', (e) => {
		if (game.is_master() && e.success && e.name == 'probe_operations' && e.data.action == 'download') {
			#include('./probe_operations').finish_turn(game);
		}
	});
};
const morale_rates = (opts) => { return TracedRules.diplomacy.probe_morale_rates(opts); };
const mission_odds = (opts) => { return TracedRules.diplomacy.probe_success(opts); };
const effective_morale = (opts) => { return TracedRules.diplomacy.probe_morale_rates(opts).effective_morale; };
return {parse:parse, configure:configure, morale_rates:morale_rates, mission_odds:mission_odds, effective_morale:effective_morale};
