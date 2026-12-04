return {

	menu_width: 139,
	child_width: 320,
	item_height: 18,

	available_menus: [
		'left_menu',
		'left_menu_game',
		'right_menu',
	],

	init: (p) => {

		// Validate every required source before mounting any controls. The
		// native loader owns caching and errors; no labels are fabricated here.
		this.headers = #include('definitions')(p.glsmac);
		this.ui = p.ui; this.modules = p.modules;
		this.glsmac = p.glsmac;
		this.game = #is_defined(p.game) ? p.game : null;
		this.draw_contacts = null; this.faction_editor = null;
		this.work_unit = (action) => {
			if (!#is_defined(p.modules) || !#is_defined(p.modules.bottom_bar)) { return null; }
			const bar = p.modules.bottom_bar;
			if (!#is_defined(bar.pp) || !#is_defined(bar.pp.sections) || !#is_defined(bar.pp.sections.object_preview)) { return null; }
			const preview = bar.pp.sections.object_preview;
			if (!preview.is_turn_active || preview.order_pending != null || preview.founding_pending_id != null || p.modules.popup.is_shown()) { return null; }
			const id = this.selected_unit_id;
			if (id == null) { return null; }
			// Read the current native identity even when this selection event
			// reaches the menu before the preview's own focus notification.
			const request = {caller: p.game.get_player().id, data: {unit_id: id, action: action}}; request.game = p.game;
			const policy = #include('../../../../game/terraforming_control_policy');
			if (#is_defined(policy.validate_selection(request))) { return null; }
			return p.game.get_um().get_unit(id);
		};
		this.selected_unit_id = null;
		this.selected_tile = null;
		this.bottom_bar_height = #is_defined(p.modules) ? p.modules.bottom_bar.height : 256;
		this.menu_defs = {};
		this.menus = {};

		this.on_close_handlers = [];

		p.ui.class('game-menu').set({
			width: parent.menu_width,
			background: 'interface.pcx:crop(439, 64, 458, 83)',
		});
		p.ui.class('game-menu-top-border').set({
			align: 'top',
			left: 0,
			right: 0,
			top: -4,
			height: 5,
			background: 'console2_a.pcx:crop(0, 0, 138, 4)',
		});
		p.ui.class('game-menu-bottom-border').set({
			align: 'bottom',
			left: 0,
			right: 0,
			bottom: -4,
			height: 5,
			background: 'console2_a.pcx:crop(0, 0, 138, 4):flipv:fliph',
		});
		p.ui.class('game-menu-item').set({
			font: 'arialnb.ttf:17',
			color: 'rgb(176, 212, 235)',
			height: 17,
			_hover: {
				background: 'console_x2_a.pcx:crop(1, 219, 106, 228)',
				color: 'rgb(228, 104, 24)',
			},
			_active: {
				background: 'console_x2_a.pcx:crop(1, 249, 106, 258)',
				color: 'black',
			},
		});
		p.ui.class('game-menu-separator').set({
			left: 4,
			right: 4,
			height: 1,
			background: 'rgb(49, 78, 44)',
		});

		const controller = this;
		const compact = p.ui.get_height() <= 600;
		this.menu_width = compact ? 139 : 140;
		this.item_height = compact ? 14 : 20;
		this.compact = compact;
		const root_width = this.menu_width;
		const pp = {
			glsmac: p.glsmac,
			ui: p.ui,
			maybe_quit: p.maybe_quit,
			create: (entries, width) => {

				const child = #is_defined(width);
				const row_height = child ? controller.item_height : 18;
				let top = child ? 0 : 3;
				const items = [];
				const rows = [];

				const menu = p.ui.root.panel({
					class: 'game-menu',
					zindex: 0.9,
					width: #is_defined(width) ? width : root_width,
					height: #sizeof(entries) * row_height + (child && !compact ? 0 : 4),
				});
				menu.hide();
				menu.surface({
					class: 'game-menu-top-border',
				});
				menu.surface({
					class: 'game-menu-bottom-border',
				});

				let active_entry = null;
				let active_item = null;

				for (e of entries) {
					const entry = e; // TODO: fix
					if (#is_defined(entry.separator) && entry.separator) {
						const separator = menu.surface({class: 'game-menu-separator', top: top + row_height / 2});
						const row = {}; row.entry = entry; row.el = separator; rows :+ row;
						top += row_height;
						continue;
					}
					const item = menu.button({
						class: 'game-menu-item',
						text: entry.label,
						align: 'top left', left: child ? 0 : 5, right: child ? 0 : (compact ? 5 : 7),
						font: compact && child ? 'arialnb.ttf:12' : 'arialnb.ttf:17',
						textalign: 'left center', textleft: child ? 10 : 3,
						height: child ? row_height : 17, top: top,
					});
					let hint = null;
					if (child && #typeof(entry.shortcut) == 'String' && entry.shortcut != '') {
						hint = menu.text({class:'game-menu-shortcut',text:entry.shortcut,align:'top right',right:8,top:top,font:compact ? 'arialnb.ttf:12' : 'arialnb.ttf:16',color:'rgb(176,212,235)'});
					}
					if (#is_defined(entry.dark) && entry.dark) { item.color = 'black'; }
					const control = {}; control.entry = entry; control.el = item; control.hint = hint; items :+ control;
					rows :+ control;
					item.on('click', (e) => {
						const toggling = #is_defined(entry.toggle) && entry.toggle && active_entry == entry;
						if (active_entry != null) {
							if (#is_defined(active_entry.close)) {
								active_entry.close();
							}
							active_item.active = false;
							if (!child) { active_item.height = 17; }
						}
						if (toggling) { active_entry = null; active_item = null; return true; }
						active_entry = entry;
						active_item = item;
						active_item.active = true;
						if (!child) { active_item.height = 18; }
						if (#is_defined(active_entry.open)) {
							active_entry.open();
						}
						return true;
					});

					top += row_height;
				}

				const clear_active = () => {
					if (active_entry != null) {
						if (#is_defined(active_entry.close)) {
							active_entry.close();
						}
						active_item.active = false;
							if (!child) { active_item.height = 17; }
						active_entry = null;
						active_item = null;
					}
				};
				const result = {is_open: false, on_close: clear_active, clear_active: clear_active};
				result.el = menu;
				result.items = items;
				result.rows = rows;
				return result;
			},
		};
		pp.menu = controller;
		this.create_menu = pp.create;

		for (m of this.available_menus) {
			this.menu_defs[m] = #include(m);
			this.menus[m] = this.menu_defs[m].init(pp);
		}
		for (id in this.menus) {
			// Object iteration currently ends on continue in GSE; keep this
			// bounded registration conditional instead of skipping iterations.
			if (id != 'left_menu' && id != 'right_menu') {
				this.bind_child(id, this.menus[id]);
			}
		}
		#include('unit_orders')(this, p);
		#include('combat_orders')(this, p);
		#include('terraform_orders')(this, p);
		#include('colony_orders')(this, p);
		#include('unit_logistics')(this, p);
		#include('disband_orders')(this, p);
		#include('research_orders')(this, p);
		#include('base_operations')(this, p);
		#include('workshop_orders')(this, p);
		#include('scenario_commands')(this, p);
		#include('planet_editor')(this, p);
		#include('map_view').bind(this, p);
		#include('preference_orders')(this, p);
		if (this.game != null) {
			const frame = this.menus.left_menu.el;
			frame.listen(this.game, 'unit_select', (e) => {
				this.selected_unit_id = e.unit.id + 0; this.selected_tile = null;
				if (#typeof(this.game.set) == 'Callable') { this.game.set('resume_unit', e.unit.id + 0); }
				if (#is_defined(this.menus.left_menu_action) && this.menus.left_menu_action.is_open) { this.refresh_action(); }
				if (#is_defined(this.menus.left_menu_terraform) && this.menus.left_menu_terraform.is_open) { this.refresh_terrain(); }
			});
			frame.listen(this.game, 'tile_select', (e) => {
				this.selected_unit_id = null; this.selected_tile = e.tile;
				if (#typeof(this.game.set) == 'Callable') {
					this.game.set('resume_unit', 0);
					this.game.set('resume_tile_x', e.tile.x + 0); this.game.set('resume_tile_y', e.tile.y + 0);
				}
				if (#is_defined(this.menus.left_menu_action) && this.menus.left_menu_action.is_open) { this.refresh_action(); }
				if (#is_defined(this.menus.left_menu_terraform) && this.menus.left_menu_terraform.is_open) { this.refresh_terrain(); }
			});
		}

	},

	bind_child: (id, child) => {
		const controller = this;
		child.el.on('keydown', (e) => {
			if (e.code != 'ESCAPE' || e.modifiers != {}) { return false; }
			controller.close(id);
			return true;
		});
	},

	open_child: (id) => {
		const root_menu = this.menus.left_menu;
		if (!root_menu.is_open) { return; }
		if (#typeof(this.prepare_victory) == 'Callable') { this.prepare_victory(id); }
		let index = 0;
		for (header of this.headers) { if (header.id == id) { break; } index++; }
		const menu_top = this.ui.get_height() - root_menu.el.bottom - root_menu.el.height;
		const height = this.ui.get_height();
		const classic = #is_defined(this.glsmac.config) && this.glsmac.config['ui-edition'] == 'classic';
		const place = (rows) => { return #js_call('ui/world-layout','cascade',{height:height,index:index,rows:rows,menuTop:menu_top,classic:classic}); };
		let child = this.menus[id];
		if (!#is_defined(child)) {
			// All definitions have already validated. Mount a list only when
			// selected, then retain those actual controls for subsequent visits.
			for (header of this.headers) {
				if (header.id == id) {
					const initial = place(#sizeof(header.entries));
					child = this.create_menu(header.entries, initial.width);
					this.menus[id] = child;
					this.bind_child(id, child);
				}
			}
		}
		if (!#is_defined(child)) { throw Error('Unknown in-game child menu: ' + id); }
		if (id == 'left_menu_action') { this.refresh_action(); }
		if (id == 'left_menu_terraform') { this.refresh_terrain(); }
		if (id == 'left_menu_hq' && this.game != null) {
			const omit = #include('../../../../game/scenario').restricted(this.game,16384);
			let row_top = 0;
			for (row of child.rows) {
				if (omit && row.entry.source_index == 0) { row.el.hide(); }
				else { row.el.top = row_top + (row.entry.separator == true ? this.item_height / 2 : 0); row.el.show(); row_top += this.item_height; }
			}
			child.el.height = row_top;
		}
		if (id == 'left_menu_map') { this.apply_menu_mode(id); }
		const layout = place(child.el.height / this.item_height);
		if (classic && this.compact && index == 1) { child.el.height = layout.height; }
		this.open(id, {align: 'top left', left: layout.left, top: layout.top});
	},

	apply_menu_mode: (id) => {
		const detailed = !#is_defined(this.modules) || !#is_defined(this.modules.preferences) || this.modules.preferences.enabled('DETAILED MAIN MENUS.');
		if (!detailed || id == 'left_menu_map') { #include('simple_menu')(this,this.menus[id],id,detailed); }
	},

	refresh_action: () => {
		let former = false;
		let colony = false;
		let colony_base = false; let battery = false; let loaded = false; let home = false; let convoy = false;
		if (this.game != null && this.selected_unit_id != null) {
			const units = this.game.get_um();
			if (units.has_unit(this.selected_unit_id)) {
				const unit = units.get_unit(this.selected_unit_id);
				if (#typeof(unit.get_home_base_id) == 'Callable') {
					const city = unit.get_tile().get_base();
					home = city != null && city.get_owner().id == unit.owner && unit.owner == this.game.get_player().id;
					convoy = unit.can_convoy == true && city == null;
				}
				loaded = #typeof(unit.cargo_count) == 'Int' && unit.cargo_count > 0;
				battery = #include('../../../../game/event/bombard_tile').battery(unit);
				former = unit.get_def().can_terraform;
				colony = unit.def == 'ColonyPod' || unit.def == 'SeaEscapePod' || unit.get_def().weapon == 17;
				colony_base = colony && unit.get_tile().get_base() != null;
			}
		}
		const child = this.menus.left_menu_action;
		// Keep separators only between groups with visible source entries.
		// The optional Colony group must not leave a leading blank Scout row.
		let separator = null; let has_visible = false;
		for (row of child.rows) {
			row.visible = false;
			if (#is_defined(row.entry.separator)) { separator = row; }
			else {
				const omit = (!battery && row.entry.only_for_battery == true) || (!loaded && row.entry.only_for_transport == true) || (former && row.entry.omit_for_former) || (colony && row.entry.omit_for_colony) || (!colony && row.entry.only_for_colony) ||
					(colony_base && row.entry.only_for_free_colony) || (!colony_base && row.entry.only_for_base_colony);
				if (!omit && (!#is_defined(row.entry.logistics_action) || (row.entry.logistics_action == 'set_unit_home' ? home : convoy))) {
					row.visible = true;
					if (separator != null && has_visible) { separator.visible = true; }
					separator = null; has_visible = true;
				}
			}
		}
		let top = 0;
		for (row of child.rows) {
			if (!row.visible) { row.el.hide(); if (#is_defined(row.hint) && row.hint != null) { row.hint.hide(); } }
			else {
				row.el.top = top + (#is_defined(row.entry.separator) ? this.item_height / 2 : 0);
				if (#is_defined(row.hint) && row.hint != null) { row.hint.top = top; row.hint.show(); }
				row.el.show(); top += this.item_height;
			}
		}
		child.el.height = top;
		this.apply_menu_mode('left_menu_action');
	},

	refresh_complete_terrain: (unit) => {
		const child = this.menus.left_menu_terraform;
		// A docked naval worker retains sea labels; preflight still rejects
		// incompatible base/terrain operations instead of granting land work.
		const water = unit.is_water; let top = 0;
		const rules = this.game.get('terraforming_rules');
		const abilities = #include('../../../../game/unit_abilities');
		for (row of child.rows) {
			const entry = row.entry; row.visible = true;
			if (#is_defined(entry.terrain_index)) {
				let label = water ? entry.water_label : entry.land_label;
				if (#is_defined(entry.terraform_action) && #typeof(rules) == 'Object' && #is_defined(rules[entry.terraform_action])) {
					const rule = water ? rules[entry.terraform_action].sea : rules[entry.terraform_action];
					// A one-tick job completes immediately. Longer jobs quote the
					// active scenario rules and the selected worker's actual rate.
					if (rule.turns > 1) {
						const rate = abilities.work_rate(unit,entry.terraform_action);
						const turns = (2 * rule.turns + rate - 1) / rate;
						label += ' (' + #to_string(turns) + (turns <= 2 ? ' turn)' : ' turns)');
					}
				}
				row.el.text = label;
			}
			if (!#is_defined(entry.separator)) {
				const enabled = #is_defined(entry.terraform_action) && this.work_unit(entry.terraform_action) != null;
				row.el.color = enabled ? 'rgb(176, 212, 235)' : 'black';
			}
			row.el.top = top + (#is_defined(entry.separator) ? this.item_height / 2 : 0);
			if (#is_defined(row.hint) && row.hint != null) { row.hint.top = top; row.hint.show(); }
			row.el.show(); top += this.item_height;
		}
		child.el.height = top;
		this.apply_menu_mode('left_menu_terraform');
	},

	refresh_terrain: () => {
		// The explicit real rules mode preserves bounded original respect-tech
		// presentation. Normal play's waiver uses every live authoritative action.
		if (this.game != null && this.selected_unit_id != null) {
			const units = this.game.get_um();
			if (units.has_unit(this.selected_unit_id)) {
				const unit = units.get_unit(this.selected_unit_id);
				if (unit.get_def().can_terraform && (this.game.get_settings().global.rules.get_terraforming_policy().ignore_technologies || unit.def != 'Formers' || unit.is_water)) {
					this.refresh_complete_terrain(unit); return;
				}
			}
		}
		let tile = this.selected_tile; let former = false; let selected = null;
		if (this.game != null && this.selected_unit_id != null) {
			const units = this.game.get_um();
			if (units.has_unit(this.selected_unit_id)) {
				const unit = units.get_unit(this.selected_unit_id); tile = unit.get_tile(); selected = unit;
				if (unit.def == 'Formers' && unit.is_land && unit.needs_orders() && unit.movement == 1.0) {
					// Use the existing command controller's live eligibility. The
					// transferred presentation context is an unimproved work tile.
					for (action of ['farm', 'mine', 'forest', 'road']) { if (this.work_unit(action) != null) { former = true; } }
					if (former) {
						const flags = this.game.get_tm().get_terraforming(tile.x, tile.y);
						former = !flags.road && !flags.farm && !flags.mine && !flags.forest;
					}
				}
			}
		}
		const water = tile != null && tile.is_water;
		const child = this.menus.left_menu_terraform;
		let top = 0;
		for (row of child.rows) {
			const entry = row.entry;
			const terrain = #is_defined(entry.terrain_index);
			let omit = former && !water && terrain && (entry.terrain_index == 1 || entry.terrain_index == 6);
			if (selected != null && selected.def == 'ScoutPatrol' && tile.get_base() != null && terrain && !water) {
				const policy = #include('../../../../game/terraforming');
				omit = #is_defined(policy.prerequisite_error(this.game,selected.owner,entry.land_prerequisite));
			}
			row.visible = !omit;
			if (omit) { row.el.hide(); if (#is_defined(row.hint) && row.hint != null) { row.hint.hide(); } }
			else {
				if (terrain) {
					let label = water ? entry.water_label : entry.land_label;
					if (former && !water && entry.nominal_turns != null && entry.nominal_turns > 0) {
						// Preserve the independently observed literal menu wording.
						label += ' (' + #to_string(entry.nominal_turns) + (entry.nominal_turns == 2 ? ' turn)' : ' turns)');
					}
					row.el.text = label;
				}
				if (!#is_defined(entry.separator)) {
					let light = former && !water;
					if (light && terrain) {
						const policy = #include('../../../../game/terraforming');
						light = !#is_defined(policy.prerequisite_error(this.game, selected.owner, entry.land_prerequisite));
						for (binding of [[0, 'farm'], [2, 'mine'], [4, 'forest'], [5, 'road']]) {
							if (entry.terrain_index == binding[0] && this.work_unit(binding[1]) == null) { light = false; }
						}
					}
					row.el.color = light ? 'rgb(176, 212, 235)' : 'black';
				}
				row.el.top = top + (#is_defined(entry.separator) ? this.item_height / 2 : 0);
				if (#is_defined(row.hint) && row.hint != null) { row.hint.top = top; row.hint.show(); }
				row.el.show(); top += this.item_height;
			}
		}
		child.el.height = top;
		this.apply_menu_mode('left_menu_terraform');
	},

	show_commlink: (no_contacts) => {
		if (this.game == null) { throw Error('Commlink needs the live contact inventory'); }
		let contacts = this.game.get_contacts();
		if (this.faction_editor != null && this.faction_editor.enabled) {
			contacts = [];
			const local = this.game.get_player().id;
			for (player of this.game.get_players()) { if (player.id != local) { contacts :+ (player.id + 0); } }
		}
		const no_established_contacts = #sizeof(contacts) == 0;
		const menu = this.menus.right_menu; const bottom = this.bottom_bar_height;
		if (#is_defined(menu.research_contacts)) { for (button of menu.research_contacts) { button.remove(); } }
		menu.research_contacts = [];
		if (!no_established_contacts) {
			if (this.draw_contacts == null && #is_defined(this.modules) && #is_defined(this.modules.research_channel)) {
				let top = 2;
				for (id of contacts) {
					const recipient = id + 0; const player = this.game.get_player(recipient);
					const button = menu.el.button({class: 'game-menu-item', text: player.get_faction().name, left: 0, right: 0, top: top, height: 21});
					button.on('click', () => { if (menu.is_open) { this.close_all(); this.modules.research_channel.open(recipient,0,false); } return true; });
					menu.research_contacts :+ button; top += 22;
				}
			}
			if (#is_defined(menu.empty_label)) { menu.empty_label.hide(); }
			this.close_all();
			if (this.draw_contacts != null) { this.draw_contacts(menu, contacts); }
			this.open('right_menu', {align: 'bottom right', right: 0, bottom: bottom, height: 166}); return;
		}
		let label = no_contacts;
		if (!#is_defined(label)) {
			const labels = [];
			for (record of this.glsmac.load_smac_text('labels.txt', 'dialogs').dialog('LABELS').records) { if (record.kind == 'text') { labels :+ record.text; } }
			if (#sizeof(labels) < 630) { throw Error('Missing installed Commlink label'); }
			label = labels[629] + '';
		}
		if (#typeof(label) != 'String' || #trim(label) == '') { throw Error('Empty installed Commlink label'); }
		this.close_all();
		if (!#is_defined(menu.empty_label)) { menu.empty_label = menu.el.text({text: label, left: 10, top: 8, font: 'arialnb.ttf:17', color: 'rgb(176,212,235)'}); }
		menu.empty_label.text = label;
		menu.empty_label.show();
		if (this.draw_contacts != null && !#is_defined(no_contacts)) { this.draw_contacts(menu, contacts); }
		else { if (#is_defined(menu.controls)) { menu.controls.hide(); } }
		this.open('right_menu', {align: 'bottom right', right: 0, bottom: bottom, height: 166});
	},

	open: (id, style) => {
		const m = this.menus[id];
		if (!#is_defined(m)) {
			#print('WARNING: menu not found: ' + id);
			return;
		}
		if (!m.is_open) {
			m.is_open = true;
			if (#is_defined(m.on_open)) {
				m.on_open();
			}
			if (#is_defined(style)) {
				for (k in style) {
					m.el[k] = style[k];
				}
			}
			m.el.show();
		}
	},

	close: (id, preserve_active) => {
		const m = this.menus[id];
		if (!#is_defined(m)) {
			#print('WARNING: menu not found: ' + id);
			return;
		}
		if (m.is_open) {
			m.el.hide();
			if (#is_defined(m.on_close) && !(#is_defined(preserve_active) && preserve_active)) {
				m.on_close();
			}
			m.is_open = false;
			for ( cb of this.on_close_handlers ) {
				cb( id );
			}
		}
	},

	close_all: () => {
		for (id in this.menus) {
			const m = this.menus[id];
			if (m.is_open) {
				this.close(id);
			}
		}
	},

	on_close: (cb) => {
		this.on_close_handlers :+ cb;
	},

};
