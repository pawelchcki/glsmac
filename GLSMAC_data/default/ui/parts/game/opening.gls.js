const source = #include('../../../game/opening_dialog');
return {
	visible_phase: null, frame: null, background: null, caption_node: null, input: null,
	confirm: null, dismiss: null, tour_control: null, guided: null, paragraph_nodes: [], phase: null, pending: false, p: null,
	landing: null, phase_session: null,
	close: () => {
		if (this.guided != null && this.guided.active) { this.guided.stop(); }
		if (this.landing != null) { this.landing.cancel(); this.landing = null; }
		if (this.frame != null) { this.frame.remove(); this.frame = null; }
		if (this.background != null) { this.background.remove(); this.background = null; }
		this.caption_node = null; this.input = null; this.confirm = null; this.dismiss = null; this.tour_control = null;
		this.paragraph_nodes = [];
	},
	base: (id) => {
		for (base of this.p.game.get_bm().get_bases()) { if (base.id == id) { return base; } }
		return null;
	},
	submit: (action, session, phase) => {
		if (this.pending) { return true; }
		const state = this.p.game.get_opening_state();
		if (state.session != session || state.phase != phase || this.frame == null) { return true; }
		const base = this.base(state.base_id); if (base == null) { return true; }
		const data = {session: state.session, action: action, base_id: 0, previous_name: '', name: ''};
		if (action == 'name') { data.base_id = base.id; data.previous_name = base.name + ''; data.name = this.input.value + ''; }
		const error = this.p.game.validate_opening(this.p.game.get_player().id, data.session, action, data.base_id, data.previous_name, data.name);
		if (#is_defined(error)) { this.error.text = error; return true; }
		this.pending = true; this.p.game.event('opening_command', data); return true;
	},
	paragraphs: (paragraphs, top, width, frame) => {
		const target = #is_defined(frame) ? frame : this.frame;
		let y = top; const nodes = [];
		for (paragraph of paragraphs) {
			let line = ''; let node = target.text({class: 'popup-text', left: 20, top: y, font: 'arialnb.ttf:18', text: ''});
			const paragraph_owner = node;
			if (#is_defined(node.presentation_role)) { node.presentation_role('paragraph', 'opening.paragraphs'); node.presentation_text(paragraph); }
			nodes :+ node;
			for (word of #split(paragraph, ' ')) {
				const candidate = line == '' ? word : line + ' ' + word;
				node.text = candidate;
				if (node.get_width() > width && line != '') { node.text = line; y += 22; node = target.text({class: 'popup-text', left: 20, top: y, font: 'arialnb.ttf:18', text: word}); nodes :+ node; if (#is_defined(paragraph_owner.presentation_part)) { paragraph_owner.presentation_part(node, 'layout-fragment'); } line = word; }
				else { line = candidate; }
			}
			y += 36;
		}
		return nodes;
	},
	show: (state) => {
		const p = this.p; const base = this.base(state.base_id); if (base == null) { return; }
		const definitions = source.load(p.glsmac, p.game, base);
		const phase = state.phase; const session = state.session;
		const classic = #is_defined(p.glsmac.config) && p.glsmac.config['ui-edition'] == 'classic';
		const layout = #js_call('ui/world-layout','openingLayout',{phase:phase,width:p.ui.get_width(),height:p.ui.get_height()});
		const width = classic ? layout.window.width : 700; const height = classic ? layout.window.height : (phase == 'first-base-name' ? 180 : 390);
		if (phase == 'planetfall') { this.background = p.root.surface({id: 'opening-backdrop', left: 0, right: 0, top: 0, bottom: 0, zindex: 0.98, background: 'xopeninga.pcx:stretch()'}); }
		this.frame = p.root.window({id: 'opening-' + phase, class: 'default-panel', align: 'center', width: width, height: height, header_height: 0, zindex: 0.99, blocker: 'transparent'});
		if (classic) { this.frame.align = 'top left'; this.frame.left = layout.window.left; this.frame.top = layout.window.top; }
		if (#is_defined(this.frame.presentation_role)) { this.frame.presentation_role('dialog', 'opening.' + phase); }
		this.error = this.frame.text({class: 'popup-text', left: 20, top: height - 75, text: ''});
		const definition = phase == 'planetfall' ? definitions.planetfall : (phase == 'first-base-name' ? definitions.name : definitions.tour);
		if (definition.caption != null) { this.caption_node = this.frame.text({class: 'popup-text', align: 'top center', top: classic ? 7 : 15, text: #uppercase(definition.caption)}); }
		if (phase == 'first-base-name') {
			this.frame.text({class: 'popup-text', left: classic ? layout.textLeft : 20, top: classic ? layout.textTop : 62, text: definitions.name.paragraphs[0]});
			this.input = this.frame.input({class: 'popup-input', left: classic ? 62 : 100, top: classic ? 39 : 55, width: classic ? 425 : 575, height: classic ? 20 : 26, max_length: 24, value: base.name + ''});
			this.input.on('input', () => { return this.submit('name', session, phase); });
		} else { this.paragraph_nodes = this.paragraphs(definition.paragraphs, classic ? layout.textTop : (phase == 'planetfall' ? 55 : 20), width - (classic ? 22 : 45)); }
		const button_width = classic ? layout.ok.width : (phase == 'tour' ? 310 : 660);
		const button_left = classic ? layout.ok.left : (phase == 'tour' ? 370 : 20);
		const button_top = classic ? layout.ok.top : height - 42;
		const button = this.frame.button({class: 'popup-button', text: phase == 'tour' ? definitions.close : definitions.ok, left: button_left, top: button_top, width: button_width, height: classic ? 20 : 26});
		const action = phase == 'planetfall' ? 'planetfall' : (phase == 'first-base-name' ? 'name' : 'dismiss');
		button.on('click', () => { return this.submit(action, session, phase); });
		const origin_x = classic ? layout.window.left : (p.ui.get_width() - width) / 2;
		const x = origin_x + button_left + button_width / 2;
		const y = (classic ? layout.window.top : (p.ui.get_height() - height) / 2) + button_top + (classic ? 10 : 13);
		if (phase == 'tour') { this.dismiss = button; this.dismiss_x = x; this.dismiss_y = y; }
		else { this.confirm = button; this.confirm_x = x; this.confirm_y = y; }
		if (phase == 'tour') {
			this.tour_control = this.frame.button({class: 'popup-button', text: definitions.tour.button, left: classic ? layout.tour.left : 20, top: button_top, width: classic ? layout.tour.width : 310, height: classic ? 20 : 26});
			this.tour_x = origin_x + (classic ? layout.tour.left + layout.tour.width / 2 : 175); this.tour_y = y;
			this.tour_control.on('click', () => {
				const current = p.game.get_opening_state();
				if (!this.pending && this.frame != null && current.phase == 'tour' && current.session == session) { return this.guided.start(p, this, session, base); }
				return true;
			});
		}
		this.frame.on('keydown', (e) => { if (e.modifiers == {} && e.code == 'ENTER' && phase != 'tour') { this.submit(action, session, phase); } return true; });
		this.visible_phase = phase;
	},
	refresh: () => {
		const state = this.p.game.get_opening_state();
		if (state.phase == 'preparing' || state.phase == 'starting') { return true; }
		if (state.phase == 'failed') { this.close(); this.visible_phase = null; this.p.glsmac.reset(); return false; }
		if (state.phase == this.phase && state.session == this.phase_session) { return true; }
		const land = this.phase == 'planetfall' && state.phase == 'first-base-name' && state.session == this.phase_session;
		this.close(); this.pending = false; this.phase = state.phase; this.phase_session = state.session;
		if (land) {
			this.visible_phase = 'landing';
			this.landing = #include('pod_landing')(this.p, state, () => {
				this.landing = null;
				const now = this.p.game.get_opening_state();
				if (now.session == state.session && now.phase == 'first-base-name' && now.base_id == state.base_id) { this.show(now); }
			});
			return true;
		}
		if (state.phase == 'none' || state.phase == 'map') { this.visible_phase = 'map'; }
		else { this.show(state); }
		return true;
	},
	init: (p) => {
		this.guided = #include('interface_tour');
		this.p = p; this.phase = null; this.visible_phase = null; this.pending = false; this.auto_pending = null;
		if (!#is_defined(p.game.get_opening_state)) { this.visible_phase = 'map'; return; }
		const life = p.root.area({id: 'opening-lifecycle', width: 0, height: 0});
		life.on('remove', () => { this.close(); this.visible_phase = null; this.phase = null; this.pending = false; });
		life.listen(p.game, 'event_result', (e) => {
			if (e.name == 'opening_command') { this.pending = false; }

		});
		#include('auto_end_turn')(p.game, life);
		if (#typeof(p.game.get_hotseat_handoff) == 'Callable') { #include('hotseat_handoff')(p, life); }
		life.timer(50, () => { return this.refresh(); });
		this.refresh();
	},
};
