// Inputs contain declared participants and technologies. Comparison rows from
// the independent recording are read only after the actual command completes.
const f = test.natural_startup_fixture(fixture.width, fixture.height, fixture.terrain);
const game = f.game;
const sources = #include('./_natural_first_city_sources_fixture')({text_profile: ''});
const politics = fixture.profile == 'social-politics-activation-v1';
const rosters = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
const file = politics ? 'gaians.txt' : 'morgan.txt';
const lines = #split(sources.sources[file], '\n');
if (politics) {
	const fields = #split(lines[2], ',');
	test.assert(fields[1] == fixture.starting_technology_override.from);
	fields[1] = fixture.starting_technology_override.to;
	let bonuses = '';
	for (field of fields) { if (bonuses != '') { bonuses += ','; } bonuses += field; }
	lines[2] = bonuses + ',ENERGY,' + #to_string(fixture.added_starting_energy);
	lines[4] = 'Economics,Free Market,nil';
} else {
	lines[3] = 'Economics,Free Market,Economy';
	lines[4] = 'Economics,Planned,nil';
}
let updated = ''; for (line of lines) { updated += line + '\n'; }
sources.sources[file] = updated; sources.reload();
#include('../default/factions').configure({
	add: (id, data) => { f.fm.add(id, data); }, import_colors: (name) => { return f.colors; },
	import_base_names: (name) => { return {land: ['Synthetic Base'], water: ['Synthetic Port']}; },
}, sources.glsmac);
#include('../default/game/events')(game);
f.initialize_declared_players(rosters, fixture.difficulty);
f.configure_declared_world();
const human = game.get_player(); const players = game.get_players(); const morgan = players[3];
test.assert(#sizeof(players) == 7 && human.id == 0 && morgan.get_faction().id == 'MORGANITES');
game.set('technology_rules', [{id:43, name:'Doctrine: Loyalty'}, {id:45, name:'Industrial Economics'}]);
const research = game.technologies;
const set_ownership = (technology, mask) => {
	f.with_write(() => { research.set(technology, [(0 - 1),(0 - 1)], mask, [0,0,0,0]); });
};
set_ownership(43, politics ? 2 : 0); set_ownership(45, 0);
f.with_write(() => {
	for (p of players) { p.initialize_energy(10 + p.get_faction().economy_bonuses.starting_energy); }
});
const ui = #include('../default/game/social_engineering');
const cpu = #include('../default/game/event/computer_social_policy');
let draft = null;
for (action of actions) {
	const kind = action.kind == 'hold-human-and-end-turn' ? 'end-turn' : action.kind;
	switch (kind) {
		case 'open': { draft = ui.open(human.get_social_state()); break; }
		case 'choose-police-state': {
			test.assert(human.get_social_state().available[0][1]);
			draft.models[0] = 1; break;
		}
		case 'confirm': {
			game.event('set_social_policy', {turn:game.get_turn(), models:draft.models, allocation:draft.allocation});
			f.process_events(); draft = null; break;
		}
		case 'cancel': { draft = null; break; }
		case 'end-turn': {
			f.with_write(() => { game.advance_turn(game.get_turn() + 1); });
			if (!politics && game.get_turn() == fixture.watch.through_turn) {
				test.assert(cpu.proposal(game, morgan) == null);
				// Isolate the recorded discovery edge from rival research timing.
				set_ownership(fixture.watch.availability_tech, 16);
				test.assert(cpu.proposal(game, morgan) != null);
				const previous = morgan.get_energy_state().credits;
				game.event('computer_social_policy', {player_id:morgan.id, turn:game.get_turn()});
				f.process_events();
				test.assert(previous - morgan.get_energy_state().credits == recorded_payment);
			}
			break;
		}
		case 'initial-snapshot': { break; }
		case 'snapshot': { break; }
		case 'hold-all-ready-human-units': { break; }
		default: { throw Error('Unhandled social replay action: ' + action.kind); }
	}
	for (reference of checkpoints) {
		if (reference.action == action.id) {
			test.assert(game.get_turn() == reference.turn);
			for (player of players) {
				const actual = player.get_social_state(); const wanted = reference.players[player.id];
				test.assert([actual.models, actual.pending_models, actual.ratings, actual.pending_ratings, actual.upheaval_cost_paid] == wanted,
					action.id + ' ' + player.get_faction().id);
			}
			if (politics) {
				const selection = draft == null ? [] : [draft.models, human.preview_social_models(draft.models).ratings];
				test.assert(selection == reference.draft, action.id + ' draft');
			}
			#print('SOCIAL_CHECKPOINT ' + action.id);
		}
	}
}

// Exercise rollback and unavailable/insufficient proposals independently of the
// recorded checkpoint count. The world's interest here is its live transaction.
if (!politics) {
	const before = human.get_social_state();
	const money = human.get_energy_state().credits;
	set_ownership(43, 2);
	const models = [1,0,0,0];
	const rates = [40,10,50];
	const turn = game.get_turn();
	test.assert(#is_defined(human.validate_social_policy(models, rates, turn)), 'unaffordable proposal');
	test.assert(human.get_social_state().models == before.models && human.get_energy_state().credits == money);
	f.with_write(() => { human.change_energy(100, money, turn); });
	const cost = human.preview_social_models(models).cost;
	let first = 0; let second = 0;
	f.with_write(() => {
		first = human.apply_social_policy(models, rates, turn);
		second = human.apply_social_policy(models, [30,20,50], turn);
	});
	test.assert(human.get_social_allocation() == [30,20,50] && human.get_energy_state().credits == money + 100 - cost);
	let stale = false;
	try { f.with_write(() => { human.rollback_social_policy(first); }); } catch { : (err) => { stale = true; } }
	test.assert(stale && human.get_social_allocation() == [30,20,50]);
	f.with_write(() => { human.rollback_social_policy(second); });
	test.assert(human.get_social_allocation() == rates && human.get_social_state().upheaval_cost_paid == cost);
	test.assert(f.participant_codec_invariant(), 'player snapshots preserve paid energy, the pending policy, ratings, allocation and active model');
	f.with_write(() => { human.rollback_social_policy(first); });
	test.assert(human.get_social_allocation() == before.allocation && human.get_social_state().pending_models == before.pending_models);
	test.assert(human.get_energy_state().credits == money + 100);
	const names = [
		'Doctrine: Loyalty','Ethical Calculus','Secrets of the Human Brain',
		'Industrial Economics','Planetary Networks','Centauri Empathy',
		'Advanced Military Algorithms','Cyberethics','Industrial Automation',
		'Digital Sentience','Eudaimonia','The Will to Power',
	];
	const definitions = []; let id = 0;
	for (name of names) {
		definitions :+ {id:id + 0, name:name + ''};
		set_ownership(id, 22); id++;
	}
	game.set('technology_rules', definitions);
	const choices = morgan.get_social_state().available;
	for (let row = 0; row < 4; row++) {
		for (let column = 0; column < 4; column++) {
			test.assert(choices[row][column] == !(row == 1 && column == 2));
		}
	}
	test.assert(#is_defined(morgan.validate_social_policy([0,2,0,0], rates, turn)), 'faction opposition blocks choice despite technology');
	const hive = players[1];
	test.assert(hive.preview_social_models([1,0,0,0]).ratings[1] == 0, 'Hive efficiency immunity');
	// Four simultaneous non-defaults, including research and the hidden Talent factor.
	test.assert(human.preview_social_models([2,3,2,1]).ratings == [0,9,(0 - 2),0,(0 - 1),(0 - 4),0,5,(0 - 2),0,4]);
}

// Separate synthetic input for model-specific faction bonuses absent from the
// traced seven-player roster. No recorded checkpoint uses these declarations.
if (!politics) {
	const isolated = test.natural_startup_fixture(4,4,'flat-arid');
	const profile = #include('../default/game/faction_ratings').profile(test.parse_smac_text(
		'#SYNTHETIC\nHeader\nIMPUNITY,Power,PENALTY,Free Market,ROBUST,SUPPORT\nPolitics,Police State,Police\nPolitics,Democratic,nil\n#END\n', 'dialogs'), 'SYNTHETIC');
	isolated.fm.add('SYNTHETIC', {name:'Synthetic', colors:isolated.colors, social_profile:profile,
		bases:{names:{land:['Synthetic'],water:['Port']},
			render:{type:'sprite_grid',file:'synthetic.pcx',grid_x:1,grid_y:1,cell_width:100,cell_height:75,cell_padding:1}}});
	isolated.initialize_declared_players(['SYNTHETIC'], 'Citizen'); isolated.configure_declared_world();
	const owner = isolated.game.get_player();
	test.assert(owner.get_social_state().agenda == [0,1] && owner.get_social_state().opposition == [0,2]);
	test.assert(owner.preview_social_models([0,0,1,0]).ratings == [0,0,2,0,2,0,0,0,0,0,0]);
	test.assert(owner.preview_social_models([0,1,0,0]).ratings == [2,0,0,0,0,(0 - 10),0,(0 - 6),0,0,0]);
	test.assert(owner.preview_social_models([2,0,0,0]).ratings[2] == (0 - 1));
	test.assert(isolated.participant_codec_invariant());
}
