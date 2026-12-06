return {

	available_popups: [
		'turn_confirmation',
		'first_turn_warning',
		'please_dont_go',
		'base_screen',
		'base_operations',
		'base_locator',
		'advanced_preferences',
		'map_preferences',
		'preferences',
		'headquarters',
		'terraforming_replacement',
		'terraforming_height',
		'unit_activation',
		'unit_logistics',
		'scenario_form',
		'explore_site',
		'research_channel',
		'intelligence',
		'research_voice',
		'research',
		'research_breakthrough',
		'research_monument',
		'technology_editor',
		'social_engineering',
		'laboratories',
		'score',
		'endgame',
		'datalinks',
		'probe_operations',
		'combat_report',
		'starvation',
		'commlink',
		'planet_notice',
		'planet_editor',
		'map_landmark',
	],

	no_sliding: false, // disable sliding until more optimizations

	sliding_interval: 10,
	sliding_time: 100,

	calculate_sliding_speed: (top) => {
		this.sliding_speed = (this.viewport_size.height - top) / (this.sliding_time / this.sliding_interval);
	},

	init: (p) => {

		this.p = p;
		p.modules.widget_registry = #include('../widget_registry')(p.ui);
		const roots = {base_screen:'city',base_operations:'base-operations',social_engineering:'social-engineering',
			preferences:'preferences',datalinks:'datalinks'};
		this.register_popup = (id, opening) => {
			if (#is_defined(roots[id])) {
				p.modules.widget_registry.update({action:opening ? 'open' : 'close',target:roots[id]});
			}
		};

		this.suspended = null;
		this.popup_defs = {};
		this.popups = {};

		this.viewport_size = null;

		this.popup = null;
		this.popup_def = null;
		this.popup_cb = null;
		this.popup_result = null;
		this.popup_hiding = false;

		this.sliding_timer = null;
		this.sliding_speed = null;
		this.target_top = null;

		this.bottombar_height = null;

		this.sound_up = null;
		this.sound_down = null;

		this.menu = null;

		this.bottombar_height = p.modules.bottom_bar.height - 40; // skip transparent area in the middle of bottombar

		this.menu = p.modules.menu;

		const header_height = 24;
		const padding = 3;

		p.ui.class('game-popup').extend('default-panel').set({
			align: 'center',
			blocker: 'rgba(0, 0, 0, 120)',
		});
		p.ui.class('game-popup-block').extend('default-panel-inner');
		p.ui.class('game-popup-header').extend('game-popup-block').set({
			align: 'top center',
			left: padding,
			top: padding,
			right: padding,
			height: header_height,
		});
		p.ui.class('game-popup-text').set({
			font: 'arialnb.ttf:18',
			color: 'rgb(92, 124, 188)',
			left: padding,
		});
		p.ui.class('game-popup-body').set({
			border: 'rgb(35, 59, 34),2',
			left: padding,
			right: padding,
		});
		p.ui.class('game-popup-button').set({
			left: padding,
			right: padding,
			height: 21,
			font: 'arialnb.ttf:17',
			color: 'black',
			background: 'interface.pcx:crop(47, 587, 70, 610)',
			border: 'black,2',
			sound: 'ok.wav',
			_hover: {
				border: 'rgb(120,164,212),2',
			},
			_active: {
				border: 'rgb(120,164,212),2',
				background: 'interface.pcx:crop(86, 587, 109, 610)',
			},
		});

		this.sound_up = p.ui.root.sound({
			sound: 'menu up.wav',
			volume: 0.5,
		});
		this.sound_down = p.ui.root.sound({
			sound: 'menu down.wav',
			volume: 0.5,
		});

		this.viewport_size = {
			// we don't need to resize width because viewport width = root object width so align center works correctly
			height: p.ui.get_height() - parent.bottombar_height,
		};

		const pp = {

			glsmac: p.glsmac,
			game: p.game,
			ui: p.ui,
			modules: p.modules,

			hide: () => {
				if (parent.popup != null && !parent.popup_hiding) {
					parent.popup_result = false;
					parent.hide(parent.popup.id);
				}
			},

			create: (title, width, height, generator) => {

				const popup = p.ui.root.window({
					class: 'game-popup',
					width: width + padding + padding,
				});
				popup.hide();

				let body_top = padding;
				let header_text = null;

				if (title != '') {
					const header = popup.panel({
						class: 'game-popup-header',
					});
					header_text = header.text({
						class: 'game-popup-text',
						align: 'center',
						text: title,
					});
					body_top += header_height + padding;
				}

				// side borders
				const borderheight = 529;
				popup.surface({
					width: 15,
					height: borderheight,
					background: 'console_x2_a.pcx:crop(713, 1, 727, 529)',
					align: 'top left',
					left: -23,
				});
				popup.surface({
					width: 8,
					height: borderheight,
					background: 'console_x2_a.pcx:crop(729, 1, 736, 529)',
					align: 'top left',
					left: -8,
				});
				popup.surface({
					width: 8,
					height: borderheight,
					background: 'console_x2_a.pcx:crop(738, 1, 745, 529)',
					align: 'top right',
					right: -8,
				});
				popup.surface({
					width: 15,
					height: borderheight,
					background: 'console_x2_a.pcx:crop(747, 1, 761, 529)',
					align: 'top right',
					right: -23,
				});

				const body = popup.panel({
					class: 'game-popup-body',
					top: body_top,
					height: height,
				});

				const f_result = (result) => {
					if (parent.popup == null || parent.popup.id != data.id || parent.popup_hiding) {
						return;
					}
					parent.popup_result = result;
					parent.hide(data.id);
				};

				generator(body, f_result);

				const data = {
					el: popup,
					height: height + header_height + padding,
				};
				data.header_text = header_text;

				popup.on('keydown', (e) => {
					if (#is_defined(data.on_keydown) && data.on_keydown(e)) { return true; }
					if (e.code == 'ESCAPE') {
						f_result(false);
					}
					return true;
				});

				parent.resize(data);

				return data;

			},
		};

		pp.modules = p.modules;

		// Reports and editor dialogs with no startup subscriptions can create
		// their widget trees on first use. Register every requested popup so
		// restricted sets keep their normal lookup and lifetime semantics.
		const deferred = {
			terraforming_replacement: true, terraforming_height: true, unit_activation: true,
			research: true, commlink: true, social_engineering: true, score: true, technology_editor: true,
			research_voice: true, intelligence: true, research_channel: true, combat_report: true,
			probe_operations: true, explore_site: true, planet_notice: true, base_operations: true, starvation: true,
			preferences: true, first_turn_warning: true, headquarters: true, base_locator: true, advanced_preferences: true, map_preferences: true, research_breakthrough: true, research_monument: true, laboratories: true,
			endgame: true, datalinks: true, planet_editor: true, map_landmark: true, unit_logistics: true, scenario_form: true,
		};
		const lazy_def = {
			first_turn_warning: true, headquarters: true, base_locator: true,
			advanced_preferences: true, map_preferences: true, preferences: true, terraforming_replacement: true,
			terraforming_height: true, unit_activation: true, unit_logistics: true, scenario_form: true,
			research: true, research_breakthrough: true, research_monument: true, laboratories: true,
			endgame: true, datalinks: true, commlink: true, planet_editor: true, map_landmark: true,
		};
		this.registered = {};
		this.mount = (popup) => {
			if (#is_defined(this.popups[popup])) { return; }
			if (!#is_defined(this.registered[popup])) { throw Error('Unknown popup: ' + popup); }
			if (!#is_defined(this.popup_defs[popup])) { this.popup_defs[popup] = #include(popup); }
			this.popups[popup] = this.popup_defs[popup].init(pp);
			this.popups[popup].id = popup;
			const actual_popup = this.popups[popup].el;
			if (#is_defined(actual_popup.presentation_role)) { actual_popup.presentation_role('dialog', 'game.popup.' + popup); }
		};
		this.reports = null;
		const full_set = #sizeof(this.available_popups) > 8;
		const first_popup = this.available_popups[0];
		for (popup of this.available_popups) {
			this.registered[popup] = true;
			if (!full_set || popup == first_popup || !#is_defined(lazy_def[popup])) {
				this.popup_defs[popup] = #include(popup);
			}
			if (popup == first_popup || !#is_defined(deferred[popup])) { this.mount(popup); }
		}
		this.owner = this.popups[first_popup].el;
		if (#is_defined(this.registered.preferences)) {
			const manager = this; const defaults = #js_call('ui/preferences','defaults',null);
			p.modules.preferences = {
				open: (tab) => {
					if (manager.is_shown()) { return false; }
					manager.set('preferences',tab); manager.show('preferences'); return true;
				},
				set_menu_detail: (enabled) => {
					manager.mount('preferences');
					manager.popup_defs.preferences.committed['DETAILED MAIN MENUS.'] = enabled;
				},
				enabled: (option) => {
					if (#is_defined(manager.popup_defs.preferences) && #is_defined(manager.popup_defs.preferences.committed)) {
						return manager.popup_defs.preferences.committed[option];
					}
					return defaults[option];
				},
			};
		}
		if (#is_defined(this.popup_defs.social_engineering)) { this.popup_defs.social_engineering.attach(p, this); }
		if (#is_defined(this.popup_defs.score)) { this.popup_defs.score.attach(p, this); }
		if (#is_defined(this.popup_defs.technology_editor)) { this.popup_defs.technology_editor.attach(p, this); }
		if (#is_defined(this.popup_defs.research_voice)) { this.popup_defs.research_voice.attach(p, this); }
		if (#is_defined(this.popup_defs.intelligence)) { this.popup_defs.intelligence.attach(p, this); }
		if (#is_defined(this.popup_defs.research_channel)) { this.popup_defs.research_channel.attach(p, this); }
		if (#is_defined(this.popup_defs.combat_report)) { this.popup_defs.combat_report.attach(p,this); }
		if (#is_defined(this.popup_defs.probe_operations)) { this.popup_defs.probe_operations.attach(p, this); }
		if (#is_defined(this.popup_defs.explore_site)) { this.popup_defs.explore_site.attach(p, this); }
		if (#is_defined(this.popup_defs.planet_notice)) { this.popup_defs.planet_notice.attach(p, this); }
		if (#is_defined(this.popup_defs.starvation)) { this.popup_defs.starvation.attach(p, this); }

		if (#is_defined(this.registered.headquarters)) {
			this.reports = #include('../headquarters')(p, this); p.modules.headquarters = this.reports;
		}
		const resize_owner = this.popups[first_popup];
		resize_owner.el.listen(p.ui, 'resize', (e) => {
			this.viewport_size = {
				height: e.height - parent.bottombar_height,
			};
			const is_hiding = this.popup != null && this.popup_hiding;
			this.sliding_stop();
			for (data of this.popups) {
				this.resize(data);
			}
			if (is_hiding) {
				this.finish_hide();
			} else if (this.popup != null) {
				this.calculate_sliding_speed(this.popup.el.top);
			}
		});

	},

	sliding_stop: () => {
		if (this.sliding_timer != null) {
			this.sliding_timer.stop();
			this.sliding_timer = null;
			this.popup.el.top = this.target_top;
		}
	},

	hide: (popup) => {
		if (!#is_defined(this.registered[popup])) {
			throw Error('Unknown popup: ' + popup);
		}
		if (this.popup == null || this.popup.id != popup || this.popup_hiding) {
			return;
		}
		const data = this.popups[popup];
		this.popup_hiding = true;

		const was_sliding = this.sliding_timer != null;
		const was_sliding_down = was_sliding && this.target_top > data.el.top;
		if (was_sliding) {
			// if canceled early - start from where it is
			this.target_top = data.el.top;
		}
		this.sliding_stop();

		if (#is_defined(this.popup_def.on_hide)) {
			this.popup_def.on_hide();
		}

		this.target_top = this.viewport_size.height;
		if (!was_sliding_down && this.popup_def.quiet_close != true) {
			this.sound_down.play();
		}

		const f_done = () => {
			data.el.top = this.target_top;
			this.sliding_timer = null;
			this.finish_hide();
		};

		if (this.no_sliding) {
			f_done();
		} else {
			this.sliding_timer = data.el.timer(this.sliding_interval, () => {
				const new_top = data.el.top + this.sliding_speed;
				if (new_top >= this.target_top) {
					f_done();
					return false;
				}
				data.el.top = new_top;
				return true;
			});
		}
	},

	finish_hide: () => {
		const data = this.popup;
		const callback = this.popup_cb;
		const result = this.popup_result;
		const suspended = this.suspended; this.suspended = null;
		// Release the old popup before its callback can open another one.
		this.clear();
		this.resize(data);
		if (suspended != null) {
			this.popup = suspended.data; this.popup_def = suspended.definition; this.popup_cb = suspended.callback;
			this.popup_result = null; this.popup_hiding = false; this.popup_def.on_show();
			if (this.reports != null) { this.reports.show(this.popup.id); }
			return;
		}
		if (callback != null && result != null) {
			callback(result);
		}
	},

	clear: () => {
		if (this.reports != null) { this.reports.close(); }
		if (this.suspended != null) { this.suspended.data.el.hide(); this.suspended = null; }
		if (this.popup != null) {
			this.sliding_stop();
			if (!this.popup_hiding && #is_defined(this.popup_def.on_hide)) {
				this.popup_def.on_hide();
			}
			this.register_popup(this.popup.id,false);
			this.popup.el.hide();
			this.popup = null;
			this.popup_def = null;
			this.popup_cb = null;
			this.popup_result = null;
			this.popup_hiding = false;
		}
	},

	resize: (data) => {
		if (#typeof(data.resize) == 'Callable') { data.resize(); return; }
		data.el.top = (this.viewport_size.height - data.height) / 2;
		data.el.bottom = 0;
	},

	set: (popup, data) => {
		this.mount(popup);
		const def = this.popup_defs[popup];
		if (#is_defined(def.set)) {
			def.set(data);
		}
	},

	// The Scoring article is a child window over the same read-only report.
	show_score_help: () => {
		if (this.popup == null || this.popup.id != 'score' || this.popup_hiding || this.suspended != null) { return; }
		this.sliding_stop();
		const report = {}; report.data = this.popup; report.definition = this.popup_def; report.callback = this.popup_cb;
		this.popup_def.on_hide(); this.suspended = report; this.popup = null;
		this.show('datalinks');
	},

	show: (popup, cb, keep_menu) => {
		this.mount(popup);
		if (this.popup != null && this.popup.id == popup) {
			return; // already opened
		}
		if (#is_defined(this.p.modules.combat_target)) { this.p.modules.combat_target.cancel(); }
		if (#is_defined(this.p.modules.terraforming_target)) { this.p.modules.terraforming_target.cancel(); }
		// Accepted height-menu frames retain the inactive root behind the
		// modal. The height controller closes its child before this call.
		const preserve = #is_defined(keep_menu) && keep_menu == true;
		if (preserve && popup != 'terraforming_height') { throw Error('Only height payment supports retaining its menu backdrop'); }
		if (!preserve) { this.menu.close_all(); }
		if (this.popup != null) {
			this.clear();
		}
		this.popup = this.popups[popup];
		this.popup_def = this.popup_defs[popup];
		if (#is_defined(cb)) {
			this.popup_cb = cb;
		} else {
			this.popup_cb = null;
		}

		this.register_popup(popup,true);
		if (#is_defined(this.popup_def.on_show)) {
			this.popup_def.on_show();
		}

		this.target_top = this.popup.el.top;
		this.calculate_sliding_speed(this.target_top);
		this.popup.el.top = this.viewport_size.height;
		this.sound_up.play();

		const f_done = () => {
			this.popup.el.top = this.target_top;
			this.sliding_timer = null;
		};

		if (this.no_sliding) {
			f_done();
		} else {
			this.sliding_timer = this.popup.el.timer(this.sliding_interval, () => {
				const new_top = this.popup.el.top - this.sliding_speed;
				if (new_top <= this.target_top) {
					f_done();
					return false;
				}
				this.popup.el.top = new_top;
				return true;
			});
		}

		this.popup.el.show();
		if (this.reports != null) { this.reports.show(popup); }
	},

	is_shown: () => {
		if (this.popup != null) {
			return true;
		}
		return false;
	},

};
