const service = #include('../../../../game/workshop');
const tabs = [
	['game','PREFERENCES'], ['advanced','ADV. PREFERENCES'], ['warning','WARNING PREFERENCES'],
	['automation','AUTOMATION PREFERENCES'], ['audio','AUDIO/VISUAL PREFERENCES'], ['map','MAP PREFERENCES'],
];
return {
	init: (p) => {
		this.p = p; this.gamma = 100; this.gamma_window = null;
		this.committed = #js_call('ui/preferences','defaults',null);
		this.volumes = {MAIN: 127, VOICE: 85, SFX: 95, MUSIC: 63};
		this.audio = {MAIN: true, VOICE: true, SFX: true, MUSIC: true};
		this.page = 'game';
		const data = p.create('', 772, 386, (body, finish) => { this.body = body; this.finish = finish; });
		data.resize = () => {
			this.layout = #js_call('ui/preferences','layout',{width:p.ui.get_width(),height:p.ui.get_height()});
			const padding = p.ui.get_height() <= 600 ? 0 : 3;
			data.el.header_height = 0;
			this.body.left = padding; this.body.top = padding;
			data.el.align = 'top left'; data.el.left = this.layout.left - padding; data.el.top = this.layout.top - padding;
			data.el.height = 390;
			if (this.active == true) { this.draw(); }
		};
		data.resize();
		data.on_keydown = (e) => { if (e.code == 'ENTER') { this.save(); return true; } return false; };
		return data;
	},
	set: (page) => { this.page = page; },
	on_show: () => {
		this.active = true; const p = this.p;
		if (#is_defined(p.modules.workshop)) {
			this.workshop = service.state(p.game,p.game.get_player());
			this.committed['DESIGN UNITS AUTOMATICALLY.'] = this.workshop.autoDesign;
			this.committed['AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED).'] = this.workshop.autoPrune;
			this.committed['CONFIRM ODDS BEFORE ATTACKING.'] = p.game.get('combat_odds') == true;
		}
		if (#typeof(p.glsmac.sfx_enabled) == 'Callable') { this.audio.SFX = p.glsmac.sfx_enabled(); this.audio.MUSIC = p.glsmac.music_enabled(); }
		if (#is_defined(p.modules.research_voice)) { this.audio.VOICE = p.modules.research_voice.enabled; }
		this.audio.MAIN = this.audio.VOICE || this.audio.SFX || this.audio.MUSIC;
		if (#typeof(p.glsmac.show_base_names) == 'Callable') { this.committed['SHOW BASE NAMES.'] = p.glsmac.show_base_names(); }
		this.local_turn = false;
		if (#typeof(p.game.get_settings) == 'Callable') {
			const local = p.game.get_settings().local;
			this.local_turn = local.game_mode == 'single' && local.network_type != 'hotseat';
		}
		if (this.local_turn && #typeof(p.game.get_autosave) == 'Callable') { this.committed['AUTOSAVE EACH TURN.'] = p.game.get_autosave(); }
		if (this.local_turn && #typeof(p.game.set_auto_end_turn) == 'Callable') { this.committed['PAUSE AT END OF TURN.'] = !p.game.get_opening_state().automatic_end_turn; }
		this.draft = #clone(this.committed); this.draw();
	},
	on_hide: () => {
		this.active = false;
		if (this.gamma_window != null) { this.gamma_window.remove(); this.gamma_window = null; }
	},
	apply_audio: () => {
		const p = this.p;
		if (#typeof(p.glsmac.audio_levels) == 'Callable') { p.glsmac.audio_levels(this.audio.MAIN, this.volumes.MAIN, this.volumes.SFX, this.volumes.MUSIC, this.volumes.VOICE); }
		if (#typeof(p.glsmac.sfx_enabled) == 'Callable') { p.glsmac.sfx_enabled(this.audio.SFX); p.glsmac.music_enabled(this.audio.MUSIC); }
		if (#is_defined(p.modules.research_voice)) {
			p.modules.research_voice.enabled = this.audio.VOICE;
			if (!this.audio.VOICE) { p.modules.research_voice.stop(); }
		}
	},
	save: () => {
		const p = this.p; const values = this.draft;
		if (#is_defined(this.workshop)) {
			const design = values['DESIGN UNITS AUTOMATICALLY.']; const prune = values['AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED).'];
			if (design != this.workshop.autoDesign || prune != this.workshop.autoPrune) {
				p.game.event('workshop_design',{action:'preferences', autoDesign:design, autoPrune:prune, expected:this.workshop});
			}
			const odds = values['CONFIRM ODDS BEFORE ATTACKING.'];
			if (odds != this.committed['CONFIRM ODDS BEFORE ATTACKING.']) { p.game.event('combat_response',{action:'preference', odds:odds}); }
		}
		if (#is_defined(p.modules.map_grid)) { p.modules.map_grid.apply(values,this.committed); }
		if (#is_defined(p.modules.popup) && values['SLIDING WINDOWS.'] != this.committed['SLIDING WINDOWS.']) {
			p.modules.popup.no_sliding = !values['SLIDING WINDOWS.'];
		}
		if (this.local_turn && #typeof(p.game.set_autosave) == 'Callable' && values['AUTOSAVE EACH TURN.'] != this.committed['AUTOSAVE EACH TURN.']) { p.game.set_autosave(values['AUTOSAVE EACH TURN.']); }
		if (this.local_turn && #typeof(p.game.set_auto_end_turn) == 'Callable' && values['PAUSE AT END OF TURN.'] != this.committed['PAUSE AT END OF TURN.']) { p.game.set_auto_end_turn(!values['PAUSE AT END OF TURN.']); }
		if (#typeof(p.glsmac.set_base_names) == 'Callable' && values['SHOW BASE NAMES.'] != this.committed['SHOW BASE NAMES.']) { p.glsmac.set_base_names(values['SHOW BASE NAMES.']); }
		this.committed = #clone(values);
		if (#typeof(p.glsmac.map_display_preferences) == 'Callable') {
			p.glsmac.map_display_preferences(values['SHOW BASE NAMES.'],values['WHOLE UNIT BLINKS.'],values['MOUSE AT EDGE SCROLLS VIEW.'],values['SHOW PRODUCTION WITH BASE NAMES.']);
		}
		this.finish(true);
	},
	draw: () => {
		const body = this.body; body.clear(); this.paint_audio = {};
		if (#is_defined(this.p.modules) && #is_defined(this.p.modules.widget_registry)) {
			const page = this.page;
			this.p.modules.widget_registry.update({action:'page',target:page});
		}
		const button = (label,x,y,w,click) => {
			const b = body.button({class:'game-popup-button', align:'top left', text:label, left:x, top:y, width:w, height:20, font:'arialnb.ttf:14'});
			b.on('click', () => { if (this.active) { click(); } return true; }); return b;
		};
		let i = 0;
		for (tab of tabs) {
			const page = tab[0] + '';
			const b = button(tab[1],33,10 + 22 * i,214,() => { this.page = page; this.draw(); });
			b.active = this.page == page || (page == 'warning' && this.page == 'warning-continuation'); i++;
		}
		button('GAMMA CORRECTION',33,164,214,() => {
			if (this.gamma_window == null) { this.gamma_window = #include('../preferences/gamma')(this.p.ui,this.gamma,(value) => { this.gamma_window = null; this.gamma = value; }); }
		});
		const footer = this.layout.footer;
		button('RESTORE DEFAULTS',33,footer,214,() => { this.draft = #js_call('ui/preferences','defaults',null); this.draw(); });
		button('OK',33,footer + 23,214,() => { this.save(); });
		button('CANCEL',33,footer + 46,214,() => { this.finish(false); });
		const rows = #js_call('ui/preferences','rows',this.page); i = 0;
		const compact_game = this.page == 'game' && this.p.ui.get_height() <= 600;
		for (row of rows) {
			const label = row.label + ''; const y = 12 + i * 24;
			const check = body.button({class:'game-popup-button', left:256, top:y, width:18, height:18});
			const paint = () => {
				const checked = this.draft[label];
				check.text = checked ? 'X' : '';
				if (compact_game) {
					const inset = checked ? 0 : 1;
					check.left = 256 + inset; check.top = y + 1 + inset;
					check.width = 18 - 2 * inset; check.height = check.width;
				}
			};
			paint();
			const toggle = () => {
				if (this.active) { this.draft[label] = !this.draft[label]; paint(); }
				return true;
			};
			check.on('click', toggle);
			const b = button(label,278,y,438,toggle); b.textalign = 'left center';
			i++;
		}
		if (this.page == 'warning' || this.page == 'warning-continuation') {
			const more = this.page == 'warning';
			button(more ? 'MORE' : 'BACK',256,360,214,() => { this.page = more ? 'warning-continuation' : 'warning'; this.draw(); });
		}
		if (this.page == 'audio') { #include('../preferences/volume')(body,this,this.layout.audio); }
	},
};
