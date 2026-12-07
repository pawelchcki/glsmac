const source = #include('../../../game/research_dialog');
const science = #include('../../../game/research');
const categories = ['EXPLORE', 'DISCOVER', 'BUILD', 'CONQUER'];
return {
	init: (p) => {
		const state = {alive: true, active: true, definition: null, laboratory: {}};
		const owner = #is_defined(p.modules.popup.owner) ? p.modules.popup.owner : p.modules.popup.popups.research.el;
		owner.on('remove', () => { state.alive = false; });
		owner.listen(p.game, 'turn_status', (e) => { state.active = e.status == 'active' || e.status == 'turn_complete'; });
		const can_open = () => {
			if (!state.alive || !state.active || p.modules.popup.is_shown() || #typeof(p.game.get_research_state) != 'Callable') { return false; }
			const player = p.game.get_player();
			if (!p.game.is_started() || p.game.get_turn() < 1 || p.game.is_turn_complete(player.id)) { return false; }
			if (#typeof(p.game.get_opening_state) == 'Callable') {
				const phase = p.game.get_opening_state().phase; if (phase != 'none' && phase != 'map') { return false; }
			}
			return true;
		};
		this.open_datalinks = (initial, return_to_laboratory) => {
			if (!can_open()) { return false; }
			const library = #include('../../../game/datalinks').load(p.glsmac, p.game);
			const input = {initial: #is_defined(initial) ? initial : null}; input.library = library;
			p.modules.popup.set('datalinks', input);
			p.modules.popup.show('datalinks', (result) => { if (return_to_laboratory == true) { this.open_laboratories(); } });
			return true;
		};
		this.open_laboratories = (from_icon) => {
			if (!can_open() || #typeof(p.game.get_research_science) != 'Callable') { return false; }
			const player = p.game.get_player(); const research = p.game.get_research_state(player.id);
			const definitions = p.game.get('technology_rules'); const technologies = []; const bases = [];
			let diagram = research.target_id;
			let target = '';
			const totals = [0,0,0,0]; const known = [0,0,0,0];
			if (#is_defined(definitions)) {
				for (entry of definitions) {
					const category = p.game.technologies.category(entry.id);
					if (category >= 0 && category < 4) { totals[category] = totals[category] + 1; }
					if (p.game.technologies.has_tech(entry.id, player.id + 1)) {
						if (category >= 0 && category < 4) { known[category] = known[category] + 1; }
						if (diagram < 0 || (from_icon == true && #sizeof(technologies) == 0)) { diagram = entry.id + 0; }
						technologies :+ (entry.name + '');
					}
				}
			}
			if (from_icon != true && #is_defined(definitions)) {
				for (entry of definitions) { if (entry.name == 'Biogenetics') { diagram = entry.id + 0; } }
			}
			const owner_key = #to_string(player.id);
			const previous = state.laboratory[owner_key];
			if (from_icon == true && #is_defined(previous) && #is_defined(definitions) && #is_defined(definitions[previous.diagram])) { diagram = previous.diagram; }
			if (diagram < 0) { diagram = 0; }
			if (#is_defined(definitions) && research.target_id >= 0 && #is_defined(definitions[research.target_id])) { target = definitions[research.target_id].name + ''; }
			let total = 0;
			for (base of p.game.get_bm().get_bases()) {
				if (base.get_owner().id == player.id) {
					const labs = science.base_income(base); total += labs;
					bases :+ (base.name + '   +' + #to_string(labs) + ' (' + #to_string(labs) + ')/year');
				}
			}
			const data = {target: target, accumulated: p.game.get_research_science(player.id).accumulated, per_turn: total};
			data.progress = [];
			for (let i = 0; i < 4; i++) { data.progress :+ (totals[i] == 0 ? 0 : (100 * known[i] + totals[i] / 2) / totals[i]); }
			data.technologies = technologies; data.bases = bases; data.diagram = diagram; data.rules = definitions;
			state.laboratory[owner_key] = data;
			data.definition = source.load_laboratories(p.glsmac);
			data.cost = #include('../../../game/research_policy').cost(p.game, player, research.target_id);
			p.modules.popup.set('laboratories', data); p.modules.popup.show('laboratories', (result) => {
				if (result == 'datalinks') { this.open_datalinks(140000 + data.diagram, true); }
				if (result == 'score' && #is_defined(p.modules.score)) { p.modules.score.open(); }
			}); return true;
		};
		this.open = (after, confirming) => {
			if (!can_open()) { return false; }
			const player = p.game.get_player();
			if (state.definition == null) { state.definition = source.load(p.glsmac); }
			const blind = p.game.get_settings().global.rules.get_blind_research(); const choices = [];
			if (!blind) {
				const definitions = p.game.get('technology_rules');
				if (!#is_defined(definitions)) { return false; }
				for (let category = 0; category < 4; category++) {
					for (entry of definitions) {
						if (p.game.technologies.category(entry.id) == category && p.game.technologies.available(entry.id, player.id + 1, true)) {
							const root = entry.prerequisites == [(0 - 1), (0 - 1)];
							choices :+ {id: entry.id + 0, name: entry.name + '', category: categories[category] + (root ? ' 1' : '')};
						}
					}
				}
			}
			const data = {caller: player.id + 0, blind: blind}; data.definition = state.definition; data.choices = choices; data.confirming = confirming == true;
			p.modules.popup.set('research', data); p.modules.popup.show('research', (result) => {
				if (#typeof(after) == 'Callable') { after(); }
			}); return true;
		};
		const choose = this.open;
		const resume = #include('./research_report')(p, owner, can_open, choose);
		this.open = () => {
			if (#typeof(resume) == 'Callable' && p.game.is_started() && p.game.get_research_report(p.game.get_player().id).stage != 0) {
				resume(); return true;
			}
			return choose();
		};
		#include('./shortcuts')(p, owner, (e) => {
			if (e.code == 'R' && e.modifiers == {shift: true}) { return this.open(); }
			if (e.code == 'F2' && e.modifiers == {}) { return this.open_laboratories(); }
			return false;
		});
	},
};
