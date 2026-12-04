return {
	init: (p) => {
		this.p = p; this.generation = 0; this.panes = null; this.active = false; this.locator = null;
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
		const p = this.p; const player = p.game.get_player();
		this.generation = this.generation + 1;
		this.body.clear();
		if (this.kind == 1) {
			this.header.text = #uppercase(player.get_faction().name + ' Budget');
			#include('budget')(this.body,p,player); return;
		}
		if (this.panes != null) { this.panes.close(); this.panes = null; }
		if (this.locator != null) { this.locator.close(); this.locator = null; }
		#include('campaign_reports')(this);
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
