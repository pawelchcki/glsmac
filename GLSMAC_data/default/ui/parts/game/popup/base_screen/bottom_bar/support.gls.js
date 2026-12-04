return {

	init: (p) => {
		this.p = p; this.base = null; this.context = null; this.pending_disband = null;

		this.frame = p.body.panel({
			class: 'default-panel',
			align: 'bottom right',
			top: 59,
			bottom: 6,
			right: 7,
			width: 236,
		});

		const header = this.frame.panel({
			class: 'base-screen-header',
		});
		header.text({
			class: 'base-screen-frame-title',
			text: 'FORCES SUPPORTED',
		});
		this.body = this.frame.panel({
			class: 'base-screen-body',
		});

		this.frame.on('remove', () => { this.close(); this.pending_disband = null; });
		this.frame.listen(p.game, 'unit_select', (event) => {
			const pending = this.pending_disband; this.pending_disband = null;
			if (pending != null && pending.unit == event.unit && p.game.get_turn() == pending.turn) {
				// The map selection subscribers must settle before opening the normal
				// owned-city/field disband confirmation.
				this.frame.timer(1, () => {
					const preview = p.modules.bottom_bar.pp.sections.object_preview;
					if (preview.selected_unit_id == event.unit.id) { preview.disband.open(); }
					return false;
				});
			}
		});
	},

	close: () => { const dialog = this.context; this.context = null; if (dialog != null) { dialog.remove(); } },
	unit_menu: (unit) => {
		this.close();
		const p = this.p; const id = unit.id + 0; const game = p.game;
		const base = this.base; const turn = game.get_turn() + 0;
		const w = p.ui.root.window({class:'default-panel',align:'bottom right',right:126,bottom:93,width:235,height:174,zindex:0.98,blocker:'rgba(0,0,0,30)',header_height:0});
		this.context = w;
		const detail = unit.get_def().name + '   ' + #include('../../../../../../game/unit_home')(game,unit);
		w.text({class:'base-screen-frame-text-important',text:detail,left:7,top:4});
		w.text({class:'base-screen-frame-text',text:'Moves ' + #to_string(unit.movement) + '   ' + unit.get_order(),left:7,top:20});
		const entries = [['Activate Unit','unit_activate'],['Edit Unit','edit_unit_home'],['Sleep / Board Transport','unit_sentry'],['Hold','unit_hold'],['Disband','unit_disband']];
		let top = 40;
		for (entry of entries) {
			const action = entry[1] + '';
			if (action != 'edit_unit_home' || p.modules.menu.scenario_editor_enabled()) {
				const button = w.button({class:'game-popup-button',text:entry[0] + '',left:4,right:4,top:top,height:22});
				top += 24;
				button.on('click', () => {
					if (this.context != w) { return true; }
					this.close();
					if (base != this.base || !game.um.has_unit(id) || game.um.get_unit(id) != unit || unit.get_home_base_id() != base.id ||
						unit.owner != game.get_player().id || game.get_turn() != turn) { return true; }
					if (action == 'edit_unit_home') { p.modules.popup.clear(); p.modules.menu.unit_logistics(action,id); }
					else if (action == 'unit_disband') {
						this.pending_disband = {turn:turn}; this.pending_disband.unit = unit;
						p.modules.popup.clear(); game.select_unit(unit);
					} else {
						game.event(action,{unit_id:id});
						if (action == 'unit_activate') { game.select_unit(unit); }
					}
					return true;
				});
			}
		}
		w.on('keydown', (event) => { if (event.code == 'ESCAPE') { this.close(); } return true; });
	},

	set: (data) => {
		this.close(); this.base = data.base; this.body.clear();
		if (#typeof(data.base.get_unit_support) != 'Callable') { return; }
		let i = 0;
		for (unit of data.base.get_unit_support().units) {
			const actor = unit; const preview = {}; preview.unit = actor;
			const item = this.body.panel({left:6 + (i % 5) * 44, top:3 + (i / 5) * 37,width:42,height:36});
			item.widget({type:'unit-preview',left:0,right:0,top:0,bottom:0,data:preview});
			item.button({left:0,right:0,top:0,bottom:0}).on('click', () => { this.unit_menu(actor); return true; });
			i++;
		}
	},
};
