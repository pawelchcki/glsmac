return {

	set_editor: () => {
		if (!#is_defined(this.p.modules)) { return; }
		const menu = this.p.modules.menu;
		if (this.editor_button != null) { this.editor_button.remove(); this.editor_button = null; }
		if (#is_defined(menu) && #typeof(menu.scenario_editor_enabled) == 'Callable' && menu.scenario_editor_enabled() && #sizeof(this.buttons) == 2) {
			this.buttons[0].width = 104;
			this.editor_button = this.frame.button({class:'base-screen-popup-bottom-button',align:'left',left:109,width:104,text:'EDIT BASE'});
			this.editor_button.on('click',() => { this.p.utils.edit_base(); return true; });
		}
	},
	hide_buttons: () => {
		if (this.editor_button != null) { this.editor_button.remove(); this.editor_button = null; }
		for (button of this.buttons) {
			button.remove();
		}
		this.buttons = [];
	},

	show_default: () => {
		this.hide_buttons();

		const btn_rename = this.frame.button({
			class: 'base-screen-popup-bottom-button',
			align: 'left',
			left: 3,
			width: 210,
			text: 'RENAME',
		});
		const btn_ok = this.frame.button({
			class: 'base-screen-popup-bottom-button',
			align: 'right',
			right: 3,
			width: 210,
			text: 'OK',
			is_ok: true,
			is_cancel: true,
		});
		btn_rename.on('click', (e) => { this.p.utils.show_rename(); return true; });

		btn_ok.on('click', (e) => {
			this.p.hide();
			return false;
		});

		this.buttons = [btn_rename, btn_ok]; this.set_editor();
	},

	show_production_selection: () => {
		this.hide_buttons();

		const btn_ok = this.frame.button({
			class: 'base-screen-popup-bottom-button',
			align: 'left',
			left: 215,
			width: 104,
			text: 'OK',
			is_ok: true,
		});

		const btn_cancel = this.frame.button({
			class: 'base-screen-popup-bottom-button',
			align: 'left',
			left: 321,
			width: 104,
			text: 'CANCEL',
			is_cancel: true,
		});
		const btn_workshop = this.frame.button({
			class: 'base-screen-popup-bottom-button', align: 'left', left: 109, width: 104, text: 'WORKSHOP',
		});
		btn_workshop.on('click', (e) => { this.p.utils.show_workshop(); return true; });

		this.buttons = [
			this.frame.button({
				class: 'base-screen-popup-bottom-button',
				align: 'left',
				left: 3,
				width: 104,
				text: 'HELP',
			}),
			btn_workshop,
			btn_ok,
			btn_cancel,
		];

		btn_cancel.on('click', (e) => {
			this.p.utils.hide_production_selection();
			return true;
		});

		btn_ok.on('click', (e) => {
			this.p.utils.update_production_selection();
			return true;
		});

	},

	init: (p) => {

		this.p = p; this.editor_button = null;
		this.buttons = [];

		this.frame = p.body.panel({
			class: 'base-screen-frame',
			align: 'bottom center',
			width: 428,
			height: 28,
			bottom: -32,
		});

		p.ui.class('base-screen-popup-bottom-button').extend('game-popup-button').set({
			top: 3,
			bottom: 3,
			width: 210, // TODO: why doesn't this work?
		});

		this.show_default();

		return this.frame;
	},

};
