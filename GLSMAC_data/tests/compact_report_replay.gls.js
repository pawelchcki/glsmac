const behavior = #include('./_behavior');
const emit = (route,point,data) => { #print('EDITOR_COMPACT ' + #json_text_exact([route,point,data])); };
const control = (view,label) => {
	for (node of view.nodes) { if (node.kind == 'button' && !node.removed && #typeof(node.text) == 'String' && #uppercase(node.text) == #uppercase(label)) { return node; } }
	throw Error('Missing button: ' + label);
};
behavior.scenario('Base Operations preserves Garrison when switching between Best Bases and Governor',() => {
	const f = #include('./_base_operations_fixture')(); f.view.ui.get_width = () => { return 800; }; f.view.ui.get_height = () => { return 600; };
	f.open_menu(); const before = f.snapshot();
	for (step of [['base-production',0],['base-citizens',1],['base-garrison',2],['base-best','Best Bases'],['base-governor','Governor'],['base-production-return',0]]) {
		if (#typeof(step[1]) == 'Int') { f.report.tabs[step[1]].emit('click',{}); }
		else { control(f.view,step[1]).emit('click',{}); }
		let tab = ''; for (b of f.report.tabs) { if (b.active) { tab = b.text; } }
		const data = {tab:tab,lower_tab:f.controller.session.best ? 'best-bases' : 'governor'};
		if (f.controller.session.best) { const cities = []; for (city of f.controller.best_bases()) { cities :+ #uppercase(city.city); } data.cities = cities; }
		emit('reports',step[0],data);
	}
	test.assert(f.snapshot() == before); f.view.root.remove();
});

behavior.scenario('Laboratory diagram survives report switches and contextual Datalinks Back and Exit',() => {
	const f = #include('./_research_ui_fixture')(false,false,true);
	f.view.ui.get_width = () => { return 800; }; f.view.ui.get_height = () => { return 600; };
	const rules = f.game.get('technology_rules'); rules[0].name = 'Biogenetics'; rules[49].name = 'Gene Splicing';
	rules[0].prerequisites = [(0-1),(0-1)]; rules[49].prerequisites = [0,(0-1)];
	f.game.set('technology_rules',rules);
	f.key('F2');
	const lab = f.popup.popup_defs.laboratories;
	const read_lab = (point) => {
		const id = lab.input.diagram; emit('reports',point,{card:#uppercase(rules[id].name),tab:control(f.view,'Bases').active ? 'bases' : 'technology'});
	};
	read_lab('lab'); control(f.view,'Bases').emit('click',{}); read_lab('lab-bases'); control(f.view,'Technology').emit('click',{}); read_lab('lab-tech');
	lab.ok.emit('click',{}); test.assert(f.controller.open_laboratories(true)); read_lab('lab-after-base');
	control(f.view,'Bases').emit('click',{}); read_lab('lab-bases-for-datalinks');
	lab.datalinks.emit('click',{}); const library = f.popup.popup_defs.datalinks;
	const read_article = (point) => { emit('reports',point,{category:library.view.category,history:#clone(library.view.history),article:library.view.article % 10000}); };
	read_article('biogenetics-in-datalinks');
	for (node of library.body.children) { if (node.kind == 'button' && node.text == 'Gene Splicing' && node.width == 150) { node.emit('click',{}); break; } }
	read_article('gene-splicing'); control(f.view,'Back').emit('click',{}); read_article('back-to-biogenetics');
	control(f.view,'Exit').emit('click',{}); read_lab('exit-to-lab'); lab.ok.emit('click',{}); test.assert(!f.popup.is_shown());
	f.view.root.remove();
});
