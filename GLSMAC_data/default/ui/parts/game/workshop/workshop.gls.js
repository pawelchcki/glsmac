const editor = #include('editor');
return {
	init: (p) => {
		const owner = p.modules.menu.menus.left_menu.el;
		const state = {alive: true, session: null, tour: true, filename: ''};
		owner.on('remove', () => { state.alive = false; if (state.session != null) { state.session.close(); } });
		const ready = () => {
			if (!state.alive || state.session != null || p.modules.popup.is_shown() || !p.game.is_started() ||
				p.game.get_turn() < 1 || p.game.is_turn_complete(p.game.get_player().id)) { return false; }
			if (#typeof(p.game.get_opening_state) == 'Callable') {
				const phase = p.game.get_opening_state().phase; if (phase != 'map' && phase != 'none') { return false; }
			}
			return true;
		};
		const open = (choice, defer_reopen) => {
			let active = true;
			const register = (action) => {
				if (#is_defined(p.modules.widget_registry)) { p.modules.widget_registry.update({action:action,target:'workshop'}); }
			};
			const s = editor(p, () => { return active && state.alive; }, () => { active = false; state.session = null; register('close'); }, choice, defer_reopen);
			register('open');
			state.session = s; p.modules.menu.close_all();
			return s;
		};
		this.open = () => {
			if (!ready()) { return false; }
			const s = open();
			if (state.tour && (!#is_defined(p.modules.preferences) || p.modules.preferences.enabled('TUTORIAL MESSAGES.'))) {
				state.tour = false;
				s.dialogs.tour();
			}
			return true;
		};
		this.save = (restart) => {
			if (!ready() || #typeof(p.game.save_game) != 'Callable') { return false; }
			p.modules.menu.close_all();
			const iron = #include('../../../../game/custom_rules').enabled(p.game,'iron_man');
			const reopen = (name) => { p.glsmac.load_game(name); };
			state.session = #include('../save_game')(p, state.filename, (saved) => {
				state.session = null; if (saved != null) {
					state.filename = saved;
					if (iron) { p.glsmac.reset(); } else if (restart == true) { reopen(saved); }
				}
			},(iron || restart == true) ? null : reopen);
			return true;
		};
		this.load = () => {
			if (!ready() || #typeof(p.glsmac.load_game) != 'Callable') { return false; }
			p.modules.menu.close_all();
			state.session = #include('../load_game')(p.glsmac, state.filename,(name) => { state.session = null; state.filename = name; });
			return true;
		};
		this.preferences = () => {
			if (#is_defined(p.modules.preferences)) { return ready() && p.modules.preferences.open('game'); }
			if (!ready()) { return false; }
			p.modules.menu.close_all();
			state.session = #include('preferences')(p, () => { state.session = null; });
			return true;
		};
		owner.listen(p.game, 'workshop_built', (e) => {
			if (!state.alive || e.player_id != p.game.get_player().id) { return; }
			p.process_message(e.base_name + ' builds ' + e.name + '.');
			const unit = p.game.get_um().get_unit(e.unit_id);
			if (unit != null && unit.owner == e.player_id) { p.game.select_unit(unit); }
			if (e.first_prototype && state.session == null) {
				state.session = #include('milestone')(p, e, () => { state.session = null; });
			}
		});
		this.upgrade = () => {
			if (!ready()) { return false; }
			const id = p.modules.menu.selected_unit_id; if (id == null) { return false; }
			const unit = p.game.get_um().get_unit(id);
			if (unit == null || unit.owner != p.game.get_player().id) { return false; }
			for (choice of p.game.get_player().get_production_choices()) {
				if (choice.type == 'unit' && choice.unit_id == unit.def) {
					const s = open(choice.id, true);
					const source = s.existing();
					if (source == null) { s.close(); return false; }
					s.surface.hide();
					s.upgrade(id, true); return true;
				}
			}
			return false;
		};
		this.handle_key = (e) => {
			if (e.code == 'P' && e.modifiers == {ctrl: true}) { return this.preferences(); }
			if (e.code == 'L' && e.modifiers == {ctrl: true}) { return this.load(); }
			if (e.code == 'S' && e.modifiers == {ctrl: true}) { return this.save(); }
			if (e.code == 'U' && e.modifiers == {}) { return this.open(); }
			if (e.code == 'U' && e.modifiers == {ctrl: true}) { return this.upgrade(); }
			return false;
		};
		let pending_slots = [];
		const review = (slots, after, technology) => {
			const s = open(null, true); s.surface.hide();
			const choose_research = () => { s.close(); after(); };
			const proposal = () => {
				if (#sizeof(slots) == 0) { choose_research(); return; }
				s.dialogs.confirm('OPERATIONS DIRECTOR', ['Review the newly designed units?'], 'Yes.', () => {
					let index = 0; s.surface.show(); s.select(slots[index], true); s.reopen();
					s.finish = () => {
						index++;
						if (index == #sizeof(slots)) { choose_research(); } else { s.select(slots[index], true); }
					};
				}, choose_research, 'No.');
			};
			if (#typeof(technology) == 'String' && technology != '') {
				s.dialogs.notice('RESEARCH BREAKTHROUGH', [technology], proposal);
			} else { proposal(); }
		};
		this.review_proposal = (after) => {
			if (#sizeof(pending_slots) == 0) { return false; }
			const slots = pending_slots; pending_slots = [];
			review(slots, after, ''); return true;
		};
		owner.listen(p.game, 'workshop_proposal', (e) => {
			if (!state.alive || p.game.get_player().id != e.player_id) { return; }
			if (#is_defined(p.game.get_research_report) && p.game.get_research_report(e.player_id).stage != 0) {
				pending_slots = #clone(e.slots);
			} else if (state.session == null) {
				review(#clone(e.slots), () => { p.modules.research.open(); }, e.technology);
			}
		});
	},
};
