const policy = #include('../../../../game/social_engineering');
const allocation_labels = ['Economy', 'Psych', 'Labs'];
const signed = (value) => { return (value > 0 ? '+' : '') + #to_string(value); };

return {
	init: (p) => {
		this.p = p; this.active = false; this.waiting = null; this.generation = 0; this.request_token = 0;
		if (!#is_defined(this.sessions)) { this.sessions = {}; } this.notice = '';
		const window = p.ui.root.window({id: 'social-engineering', align: 'top left', left: 0, top: 0,
			header_height: 0, blocker: 'rgba(0, 0, 0, 120)'});
		window.hide();
		this.window = window;
		this.body = window.panel({left: 0, right: 0, top: 0, bottom: 0});
		window.listen(p.game, 'event_result', (e) => {
			const sent = this.waiting;
			if (sent == null || e.name != 'set_social_policy' || e.caller != this.caller ||
				e.data.turn != this.turn || e.data.request_token != sent.token) { return; }
			this.waiting = null;
			if (e.success && sent.close) {
				this.finished = true;
				if (this.active) { p.hide(); }
			} else if (this.active) {
				if (!e.success) {
					this.notice = 'Policy change was rejected.';
					this.draft.allocation = this.player.get_social_allocation();
					this.draft.arrow_rates = #clone(this.draft.allocation);
				}
				this.draw();
			} else if (e.success) { this.restore_on_exit(); }
		});
		window.on('keydown', (e) => {
			if (this.active && this.waiting == null && e.modifiers == {}) {
				if (e.code == 'ESCAPE') { this.cancel(); }
				if (e.code == 'ENTER') { if (this.tour) { this.continue_tour(); } else { this.submit(); } }
			}
			return true;
		});
		const data = {height: 0};
		data.el = window;
		data.resize = () => {
			window.top = 0; window.width = p.ui.get_width(); window.height = p.ui.get_height();
			if (this.active) { this.draw(); }
		};
		data.resize();
		return data;
	},
	attach: (p, manager) => {
		if (!#is_defined(this.waiting)) { this.waiting = null; }
		if (!#is_defined(this.sessions)) { this.sessions = {}; }
		this.open = () => {
			if (#include('../../../../game/scenario').restricted(p.game,16384)) { return false; }
			if (this.waiting != null || manager.is_shown() || !p.game.is_started() || p.game.get_turn() < 1) { return false; }
			const player = p.game.get_player();
			if (p.game.is_turn_complete(player.id)) { return false; }
			if (#typeof(p.game.get_opening_state) == 'Callable') {
				const phase = p.game.get_opening_state().phase;
				if (phase != 'none' && phase != 'map') { return false; }
			}
			if (#typeof(manager.mount) == 'Callable') { manager.mount('social_engineering'); }
			this.player = player; this.caller = player.id + 0; this.turn = p.game.get_turn() + 0;
			const id = #to_string(player.id);
			if (!#is_defined(this.sessions[id])) { this.sessions[id] = {seen: false, locks: [false, false, false]}; }
			this.session = this.sessions[id];
			this.tour = !this.session.seen; this.tour_page = 0; this.factor = 0; this.notice = ''; this.waiting = null;
			this.last_arrow = ''; this.finished = false; this.initial = player.get_social_state(); this.draft = policy.open(this.initial);
			manager.show('social_engineering'); return true;
		};
		p.modules.social_engineering = this;
		const owner = #is_defined(manager.owner) ? manager.owner : this.window;
		#include('../shortcuts')(p, owner, (e) => {
			if (e.code == 'E' && e.modifiers == {}) { return this.open(); }
			return false;
		});
	},
	continue_tour: () => { this.session.seen = true; this.tour = false; this.draw(); },
	on_show: () => { this.active = true; this.draw(); },
	on_hide: () => {
		this.active = false; this.generation = this.generation + 1;
		this.restore_on_exit();
	},
	restore_on_exit: () => {
		if (!this.finished && this.waiting == null && this.p.game.get_turn() == this.turn &&
			this.player.get_social_allocation() == this.draft.allocation && this.initial.allocation != this.draft.allocation) {
			this.send(this.initial.pending_models, this.initial.allocation, true);
		}
	},
	send: (models, rates, close) => {
		const turn = this.turn;
		// Native event results carry scalar request fields. The model and rate arrays stay in the command.
		this.request_token = this.request_token + 1;
		const request = {models: models, allocation: rates, turn: turn, request_token: this.request_token};
		this.waiting = {token: this.request_token, close: close};
		this.p.game.event('set_social_policy', request);
	},
	edit_rates: () => {
		if (this.player.get_social_allocation() != this.draft.allocation) {
			this.send(this.initial.pending_models, this.draft.allocation, false);
		} else { this.draw(); }
	},
	cancel: () => {
		if (this.initial.allocation != this.player.get_social_allocation()) {
			this.send(this.initial.pending_models, this.initial.allocation, true);
		} else { this.finished = true; this.p.hide(); }
	},
	submit: () => {
		if (this.waiting != null || !this.active || this.p.game.get_player().id != this.caller) { return; }
		const draft = this.draft;
		const reason = this.player.validate_social_policy(draft.models, draft.allocation, this.turn);
		if (#is_defined(reason)) { this.notice = reason; this.draw(); return; }
		this.send(draft.models, draft.allocation, true);
	},
	draw: () => {
		const body = this.body;
		body.clear(); this.generation = this.generation + 1; const generation = this.generation;
		const width = this.p.ui.get_width(); const height = this.p.ui.get_height();
		const left = #max(0, (width - 801) / 2); const top = #max(0, height - 567);
		const label = (text, x, y) => {
			return body.text({class: 'game-popup-text', left: x, top: y, text: #uppercase(text), font: 'arialnb.ttf:14'});
		};
		const button = (id, text, x, y, w, h, chosen, action) => {
			const el = body.button({id: id, class: 'game-popup-button', text: #uppercase(text),
				left: x, top: y, width: w, height: h, font: 'arialnb.ttf:14'});
			if (chosen) { el.border = 'rgb(120,164,212),2'; }
			el.on('click', () => {
				if (this.active && this.waiting == null && this.generation == generation) { this.last_arrow = ''; action(); }
				return true;
			});
		};
		if (this.tour) {
			const compact = width <= 800;
			const guide_width = compact ? 430 : 639; const btn_width = compact ? 198 : 297;
			body.panel({class: 'default-panel', left: compact ? 12 : 4, top: height - (compact ? 206 : 198), width: guide_width, height: compact ? 193 : 191});
			label('Social Engineering', 23, height - 185);
			const pages = [
				'Choose a society model in each of the four categories.',
				'Technology unlocks new models. The Society list previews their effects.',
				'Allocate energy to Economy, Psych and Labs. Locks hold a rate in place.',
				'OK submits the draft. The models take effect on the following turn.',
			];
			label(pages[this.tour_page], 23, height - 155);
			button('social-tour', this.tour_page == 0 ? 'Tour' : 'Next', 24, height - 43, btn_width, 20, false, () => {
				if (this.tour_page + 1 == #sizeof(pages)) { this.continue_tour(); }
				else { this.tour_page = this.tour_page + 1; this.draw(); }
			});
			button('social-continue', 'Continue', compact ? 226 : 327, height - 43, btn_width, 20, false, () => { this.continue_tour(); });
			return;
		}
		const preview = this.player.preview_social_models(this.draft.models);
		if (#is_defined(this.p.modules) && #is_defined(this.p.modules.widget_registry)) {
			const choices = [];
			for (let row = 0; row < 4; row++) {
				const names = [];
				for (let col = 0; col < 4; col++) {
					names :+ (this.initial.available[row][col] ? policy.models[row][col] : '');
				}
				choices :+ names;
			}
			const models = this.draft.models;
			this.p.modules.widget_registry.update({action:'choices',choices:choices,models:models});
		}
		body.panel({class: 'default-panel', left: left + 18, top: top, width: 760, height: 304});
		for (let category = 0; category < 4; category++) {
			const row = category + 0; const y = top + 29 + row * 73;
			label(policy.categories[row], left + 285, y - 21);
			for (let model = 0; model < 4; model++) {
				const choice = model + 0;
				if (this.initial.available[row][choice]) {
					button('social-model-' + #to_string(row) + '-' + #to_string(choice), policy.models[row][choice],
						left + 29 + choice * 148, y, 146, 20, this.draft.models[row] == choice, () => {
							if (#is_defined(this.p.modules) && #is_defined(this.p.modules.widget_registry)) { this.p.modules.widget_registry.update({action:'policy',target:policy.models[row][choice]}); }
							this.draft.models[row] = choice; this.notice = ''; this.draw();
						});
				}
			}
		}
		label('Society', left + 667, top + 8);
		let y = top + 29;
		for (factor of [0, 1, 2, 4, 5, 6, 7, 8, 9, 10]) {
			const index = factor + 0;
			button('rating-' + #lowercase(policy.ratings[index]), policy.ratings[index] + '  ' + signed(preview.ratings[index]),
				left + 628, y, 143, 20, this.factor == index, () => { this.factor = index; this.draw(); });
			y += 22;
		}
		button('social-ok', 'OK', left + 154, top + 314, 162, 20, false, () => { this.submit(); });
		button('social-reset', 'Reset', left + 319, top + 314, 162, 20, false, () => {
			policy.reset(this.draft, this.initial); this.notice = ''; this.edit_rates();
		});
		button('social-cancel', 'Cancel', left + 484, top + 314, 162, 20, false, () => { this.cancel(); });
		label('Social Engineering', left + 318, height - 181);
		label(this.notice == '' ? 'Upheaval cost  ' + #to_string(preview.cost) : this.notice, left + 267, height - 149);
		label('Social Effects', width - 190, height - 188);
		const factor = this.factor;
		label(policy.ratings[factor] + '  ' + signed(preview.ratings[factor]), width - 218, height - 162);
		label('Current  ' + signed(this.initial.ratings[factor]), width - 218, height - 140);
		label('Pending  ' + signed(this.initial.pending_ratings[factor]), width - 218, height - 118);
		const stride = (width - 271) / 3;
		for (let i = 0; i < 3; i++) {
			const index = i + 0; const x = 14 + stride * index;
			const id = 'social-' + #lowercase(allocation_labels[index]); const rate = this.draft.allocation[index];
			label(allocation_labels[index] + ' ' + #to_string(rate) + '%', x + 32, height - 55);
			button(id + '-decrease', '<', x, height - 59, 20, 20, this.last_arrow == id + '-decrease', () => {
				this.last_arrow = id + '-decrease'; policy.adjust(this.draft, this.session.locks, index, false); this.edit_rates();
			});
			button(id + '-increase', '>', x + stride - 29, height - 59, 20, 20, this.last_arrow == id + '-increase', () => {
				this.last_arrow = id + '-increase'; policy.adjust(this.draft, this.session.locks, index, true); this.edit_rates();
			});
			button(id + '-lock', this.session.locks[index] ? 'X' : '', x, height - 29, 24, 14, this.session.locks[index], () => {
				this.session.locks[index] = !this.session.locks[index]; this.draw();
			});
			const bar_width = stride - (width > 800 ? 33 : 32);
			body.panel({class: 'default-panel', left: x + 24, top: height - 29, width: bar_width, height: 14});
			if (rate > 0) { body.surface({background: 'rgb(92,124,188)', left: x + 24, top: height - 29, width: #min(bar_width,((bar_width + 5) / 10) * (rate / 10)), height: 14}); }
		}
	},
};
