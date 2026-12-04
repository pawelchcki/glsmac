// Lay out the visible page independently of the size of the available catalog.
const stock_order = ['SCOUT_PATROL','COLONY_POD','FORMERS'];
return {
	order: (offers) => {
		const rows = []; const present = {};
		for (id of stock_order) {
			for (offer of offers) { if (offer.id == id) { rows :+ offer; present[id] = true; } }
		}
		for (offer of offers) {
			if (!#is_defined(present[offer.id]) && offer.id != 'STOCKPILE_ENERGY' && offer.id != 'WEATHER_PARADIGM') { rows :+ offer; }
		}
		for (id of ['STOCKPILE_ENERGY','WEATHER_PARADIGM']) {
			for (offer of offers) { if (offer.id == id) { rows :+ offer; } }
		}
		return rows;
	},
	details: (game, base, offer, queued) => {
		const pending_fn = #is_defined(game) && #typeof(game.get) == 'Callable' ? game.get('f_base_get_pending_production') : undefined;
		const income = #typeof(pending_fn) == 'Callable' ? pending_fn(base) : 0;
		if (offer.id == 'STOCKPILE_ENERGY') {
			// The picker rounds its positive per-turn preview up. The treasury
			// settlement uses the separate stockpile payment rule.
			return [#to_string((#max(0,income) + 1) / 2) + ' Energy per turn','Minerals to Energy'];
		}
		const stored = queued ? 0 : base.get_production().minerals;
		const cost = #max(0,offer.cost - stored);
		const timing = income > 0 ? #to_string((cost + income - 1) / income) + ' turns' : #to_string(cost) + ' minerals';
		let note = #is_defined(offer.description) ? offer.description + '' : '';
		if (offer.id == 'WEATHER_PARADIGM') { note = 'Terraform Rate +50%'; }
		const rules = #is_defined(game) && #typeof(game.get) == 'Callable' ? game.get('starting_unit_rules') : undefined;
		if (offer.type == 'unit' && #typeof(rules) == 'Array') {
			for (rule of rules) {
				if (rule.id == offer.unit_id && #is_defined(rule.combat)) {
					note = #to_string(rule.combat.offense) + '-' + #to_string(rule.combat.defense) + '-' + #to_string(rule.movement);
				}
			}
		}
		return [timing,note];
	},
	focus: (panel, cell) => {
		panel.panel({id:'production-card-focus',align:'top left',left:cell.x+1,top:cell.y+1,width:cell.width-2,height:cell.height-2,
			background:'transparent',border:'white,1'});
	},
	caption: (panel, left, top, lines) => {
		for (let i = 0; i < #sizeof(lines); i++) {
			if (lines[i] != '') { panel.text({class:'base-screen-frame-text',font:'arialnb.ttf:10',align:'top left',
				left:left + 3,top:top + 82 + i * 10,width:126,text:lines[i]}); }
		}
	},
	layout: (p, queue) => {
		const classic = #is_defined(p.glsmac) && #is_defined(p.glsmac.config) && p.glsmac.config['ui-edition'] == 'classic';
		return #js_call('ui/production-grid', 'layout', {width:p.ui.get_width(),height:p.ui.get_height(),queue:queue,classic:classic});
	},
	choose: (screen, offers) => {
		const p = screen.p;
		const grid = this.layout(p,false);
		const rows = this.order(offers);
		const frame = p.ui.root.window({align:'top left',left:grid.left,top:grid.top,width:680,height:grid.footer+24,
			header_height:0,zindex:0.95,blocker:'rgba(0,0,0,120)'});
		if (#is_defined(frame.presentation_role)) { frame.presentation_role('dialog','game.choose_production'); }
		screen.production_selection = frame;
		let index = 0;
		const active = screen.base.get_production().choice_id;
		const items = [];
		for (let i = 0; i < #sizeof(rows); i++) {
			if (rows[i].id == active) { index = i; }
			items :+ [rows[i].id, rows[i].name + ' (' + #to_string(rows[i].cost) + ' minerals)'];
		}
		const panel = frame.panel({left:0,top:0,right:0,bottom:0});
		let draw = null;
		const refresh_preview = () => {
			if (#typeof(screen.update_production_switch_preview) == 'Callable') { screen.update_production_switch_preview(); }
		};
		const choice = {value:#sizeof(rows) > 0 ? rows[index].id + '' : '',items:items};
		choice.emit = (event, data) => {
			if (event == 'select') {
				const target = #is_defined(data) && #is_defined(data.value) ? data.value + '' : choice.value + '';
				choice.value = target;
				for (let i = 0; i < #sizeof(rows); i++) { if (rows[i].id == target) { index = i; } }
				refresh_preview();
				if (draw != null) { draw(); }
			}
			return true;
		};
		screen.production_switch_preview = {text:''};
		screen.production_choices = #sizeof(rows) > 0 ? choice : null;
		refresh_preview();
		const select = (i) => {
			if (i >= 0 && i < #sizeof(rows)) { index = i; choice.value = rows[i].id + ''; refresh_preview(); draw(); }
		};
		draw = () => {
			panel.clear();
			const slots = #sizeof(grid.cards); const first = index / slots * slots;
			for (let i = 0; i < slots; i++) {
				const cell = grid.cards[i]; const n = first + i; const occupied = n < #sizeof(rows);
				const b = panel.button({class:'game-popup-button',align:'top left',left:cell.x,top:cell.y,width:cell.width,height:cell.height,
					textalign:'top center',font:'arialnb.ttf:14',text:occupied ? #uppercase(rows[n].name) : ''});
				b.active = occupied && n == index;
				if (b.active) { this.focus(panel,cell); }
				if (occupied) {
					b.on('click',() => { select(n); return true; });
					const offer = rows[n];
					this.caption(panel,cell.x,cell.y,this.details(p.game,screen.base,offer,false));
					if (offer.type == 'unit') {
						const rules = #is_defined(p.game) && #typeof(p.game.get) == 'Callable' ? p.game.get('starting_unit_rules') : undefined;
						if (#typeof(rules) == 'Array') {
							for (rule of rules) { if (rule.id == offer.unit_id) {
								const sprite = #include('../../../../../units/render')(rule);
								const h = #min(54,sprite.h); const w = sprite.w * h / sprite.h;
								panel.surface({align:'top left',left:cell.x + (cell.width - w)/2,top:cell.y + 21 + (58 - h)/2,
									width:w,height:h,background:sprite.file + ':crop(' + #to_string(sprite.x) + ',' +
										#to_string(sprite.y) + ',' + #to_string(sprite.x+sprite.w-1) + ',' + #to_string(sprite.y+sprite.h-1) + ')'});
							} }
						}
					}
				}
			}
			for (control of grid.buttons) {
				const label = control.label + '';
				const b = panel.button({class:'game-popup-button',align:'top left',left:control.x,top:control.y,width:control.width,height:control.height,text:label});
				b.on('click',() => {
					if (label == 'OK') { screen.update_production_selection(); }
					if (label == 'CANCEL') { screen.hide_production_selection(); }
					if (label == 'WORKSHOP') { screen.show_workshop(); }
					if (label == 'HELP') {
						const model = {modal:null}; model.ui = p.ui; model.live = () => { return screen.production_selection == frame; };
						const dialog = #include('../../workshop/modal')(model);
						const lines = ['Select a project, then OK to change production.'];
						if (choice.value != '' && #typeof(screen.base.get_production_switch_loss) == 'Callable') {
							lines :+ 'Switch loss: ' + #to_string(screen.base.get_production_switch_loss(choice.value)) + ' minerals';
						}
						dialog.notice('CHOOSE PRODUCTION',lines,() => { dialog.close(); });
						frame.on('remove',() => { dialog.close(); });
					}
					return true;
				});
			}
		};
		frame.on('keydown',(e) => {
			if (e.modifiers == {}) {
				if (e.code == 'ESCAPE') { screen.hide_production_selection(); }
				if (e.code == 'ENTER') { screen.update_production_selection(); }
				if (e.code == 'LEFT') { select(index - 1); } if (e.code == 'RIGHT') { select(index + 1); }
				if (e.code == 'UP') { select(index - 5); } if (e.code == 'DOWN') { select(index + 5); }
			}
			return true;
		});
		draw();
	},
};
