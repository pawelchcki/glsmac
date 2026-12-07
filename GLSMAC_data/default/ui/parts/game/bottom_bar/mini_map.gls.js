return {

	init: (p) => {
		let confirmation_generation = 0;

		p.ui.class('bottombar-minimap-info-text').set({
			font: 'arialn.ttf:14',
			color: 'rgb(60, 148, 124)',
		});

		p.ui.class('bottombar-minimap-button').set({
			align: 'left',
			width: 54,
			height: 32,
			top: 3,
		});

		this.frame = p.el.panel({
			align: 'bottom right',
			top: 59,
			bottom: 6,
			right: 7,
			width: 236,
		});

		const minimap = this.frame.widget({
			type: 'minimap',
			align: 'top left',
			top: p.ui.get_height() <= 600 ? 29 : 28,
			height: 119,
			left: -1,
			width: 239,
		});

		// the block under minimap
		const control_panel = this.frame.panel({
			class: 'bottombar-panel',
			align: 'bottom',
			bottom: 1,
			left: 1,
			right: p.ui.get_height() <= 600 ? 0 : 1,
			height: 38,
		});

		// info block
		const info_block = control_panel.panel({
			class: 'bottombar-panel-inner',
			align: 'left',
			left: 3,
			top: 3,
			bottom: 3,
			width: 114,
		});
		const info_year = info_block.text({
			class: 'bottombar-minimap-info-text',
			align: 'top left',
			top: 3,
			left: 3,
			text: 'Mission Year ' + #to_string(p.game.get_year()),
		});
		const energy_text = () => { return 'Energy: ' + #to_string(p.game.get_player().get_energy_state().credits); };
		const info_energy = info_block.text({
			class: 'bottombar-minimap-info-text',
			align: 'bottom left',
			bottom: 4,
			left: 3,
			text: energy_text(),
		});
		this.info_energy = info_energy;
		minimap.listen(p.game, 'turn', (e) => {
			confirmation_generation++;
			info_year.text = 'Mission Year ' + #to_string(e.year);
			info_energy.text = energy_text();
		});
		this.frame.listen(p.game, 'event_result', (e) => {
			info_energy.text = energy_text();
			if (e.name == 'edit_scenario' && e.success) { info_year.text = 'Mission Year ' + #to_string(p.game.get_year()); }
		});
		this.frame.listen(p.game, 'energy_changed', (e) => {
			if (#is_defined(e.player_id) && e.player_id == p.game.get_player().id) { info_energy.text = energy_text(); }
		});

		const detail = this.frame.panel({align:'top left',left: -1,top:minimap.top,width:239,height:119,background:'black'});
		detail.hide(); detail.on('mousedown',() => { return true; });
		let detail_ready = false;

		// TODO: make _hover and _active work without class
		p.ui.class('bottombar-minimap-button-left').extend('bottombar-minimap-button').set({
			background: 'interface.pcx:crop(532, 143, 585, 174)',
			_hover: {
				background: 'interface.pcx:crop(532, 176, 585, 207)',
			},
			_active: {
				background: 'interface.pcx:crop(532, 209, 585, 240)',
			},
		});
		const world_button = control_panel.button({
			class: 'bottombar-minimap-button-left',
			text: 'World Map',
			group: 'minimap-mode',
			left: 122,
		});
		world_button.active = true;
		#include('../tooltip')(world_button,p.ui,'WORLD MAP',65,() => { return p.ui.get_width() - 126; },() => { return 42; });
		world_button.on('click', (e) => {
			if (#is_defined(p.modules) && #is_defined(p.modules.widget_registry)) { p.modules.widget_registry.update({action:'surface',target:'world-map'}); }
			detail.hide();
			minimap.show();
			return true;
		});

		p.ui.class('bottombar-minimap-button-right').extend('bottombar-minimap-button').set({
			background: 'interface.pcx:crop(587, 143, 640, 174)',
			_hover: {
				background: 'interface.pcx:crop(587, 176, 640, 207)',
			},
			_active: {
				background: 'interface.pcx:crop(587, 209, 640, 240)',
			},
		});
		const detail_button = control_panel.button({
			class: 'bottombar-minimap-button-right',
			text: 'Detail Map',
			group: 'minimap-mode',
			left: 178,
		});
		#include('../tooltip')(detail_button,p.ui,'DETAIL MAP',65,() => { return p.ui.get_width() - 70; },() => { return 42; });
		detail_button.on('click', (e) => {
			if (#is_defined(p.modules) && #is_defined(p.modules.widget_registry)) { p.modules.widget_registry.update({action:'surface',target:'detail-map'}); }
			if (!detail_ready) {
				detail_ready = true;
				for (let x = 0; x < 239; x += 16) { detail.surface({left:x,top:0,width:1,height:119,background:'rgb(49,78,44)'}); }
				for (let y = 0; y < 119; y += 12) { detail.surface({left:0,top:y,width:239,height:1,background:'rgb(49,78,44)'}); }
			}
			detail.show();
			minimap.hide();
			return true;
		});

		// 'turn complete' button

		const btn_turn_complete = this.frame.button({
			left: 2,
			top: 2,
			width: 233,
			height: 23,
			border: 'rgb(228, 104, 24),2',
			color: 'rgb(228, 104, 24),2',
			font: 'arialnb.ttf:17',
			text: 'TURN COMPLETE',
		});

		const blink_rate = 25;
		const blink_speed = 0.025;

		const blinker = btn_turn_complete.surface({
			left: 4,
			top: 4,
			right: 4,
			bottom: 4,
			background: 'console_x2_a.pcx:crop(198, 113, 375, 129)',
			opacity: 0.0,
		});
		let blink_timer = null;
		let blink_forward = true;
		let blink_opacity = 0.0;
		let is_mouseover = false;
		let allow_turn_complete = true;
		// TODO: use _hover and _active
		btn_turn_complete.on('mouseover', (e) => {
			if (allow_turn_complete && !is_mouseover) {
				is_mouseover = true;
				blinker.opacity = 0.5;
			}
			return false;
		});
		btn_turn_complete.on('mouseout', (e) => {
			if (is_mouseover) {
				is_mouseover = false;
				blinker.opacity = blink_opacity;
			}
			return false;
		});
		btn_turn_complete.on('mousedown', (e) => {
			if (allow_turn_complete && is_mouseover) {
				blinker.opacity = 0.8;
			}
			return false;
		});
		btn_turn_complete.on('mouseup', (e) => {
			if (allow_turn_complete && is_mouseover) {
				blinker.opacity = 0.5;
			} else {
				blinker.opacity = blink_opacity;
			}
			return false;
		});

		const f_blink_stop = () => {
			if (blink_timer != null) {
				blink_timer.stop();
				blink_timer = null;
				blink_opacity = 0.0;
				blinker.opacity = 0.0;
			}
		};
		const f_blink_start = () => {
			f_blink_stop();
			blink_timer = blinker.timer(blink_rate, () => {
				if (blink_forward) {
					blink_opacity += blink_speed;
					if (blink_opacity >= 1.0) {
						blink_opacity = 1.0;
						blink_forward = false;
					}
				} else {
					blink_opacity -= blink_speed;
					if (blink_opacity <= 0.25) {
						blink_opacity = 0.25;
						blink_forward = true;
					}
				}
				if (!is_mouseover) {
					blinker.opacity = blink_opacity;
				}
				return true;
			});
		};

		const turn_complete_sound = btn_turn_complete.sound({
			sound: 'cpu turn complete.wav',
			volume: 0.5,
		});

		let turn_status = 'active';
		const f_set_status = (status) => {
			if (turn_status != status) {
				confirmation_generation++;
				turn_status = status;
				switch (turn_status) {
					case 'please_wait': {
						f_blink_stop();
						btn_turn_complete.text = 'PLEASE WAIT';
						allow_turn_complete = false;
						break;
					}
					case 'active': {
						f_blink_stop();
						btn_turn_complete.text = 'TURN COMPLETE';
						allow_turn_complete = true;
						break;
					}
					case 'turn_complete': {
						btn_turn_complete.text = 'TURN COMPLETE';
						allow_turn_complete = true;
						f_blink_start();
						turn_complete_sound.play();
						break;
					}
					case 'waiting_for_players': {
						f_blink_stop();
						btn_turn_complete.text = 'WAITING FOR PLAYERS';
						allow_turn_complete = true;
						break;
					}
					default: {
						#print('warning: unknown turn status: ' + status);
					}
				}
				if (!allow_turn_complete && is_mouseover) {
					is_mouseover = false;
					blinker.opacity = blink_opacity;
				}
			}
		};
		minimap.listen(p.game, 'turn_status', (e) => {
			f_set_status(e.status);
		});

		btn_turn_complete.on('click', (e) => {
			switch (turn_status) {
				case 'active': {
					const generation = confirmation_generation;
					const first = #typeof(p.game.get_opening_state) == 'Callable' && p.game.get_opening_state().phase == 'map' && p.game.get_turn() == 1;
					const explore = #typeof(p.game.get_stock_scenario) == 'Callable' && p.game.get_stock_scenario() == 'explore';
					p.modules.popup.show((first || explore) ? 'first_turn_warning' : 'turn_confirmation', (result) => {
						if (result && generation == confirmation_generation && turn_status == 'active') {
							f_set_status('please_wait');
							p.game.event('complete_turn', {});
						}
					});
					break;
				}
				case 'turn_complete': {
					f_set_status('please_wait');
					p.game.event('complete_turn', {});
					break;
				}
				case 'waiting_for_players': {
					f_set_status('please_wait');
					p.game.event('uncomplete_turn', {});
					break;
				}
			}
			return true;
		});

	},

};
