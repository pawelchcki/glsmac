const governor = #include('../../../../game/base_governor');
return (p) => {
	const owner = p.modules.menu.menus.left_menu.el;
	let window = null;
	const close = () => { if (window != null) { window.remove(); window = null; } };
	owner.on('remove',close); owner.listen(p.game,'turn',close);
	owner.listen(p.game,'base_context',(e) => {
		close();
		if (p.modules.popup.is_shown()) { return; }
		let city = null;
		for (base of p.game.get_bm().get_bases()) {
			if (base.id == e.base_id && base.get_owner().id == p.game.get_player().id) { city = base; }
		}
		if (city == null) { return; }
		const bar = p.modules.bottom_bar;
		if (#is_defined(bar) && #is_defined(bar.pp) && #is_defined(bar.pp.sections) && #is_defined(bar.pp.sections.object_preview)) {
			const preview = bar.pp.sections.object_preview;
			if (#is_defined(preview.offer_airdrop) && preview.offer_airdrop(city.get_tile())) { return; }
		}
		if (!p.modules.preferences.enabled('RIGHT-CLICK POPS UP MENU.')) { return; }
		const detailed = p.modules.preferences.enabled('DETAILED RIGHT-CLICK MENUS.');
		let production = '';
		for (offer of city.get_production_choices(true)) { if (offer.id == city.get_production().choice_id) { production = #uppercase(offer.name); } }
		const labels = ['MOVE CURSOR TO HERE','ACTIVATE UNIT HERE','','ZOOM TO BASE','CHANGE PRODUCTION','HURRY ' + production,
			'SET TO EXPLORE','SET TO DISCOVER','SET TO BUILD','SET TO CONQUER'];
		if (detailed) { labels :+ 'SET DELIVERY ROUTE'; }
		for (label of ['','MOVE UNIT TO HERE','ACTION...','DISBAND/DESTRUCT','DESTROY ENHANCEMENT','','CENTER ON ACTIVE UNIT','END THE TURN','']) { labels :+ label; }
		if (detailed) { labels :+ 'NAME LANDMARK'; labels :+ ''; }
		labels :+ 'INFO ON THIS SQUARE'; labels :+ 'HELP';
		const height = #sizeof(labels) * 20;
		let y = e.y + 2; if (y + height > p.ui.get_height()) { y = 1; }
		const x = #max(0,#min(e.x,p.ui.get_width() - 253));
		window = p.ui.root.window({align:'top left',left:0,top:0,width:p.ui.get_width(),height:p.ui.get_height(),header_height:0,
			zindex:0.97,blocker:'transparent'});
		const backdrop = window.surface({left:0,right:0,top:0,bottom:0,background:'transparent'});
		backdrop.on('mousedown',() => { close(); return true; });
		const frame = window.panel({class:'default-panel',align:'top left',left:x,top:y,width:253,height:height});
		const modal = window;
		window.on('keydown',(key) => { if (key.code == 'ESCAPE') { close(); } return true; });
		const objectives = {}; objectives['SET TO EXPLORE'] = 1; objectives['SET TO DISCOVER'] = 2;
		objectives['SET TO BUILD'] = 4; objectives['SET TO CONQUER'] = 8;
		let top = 0;
		for (row of labels) {
			const action = row + '';
			if (action == '') { frame.surface({left:4,right:4,top:top + 9,height:1,background:'rgb(49,78,44)'}); }
			else {
				frame.button({class:'game-popup-button',left:0,right:0,top:top,height:20,text:action,textalign:'left center'}).on('click',() => {
					if (window != modal) { return true; } close();
					if (action == 'MOVE UNIT TO HERE' || action == 'NAME LANDMARK' || action == 'DISBAND/DESTRUCT' ||
						action == 'DESTROY ENHANCEMENT' || action == 'SET DELIVERY ROUTE' || action == 'INFO ON THIS SQUARE') {
						#include('base_context_orders')(p,action,city);
					}
					if (action == 'ZOOM TO BASE') { p.game.select_base(city); }
					if (action == 'CHANGE PRODUCTION' || action == 'HURRY ' + production) {
						const popup = p.modules.popup; popup.set('base_screen',{base:city}); popup.show('base_screen');
						if (action == 'CHANGE PRODUCTION') { popup.popup_def.show_production_selection(); } else { popup.popup_def.show_hurry(); }
					}
					if (action == 'MOVE CURSOR TO HERE') { p.game.select_tile(city.get_tile()); }
					if (action == 'ACTIVATE UNIT HERE') {
						for (unit of city.get_tile().get_units()) { if (unit.owner == p.game.get_player().id) { p.game.select_unit(unit); break; } }
					}
					if (#is_defined(objectives[action])) { governor.submit(p.game,[governor.snapshot(city)],'objective',objectives[action]); }
					if (action == 'CENTER ON ACTIVE UNIT') { p.glsmac.zoom_map('center'); }
					if (action == 'END THE TURN') { p.modules.popup.show('turn_confirmation',(ok) => { if (ok) { p.game.event('complete_turn',{}); } }); }
					if (action == 'ACTION...') { const menu = p.modules.menu; menu.open('left_menu'); menu.open_child('left_menu_action'); }
					if (action == 'HELP') { p.modules.research.open_datalinks(); }
					return true;
				});
			}
			top += 20;
		}
	});
};
