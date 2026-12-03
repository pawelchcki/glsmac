const rival_case = rival_input == 1;
const f = test.natural_startup_fixture(40,80,'flat-arid');
const game = f.game;
const sources = #include('./_natural_first_city_sources_fixture')({text_profile:''});
// Supply the documented faction bonus and a compact prototype source. The
// production parser, unit definition and grants table consume both declarations.
const component_rows = #split(#include('./_startup_unit_rules_fixture').source,'\n');
component_rows[1] = '7';
let components = '';
for (line of component_rows) {
	if (line == '#CHASSIS') {
		for (let i = 3; i < 6; i++) { components += 'Reserved,Infantry,Gun,Scout,3,0,0,None,-1,00000000000000000000000000\n'; }
		components += 'Probe Team,Infantry,Probe,Scout,11,0,0,InfNet,-1,00000000000000000000000000\n';
	}
	components += line + '\n';
}
sources.unit_document = test.parse_smac_text(components,'rules');
const file = rival_case ? 'hive.txt' : 'gaians.txt';
const lines = #split(sources.sources[file],'\n'); lines[2] = lines[2] + ',UNIT,6';
let source = ''; for (line of lines) { source += line + '\n'; }
sources.sources[file] = source; sources.reload();
#include('./_natural_startup_mechanics')(f,sources);
const factions = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
f.initialize_declared_players(factions,'Citizen'); f.configure_declared_world();
const players = game.get_players();
const grants = game.get('starting_probe_teams');
test.assert(grants[rival_case ? 'HIVE' : 'GAIANS'] == 1, 'faction source grants declared prototype');
game.set('technology_rules',[{id:6,name:'Centauri Ecology'},{id:43,name:'Doctrine: Loyalty'}]);
const owner = rival_case ? 1 : 0;
const donor = 1 - owner;
const tile = (point) => { return game.tm.get_tile(point[0],point[1]); };
const city = (id, point) => {
	game.event('spawn_base',{owner:players[id],tile:tile(point),facilities:['HEADQUARTERS']});
	f.process_events();
	return tile(point).get_base();
};
const gaia = city(0, sites.gaia);
const hive = city(1, sites.hive_home);
const victim = rival_case ? gaia : hive;
const scout = (id,point) => {
	game.event('spawn_unit',{owner:players[id],type:'ScoutPatrol',tile:tile(point),morale:1,health:1.0});
	f.process_events();
};
scout(0, rival_case ? sites.gaian_scout : sites.gaia); scout(1,sites.hive_home);
const spawn_probe = (point) => {
	game.event('spawn_unit',{owner:players[owner],type:'ProbeTeam',tile:tile(point),morale:1,health:1.0});
	f.process_events();
	for (unit of tile(point).get_units()) { if (unit.def == 'ProbeTeam') { return unit.id + 0; } }
	throw Error('Probe not spawned');
};
let unit_id = spawn_probe(rival_case ? sites.hive_home : sites.probe_adjacent);
const tech = rival_case ? 6 : 43;
f.with_write(() => {
	game.technologies.set(6,[(0 - 1),(0 - 1)],2,[0,0,0,0]);
	game.technologies.set(43,[(0 - 1),(0 - 1)],4,[0,0,0,0]);
});
const operations = #include('../default/game/probe_operations');
const send = (action) => {
	const args = {action:action,unit_id:unit_id + 0,base_id:victim.id + 0,turn:game.get_turn() + 0};
	const event = {caller:0,data:args}; event.game = game;
	const error = operations.validate(event);
	if (#is_defined(error)) { throw Error(action + ': ' + error); }
	game.event('probe_operations',args); f.process_events();
};
const popup = #include('../default/ui/parts/game/popup/probe_operations');
let shown = false; let respond = null; let controls = [];
const element = {listen:(sender,name,fn) => { sender.on(name,fn); }};
const body = {
	clear:() => { controls = []; }, text:(data) => {},
	button:(properties) => {
		const button = {}; button.name = properties.text + '';
		button.on = (name,fn) => { button.click = fn; };
		controls :+ button; return button;
	},
};
const pp = {create:(title,w,h,make) => {
	make(body,(answer) => { shown = false; popup.on_hide(); respond(answer); });
	return {el:element,header_text:{}};
}}; pp.game = game;
const window = popup.init(pp);
const manager = {popups:{probe_operations:{el:element}},is_shown:() => { return shown; },
	set:(id,state) => { popup.set(state); },show:(id,complete) => { shown = true; respond = complete; popup.on_show(); }};
popup.attach(pp,manager);
const acknowledge = () => {
	test.assert(shown,'probe report mounted'); window.on_keydown({code:'ENTER',modifiers:{}}); f.process_events();
};
for (action of actions) {
	switch (action.kind) {
		case 'replay-probe-encounter-to-mission-menu': { send('begin'); break; }
		case 'select-research-mission': {
			for (button of controls) { if (button.name == 'Procure Research Data') { button.click(); } }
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
		test.assert(shown == (stage != 'map') && (!shown || popup.stage == stage), action.id + ' mounted popup');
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
