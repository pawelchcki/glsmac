const reports = #include('../../../../game/headquarters_reports');
const text = (pane,caption,x,y) => {
	return pane.text({class:'game-popup-text',font:'arialnb.ttf:14',align:'top left',left:x,top:y,text:caption});
};

return (view) => {
	const p = view.p;
	const game = p.game; const generation = view.generation + 0;
	const player = game.get_player();
	const titles = ['Secret Project Reports','Satellite Survey','Security Nexus'];
	const title = titles[view.kind - 3];
	view.header.text = #uppercase(player.get_faction().identity[3] + ' ' + title);
	const panes = #include('../report_panes')(p,view.header.text + ', M.Y. ' + #to_string(game.get_year()));
	view.panes = panes;
	panes.action('DATALINKS',0,() => {
		if (#is_defined(p.modules.research)) { p.modules.popup.clear(); p.modules.research.open_datalinks(); }
	});
	panes.action('Close',248,() => { view.finish(false); });
	const control = (pane,label,x,y,w,h,selected,action) => {
		const props = {class:'game-popup-button',align:'top left',left:x,top:y,width:w,height:h};
		if (label != '') { props.text = label; }
		const button = pane.button(props);
		button.active = selected;
		button.on('click',() => { if (view.active && view.generation == generation) { action(); } return true; });
		return button;
	};
	const list = view.body.scrollview({left:0,right:0,top:0,bottom:0,has_hscroll:false,vscroll_class:'default-scroll-v'});
	if (view.kind == 3) {
		panes.text(panes.left,'PROJECT DESCRIPTION',3);
		panes.text(panes.right,'BASE LOCATOR',3);
		view.locator = #include('../report_location')(p,'rgb(224,40,40)');
		let description = ['Select a project to view','its description.']; let top = 0;
		for (project of reports.projects(game,player)) {
			const key = #to_string(project.base_id) + '/' + project.id;
			const selected = view.selected[key] == true;
			const row = control(list,'',0,top,318,54,selected,() => { view.selected = {}; view.selected[key] = true; view.draw(); });
			text(row,#uppercase(project.name),58,2); text(row,#uppercase(project.city),58,16); text(row,#uppercase(project.status),58,30);
			if (selected) {
				for (city of game.get_bm().get_bases()) { if (city.id == project.base_id) { view.locator.mark(city); break; } }
				description = project.id == 'WEATHER_PARADIGM' ?
					['Terraforming is 50% faster,','except for fungus removal.','Formers may build condensers','and boreholes and change','elevation before discovering','the usual prerequisites.'] : [project.description];
			}
			top += 56;
		}
		let y = 27; for (part of description) { text(panes.left,part,7,y); y += 14; }
	}
	if (view.kind == 4) {
		control(view.body,'Satellite Summary',0,0,318,20,!view.attack,() => { view.attack = false; view.draw(); });
		control(view.body,'Orbital Attack View',320,0,318,20,view.attack,() => { view.attack = true; view.draw(); });
		if (view.attack) {
			panes.text(panes.left,'SELECT FACTION TARGET',3);
			panes.text(panes.right,'SELECT SATELLITE TARGET',3);
			const frame = list.panel({class:'game-popup-block',align:'center',width:576,height:210});
			const globe = frame.panel({align:'center',width:114,height:114});
			const tm = game.get_tm();
			const samples = #js_call('ui/orbital-survey','globeSamples',{width:tm.get_map_width(),height:tm.get_map_height()});
			let last = null; let last_y = (0 - 1); let last_water = false;
			for (s of samples) {
				const water = tm.get_tile(s[2],s[3]).is_water;
				if (last == null || last_y != s[1] || last_water != water) {
					last = globe.surface({left:s[0]*6,top:s[1]*6,width:6,height:6,background:water ? 'rgb(27,65,112)' : 'rgb(72,113,73)'});
					last_y = s[1] + 0; last_water = water;
				} else { last.width = last.width + 6; }
			}
		} else {
			let eligible = false;
			const rules = game.get('technology_rules');
			if (#is_defined(rules)) { for (tech of rules) { if (tech.name == 'Orbital Spaceflight') { eligible = game.technologies.has_tech(tech.id,player.id + 1); } } }
			list.text({class:'game-popup-text',align:'center',text:eligible ? 'Satellite Summary' : 'Orbital Spaceflight not yet achieved.'});
		}
	}
	if (view.kind == 5) {
		const roster = reports.units(game,player);
		panes.text(panes.left,'UNIT TYPES',3); panes.text(panes.right,'AUTOMATE UNITS',3);
		let y = 27;
		for (filter of ['Land Units','Naval Units','Air Units','Non-Combat Units','All Units']) {
			const label = filter + ''; let active = 0; let pending = 0; let lost = 0;
			for (entry of roster) {
				if (label == 'All Units' || label == entry.category) { active += #sizeof(entry.units); pending += entry.pending; lost += entry.lost; }
			}
			const b = control(panes.left,label,6,y,221,14,label == view.filter,() => { view.filter = label; view.draw(); });
			b.textalign = 'left center';
			text(panes.left,#to_string(active) + '-' + #to_string(pending) + '-' + #to_string(lost),197,y);
			y += 15;
		}
		let top = 0;
		for (entry of roster) {
			if (view.filter == 'All Units' || view.filter == entry.category) {
				const id = entry.id + '';
				const row = control(list,'',0,top,638,41,view.selected[id] == true,() => { view.selected = {}; view.selected[id] = true; view.draw(); });
				text(row,#uppercase(entry.name),72,12);
				text(row,#to_string(#sizeof(entry.units)) + ' active, ' + #to_string(entry.pending) + ' prod, ' + #to_string(entry.lost) + ' lost',480,12);
				text(row,#uppercase(entry.role),334,12);
				if (#sizeof(entry.units) > 0) {
					const data = {}; data.unit = game.get_um().get_unit(entry.units[0]);
					row.widget({type:'unit-preview',data:data,left:4,top:0,width:46,height:40});
				} else if (entry.preview != null) {
					const r = entry.preview;
					row.surface({left:4,top:0,width:46,height:40,background:r.file + ':crop(' + #to_string(r.x) + ',' + #to_string(r.y) + ',' + #to_string(r.x+r.w-1) + ',' + #to_string(r.y+r.h-1) + ')'});
				}
				top += 43;
			}
		}
		control(panes.right,'Select All',6,29,223,20,false,() => {
			for (entry of roster) { if (view.filter == 'All Units' || view.filter == entry.category) { view.selected[entry.id] = true; } }
			view.draw();
		});
		const orders = (automate) => {
			for (entry of roster) {
				if (view.selected[entry.id] == true && (view.filter == 'All Units' || view.filter == entry.category)) {
					for (id of entry.units) {
						if (game.get_um().has_unit(id)) {
							const unit = game.get_um().get_unit(id);
							if (unit.owner == player.id) {
								if (automate && unit.get_def().can_terraform) { game.event('unit_terraform_plan',{unit_id:id + 0,command:'auto_former',expected_epoch:unit.get_automation().epoch}); }
								if (!automate && unit.get_order() != 'NO_ORDERS') { game.event('unit_activate',{unit_id:id + 0}); }
							}
						}
					}
				}
			}
		};
		control(panes.right,'Automate Units',6,51,223,20,false,() => { orders(true); });
		control(panes.right,'Cancel Orders',6,73,223,20,false,() => { orders(false); });
	}
};
