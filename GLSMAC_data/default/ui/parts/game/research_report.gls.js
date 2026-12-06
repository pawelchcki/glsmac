// Display the local player's committed report stage. The same reader resumes
// a saved award, or retries once another modal gives back the map.
return (p, owner, can_open, choose) => {
	const game = p.game; const manager = p.modules.popup;
	if (#typeof(game.get_research_report) != 'Callable') { return; }
	let alive = true; let waiting = false; let timer = null;
	const advance = (report,destination) => {
		if (waiting || !alive) { return; }
		waiting = true;
		game.event('advance_research_report',{technology_id:report.technology_id + 0,stage:report.stage + 0,destination:destination});
	};
	const pump = () => {
		if (!alive || !game.is_started() || game.get_turn() < 1) { return false; }
		const player = game.get_player(); const report = game.get_research_report(player.id);
		if (report.stage == 0) { return false; }
		if (waiting || !can_open()) { return true; }
		const definitions = game.get('technology_rules'); const technology = report.technology_id;
		if (!#is_defined(definitions) || !#is_defined(definitions[technology])) { return true; }
		const name = definitions[technology].name + '';
		if (report.stage == 1) {
			const card = {name:name,successors:[]};
			for (entry of definitions) {
				if (entry.prerequisites[0] == technology || entry.prerequisites[1] == technology) { card.successors :+ (entry.name + ''); }
			}
			manager.set('research_breakthrough',card);
			if (#is_defined(p.modules.research_voice)) { p.modules.research_voice.announce(name,card.successors); }
			manager.show('research_breakthrough',(result) => { advance(report,2); });
		} else if (report.stage == 2) {
			const selection = () => { waiting = false; choose(() => { advance(report,3); },true); };
			if (#is_defined(p.modules.workshop) && #is_defined(p.modules.workshop.review_proposal) &&
				p.modules.workshop.review_proposal(selection)) { waiting = true; }
			else { selection(); }
		} else {
			if (#is_defined(p.modules.research_voice)) { p.modules.research_voice.stop(); }
			manager.set('research_monument',{name:name,faction:player.get_faction().identity[3] + '',gallery:report.stage == 4});
			manager.show('research_monument',(result) => { advance(report,report.stage == 3 && result == 'back' ? 4 : 0); });
		}
		return true;
	};
	const wake = () => {
		if (pump() && timer == null) {
			timer = owner.timer(150,() => { if (pump()) { return true; } timer = null; return false; });
		}
	};
	owner.listen(game,'research_breakthrough',(e) => { wake(); });
	owner.listen(game,'turn_status',(e) => { wake(); });
	owner.listen(game,'event_result',(e) => {
		if (e.name == 'advance_research_report' && e.caller == game.get_player().id) { waiting = false; wake(); }
	});
	owner.on('remove',() => { alive = false; if (timer != null) { timer.stop(); timer = null; } });
	wake(); return wake;
};
