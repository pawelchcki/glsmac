const reports = #include('../../../../game/headquarters_reports');
return {
	init: (p) => {
		this.p = p; this.panes = null; this.active = false; this.locator = null;
		const data = p.create(' ', 638, #min(475, p.ui.get_height() - 280), (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text; this.window = data;
		data.resize = () => {
			const compact = p.ui.get_height() <= 600; const height = p.ui.get_height() - (compact ? 283 : 271);
			data.el.align = 'top center'; data.el.top = compact ? 18 : 6; data.el.height = height;
			this.body.height = height - 31;
		};
		data.resize(); return data;
	},
	set: (kind) => {
		if (this.locator != null) { this.locator.close(); this.locator = null; }
		this.kind = kind; this.filter = 'All Units'; this.selected = {}; this.attack = false; this.draw();
	},
	draw: () => {
		const p = this.p; const player = p.game.get_player(); const prefix = player.get_faction().identity[3] + ' ';
		this.body.clear();
		if (this.kind == 1) {
			this.header.text = #uppercase(player.get_faction().name + ' Budget');
			#include('budget')(this.body,p,player); return;
		}
		const pane = this.body.scrollview({left: 5, right: 5, top: 4, bottom: 60, has_hscroll: false, vscroll_class: 'default-scroll-v'});
		let top = 2;
		const line = (text) => { pane.text({class: 'game-popup-text', left: 6, top: top, text: text}); top += 22; };
		const row = (text, selected, callback) => {
			const b = pane.button({class: 'game-popup-button', left: 6, right: 6, top: top, height: 22, text: text}); top += 24; b.active = selected;
			b.on('click', () => { if (this.active) { callback(); } return true; });
		};
		if (this.kind == 3) {
			this.header.text = #uppercase(prefix + 'Secret Project Reports'); let description = 'Select a project to view its description.';
			if (this.locator == null) { this.locator = #include('../report_location')(p,'rgb(224,40,40)'); }
			this.locator.mark(null);
			for (project of reports.projects(p.game, player)) {
				const key = project.name + '/' + project.city;
				if (this.selected[key] == true) {
					for (base of p.game.get_bm().get_bases()) { if (base.id == project.base_id) { this.locator.mark(base); break; } }
					description = project.id == 'WEATHER_PARADIGM' ? 'Terraforming is 50% faster except for fungus removal. Formers may construct condensers and boreholes and change elevation.' : project.description;
				}
				row(project.name + '   ' + project.city + '   ' + project.status, this.selected[key] == true, () => { this.selected = {}; this.selected[key] = true; this.draw(); });
			}
			line('Project Description');
			for (part of #split(description, '.')) { if (part != '') { line(#trim(part)); } }
		}
		if (this.kind == 4) {
			this.header.text = #uppercase(prefix + 'Satellite Survey');
			row('Satellite Summary', !this.attack, () => { this.attack = false; this.draw(); });
			row('Orbital Attack View', this.attack, () => { this.attack = true; this.draw(); });
			if (this.attack) { line('Faction Targets'); line('Satellite Targets'); }
			else {
				let eligible = false;
				const rules = p.game.get('technology_rules');
				if (#is_defined(rules)) { for (tech of rules) { if (tech.name == 'Orbital Spaceflight') { eligible = p.game.technologies.has_tech(tech.id, player.id + 1); } } }
				line(eligible ? 'Satellite Summary' : 'Requires Orbital Spaceflight');
			}
		}
		if (this.kind == 5) {
			this.header.text = #uppercase(prefix + 'Security Nexus');
			const roster = reports.units(p.game, player); let count = 0; let pending = 0;
			for (filter of ['Land Units','Naval Units','Air Units','Non-Combat Units','All Units']) {
				const label = filter + ''; row(label, this.filter == label, () => { this.filter = label; this.draw(); });
			}
			for (entry of roster) {
				if (this.filter == 'All Units' || this.filter == entry.category) {
					const id = entry.id + ''; count += #sizeof(entry.units); pending += entry.pending;
					row(entry.name + '    ' + #to_string(#sizeof(entry.units)) + ' active    ' + #to_string(entry.pending) + ' in production',
						this.selected[id] == true, () => { this.selected = {}; this.selected[id] = true; this.draw(); });
				}
			}
			line('Active: ' + #to_string(count) + '    In production: ' + #to_string(pending));
			row('Select All', false, () => { for (entry of roster) { if (this.filter == 'All Units' || entry.category == this.filter) { this.selected[entry.id] = true; } } this.draw(); });
			row('Cancel Orders', false, () => {
				for (entry of roster) { if (this.selected[entry.id] == true && (this.filter == 'All Units' || entry.category == this.filter)) {
					for (id of entry.units) {
						const unit = p.game.get_um().get_unit(id);
						if (unit.get_order() != 'NO_ORDERS') { p.game.event('unit_activate', {unit_id: id + 0}); }
					}
				} }
			});
		}
		this.body.button({class: 'game-popup-button', align: 'bottom center', width: 246, bottom: 4, text: 'Close'}).on('click', () => { if (this.active) { this.finish(false); } return true; });
	},
	on_show: () => {
		this.active = true;
		if (this.kind == 1) {
			const p = this.p; const player = p.game.get_player(); const prefix = player.get_faction().identity[3] + ' ';
			const caption = prefix + 'Energy Allocation, M.Y. ' + #to_string(p.game.get_year());
			const panes = #include('../report_panes')(p,#is_defined(p.modules.social_engineering) ? '' : caption); this.panes = panes;
			panes.text(panes.left,'BASE EXPENDITURES',10); panes.text(panes.right,'MAINTENANCE COSTS',10);
			let y = 29; let fee_y = 29;
			for (city of p.game.get_bm().get_bases()) {
				if (city.get_owner().id == player.id) {
					panes.left.text({class:'game-popup-text',font:'arialnb.ttf:14',left:8,top:y,text:city.name}); let maintenance = 0;
					for (facility of city.get_facilities(true)) {
						maintenance += facility.maintenance;
						panes.right.text({class:'game-popup-text',font:'arialnb.ttf:14',left:8,top:fee_y,text:facility.name});
						panes.right.text({class:'game-popup-text',font:'arialnb.ttf:14',align:'top right',right:8,top:fee_y,text:#to_string(facility.maintenance) + '/year'}); fee_y += 16;
					}
					panes.left.text({class:'game-popup-text',font:'arialnb.ttf:14',align:'top right',right:8,top:y,text:#to_string(maintenance) + ' energy/year'}); y += 16;
				}
			}
			if (#is_defined(p.modules.social_engineering)) {
				panes.middle.button({class:'game-popup-button',left:4,right:4,top:4,height:24,text:#uppercase(caption)}).on('click',() => {
					p.modules.popup.clear(); p.modules.social_engineering.open(); return true;
				});
			}
			panes.text(panes.middle,'Energy reserves: ' + #to_string(player.get_energy_state().credits),35);
			if (#typeof(player.get_social_allocation) == 'Callable') {
				const rates = player.get_social_allocation();
				panes.text(panes.middle,'Economy ' + #to_string(rates[0]) + '%  Psych ' + #to_string(rates[1]) + '%  Labs ' + #to_string(rates[2]) + '%',55);
			}
			panes.action('DATALINKS',0,() => { if (#is_defined(p.modules.research)) { p.modules.popup.clear(); p.modules.research.open_datalinks(); } });
			panes.action('Close',248,() => { this.finish(false); });
		}
	},
	on_hide: () => { this.active = false; if (this.panes != null) { this.panes.close(); this.panes = null; } if (this.locator != null) { this.locator.close(); this.locator = null; } },
};
