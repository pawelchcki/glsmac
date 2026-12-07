const f = test.natural_startup_fixture(40,80,'flat-arid');
const game = f.game;
const sources = #include('./_natural_first_city_sources_fixture')({text_profile:''});
#include('./_natural_startup_mechanics')(f,sources);
const factions = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
f.initialize_declared_players(factions,'Citizen'); f.configure_declared_world();
const players = game.get_players(); const none = 0 - 1;
const starting = [6,43,2,1,5,4,0]; const capitals = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
const known = suite == 'ai-hive-gift-pact' || suite == 'ai-hive-joint-attack';
let scout_id = 0;
for (p of players) {
const home = capitals[p.id];
	const tile = game.tm.get_tile(home[0],home[1]);
	game.event('spawn_base',{owner:p,tile:tile,facilities:['HEADQUARTERS']});
	const point = known || p.id > 1 ? home : (p.id == 0 ? [19,69] : [19,71]);
	const site = game.tm.get_tile(point[0],point[1]);
	game.event('spawn_unit',{owner:p,tile:site,type:'ScoutPatrol',morale:1,health:1.0}); f.process_events();
	if (p.id == 0) { const units = site.get_units(); scout_id = units[0].id + 0; }
}
const initial = [11,10,10,110,10,10,10];
f.with_write(() => {
	for (p of players) {
		const tech = starting[p.id]; game.technologies.set(tech,[none,none],0,[0,0,0,0]);
		p.initialize_energy(initial[p.id]);
	}
});
for (p of players) { f.set_declared_research(p.id,[starting[p.id] + 0],none,0); }
game.set('technology_rules',[{id:6,name:'Centauri Ecology'},{id:43,name:'Doctrine: Loyalty'}]);
const contact = #include('../default/game/event/contact_research');
const screen = #include('../default/ui/parts/game/popup/research_channel');
const el = {listen:(sender,name,fn) => { sender.on(name,fn); }};
const body = {
	clear:() => {}, text:(data) => {},
	button:(properties) => { return {on:(event,fn) => {}}; },
};
let shown = false;
const pp = {modules:{},create:(title,w,h,make) => {
	make(body,(result) => { shown = false; screen.on_hide(); }); return {el:el,header_text:{}};
}}; pp.game = game;
const window = screen.init(pp);
const manager = {popups:{research_channel:{el:el}},is_shown:() => { return shown; },show:(id) => { shown = true; screen.on_show(); }};
screen.attach(pp,manager);
const press = (key) => { test.assert(shown,'channel should be mounted'); window.on_keydown({code:key,modifiers:{}}); };
const choose = (index) => {
	test.assert(index >= 0 && index < #sizeof(screen.actions),'valid row');
	while (screen.selected < index) { press('DOWN'); }
	while (screen.selected > index) { press('UP'); }
};
const confirm = () => { press('ENTER'); f.process_events(); test.assert(screen.phase != 'failed','accepted channel action'); };
const word = (from,to,next) => { game.set_relationship(from,to,game.get_relationship(from,to),next); };
if (known) { f.with_write(() => { word(0,1,8); word(1,0,8); }); }
for (action of actions) {
switch (action.command) {
		case 'hold': { break; }
		case 'incoming': { screen.open(1,scout_id,true); break; }
		case 'vendetta': {
			screen.open(1,scout_id,true); f.with_write(() => { word(0,1,16); word(1,0,16); }); break;
		}
		case 'barter': {
			screen.open(1,scout_id,true); confirm(); confirm(); break;
		}
		case 'treaty': {
			// Shared prefix is the independently recorded opening with declared Commlink.
			game.event('contact_research',{action:'treaty',peer:1,turn:1,expected:8});
			f.process_events(); screen.open(1,scout_id,false); break;
		}
		case 'third_party': {
			f.with_write(() => { for (r of third_party) { word(r.from - 1,r.to - 1,r.initial_status); } }); break;
		}
		case 'focus': { choose(action.index); break; }
		case 'confirm': { confirm(); break; }
		case 'close': { choose(0); confirm(); break; }
		case 'commlink': { test.assert(game.get_contacts() == [1], 'contact available on returned map'); break; }
		default: { throw Error('Unhandled contact action ' + action.command); }
	}
	for (ref of checkpoints) {
		if (ref.id != action.id) { continue; }
const phase = shown ? screen.phase : 'map';
		test.assert(phase == ref.phase, action.id + ' ' + phase);
		if (#sizeof(ref.list) > 0) {
			test.assert([#sizeof(screen.actions),screen.selected] == ref.list,action.id + ' list ' + #to_string(#sizeof(screen.actions)) + '/' + #to_string(screen.selected));
		}
		for (p of players) {
			const actual = [];
			for (peer of players) { if (p.id != peer.id) { actual :+ game.get_relationship(p.id,peer.id); } }
			test.assert(actual == ref.words[p.id],action.id + ' diplomacy ' + #to_string(p.id));
			test.assert(p.get_energy_state().credits == ref.energy[p.id],action.id + ' treasury');
			const owned = []; for (let id = 0; id < 89; id++) { if (game.technologies.has_tech(id,p.id+1)) { owned :+ id + 0; } }
			test.assert(owned == ref.tech[p.id],action.id + ' research ownership');
			test.assert(game.get_research_state(p.id).target_id == ref.targets[p.id] && game.get_research_science(p.id).accumulated == ref.science[p.id],action.id + ' research progress');
			if (#sizeof(ref.tiles) > 0) { test.assert(game.get_known_tiles(p.id,true) == ref.tiles[p.id],action.id + ' tile knowledge ' + #to_string(p.id)); }
		}
		let count = game.get('joint_attack_counter_1_2'); if (!#is_defined(count)) { count = 0; }
		test.assert(count == ref.counter,action.id + ' joint attack counter');
		#print('CONTACT_CHECKPOINT ' + action.id);
	}
}
