const boundary = #include('./_ui_mocks');
const game = boundary.events();
const people = [];
for (let i = 0; i < 3; i++) {
	const faction = {id:'Faction ' + #to_string(i),name:'Faction ' + #to_string(i),identity:['','','','','Governor']};
	people :+ {id:i + 0,name:'Leader',get_faction:() => { return faction; },
		get_social_state:() => { return {models:[0,0,0,0]}; },get_energy_state:() => { return {credits:300}; }};
}
game.get_player = (id) => { if (!#is_defined(id)) { return people[0]; } return people[id]; };
game.get_players = () => { return people; };
game.get_relationship = (a,b) => { return 24; };
const catalog = [];
for (let t = 0; t < 40; t++) { catalog :+ {id:t + 0,name:'Technology ' + #to_string(t)}; }
game.get = (name) => { return catalog; };
game.technologies = {has_tech:(tech, faction) => { return faction == 2 ? tech < 35 : tech < 25; }};
const cities = [];
for (let c = 0; c < 5; c++) { cities :+ {name:'City ' + #to_string(c),get_size:() => { return 1; },
	get_owner:() => { return people[1]; },get_tile:() => { return {x:0,y:0}; }}; }
game.get_bm = () => { return {get_bases:() => { return cities; }}; };
const view = boundary.display(); view.ui.get_width = () => { return 1024; }; view.ui.get_height = () => { return 768; };
const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}}}; p.game = game; p.root = view.root; p.ui = view.ui;
const manager = #include('../default/ui/parts/game/popup/popup');
manager.available_popups = ['intelligence']; manager.no_sliding = true; manager.init(p);
const page = p.modules.intelligence; let closed = false;
page.open(1,() => { closed = true; });
const list = (side) => {
	for (child of page.body.children) { if (child.kind == 'panel' && child.left == (side == 0 ? 12 : 787)) { return child; } }
	throw Error('Missing intelligence list');
};
for (step of steps) {
	if (step.action == 'base' || step.action == 'tech') { list(step.action == 'base' ? 1 : 0).children[step.row].emit('click',{}); }
	if (step.action == 'wheel') {
		for (let j = 0; j < step.count; j++) { list(0).emit('mousescroll',{scroll_y:step.delta}); }
	}
	if (step.action == 'key') { manager.popup.el.emit('keydown',{code:step.key,modifiers:{}}); }
	if (step.action == 'close') {
		manager.popup.el.emit('keydown',{code:'ESCAPE',modifiers:{}});
		test.assert(closed && !manager.is_shown()); continue;
	}
	test.assert(page.offset[0] == step.first,step.id);
	test.assert(#sizeof(list(0).children) == step.count_visible);
	test.assert(page.selected[0] == step.technology && page.selected[1] == step.base);
	let highlighted = [];
	for (let j = 0; j < #sizeof(list(0).children); j++) {
		if (#is_defined(list(0).children[j].border)) { highlighted :+ j + 0; }
	}
	test.assert(highlighted == step.highlight,step.id);
}
