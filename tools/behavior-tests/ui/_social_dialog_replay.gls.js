// Inputs declare the funded opening profile and user controls. The mounted
// popup and native player own all draft, ledger and allocation transitions.
const f = test.natural_startup_fixture(16, 16, 'flat-arid');
const game = f.game;
const sources = #include('./_natural_first_city_sources_fixture')({text_profile: ''});
const roster = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
#include('./_natural_startup_mechanics')(f, sources);
f.initialize_declared_players(roster, 'Citizen'); f.configure_declared_world();
game.set('technology_rules', [{id:43, name:'Doctrine: Loyalty'}, {id:6, name:'Centauri Ecology'}]);
f.with_write(() => {
	game.technologies.set(loyalty ? 43 : 6, [(0 - 1),(0 - 1)], 2, [0,0,0,0]);
	for (p of game.get_players()) {
		p.initialize_energy(10 + p.get_faction().economy_bonuses.starting_energy + (p.id == 0 ? funding + 1 : 0));
	}
});
const view = #include('./_ui_mocks').display();
view.ui.get_width = () => { return 1024; };
const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}}};
p.root = view.root; p.ui = view.ui; p.game = game;
const manager = #include('../default/ui/parts/game/popup/popup');
manager.available_popups = ['social_engineering']; manager.no_sliding = true;
p.modules.popup = manager; manager.init(p);
const panel = manager.popup_defs.social_engineering;
// This route starts with the introductory tour already dismissed.
panel.sessions['0'] = {seen:true, locks:[false,false,false]};
const rect = (node) => { return [node.left,node.top,node.left+node.width,node.top+node.height]; };
for (action of actions) {
	if (action == 'open') { test.assert(view.root.emit('keydown',{code:'E',modifiers:{}})); }
	else if (action != 'initial') {
		let hit = null;
		for (node of panel.body.children) {
			if (node.kind == 'button') {
				const match = #typeof(action) == 'Array'
					? (node.left <= action[0] && action[0] < node.left + node.width && node.top <= action[1] && action[1] < node.top + node.height)
					: node.id == action;
				if (match) { test.assert(hit == null); hit = node; }
			}
		}
		if (hit != null) { hit.emit('click',{}); f.process_events(); }
		else { test.assert(action == 'social-model-0-1' && !loyalty, 'unhandled input'); }
	}
	const sample = {turn:game.get_turn(),factions:[],allocations:[],locks:panel.sessions['0'].locks,
		screen:manager.is_shown() ? 'social-engineering' : 'map', draft:null, politics_labels:null,
		controls:{},labels:{},captions:[],tracks:[],fills:[],selected:[]};
	for (player of game.get_players()) {
		const s = player.get_social_state();
		sample.factions :+ [s.models,s.pending_models,s.ratings,s.pending_ratings,s.upheaval_cost_paid,player.get_energy_state().credits];
		sample.allocations :+ s.allocation;
	}
	if (manager.is_shown()) {
		sample.politics_labels = [null,null,null,null];
		sample.draft = [panel.draft.models,game.get_player().preview_social_models(panel.draft.models).ratings];
		for (node of panel.body.children) {
			if (node.kind == 'button') {
				sample.controls[node.id] = rect(node); sample.labels[node.id] = node.text + '';
				if (#typeof(node.border) == 'String') { sample.selected :+ (node.id + ''); }
				for (let i=0; i<4; i++) {
					if (node.id == 'social-model-0-' + #to_string(i)) { sample.politics_labels[i] = node.text + ''; }
				}
			}
			if (node.kind == 'text') { sample.captions :+ (node.text + ''); }
			if (node.kind == 'panel' && node.top == 739) { sample.tracks :+ rect(node); }
			if (node.kind == 'surface') { sample.fills :+ rect(node); }
		}
	}
	#print('SOCIAL_SAMPLE|' + #json_text_exact(sample));
}
view.root.remove();
f.retire();
