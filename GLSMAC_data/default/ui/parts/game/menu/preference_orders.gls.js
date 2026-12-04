return (menu, p) => {
	const pages = {};
	pages['PREFERENCES'] = 'game'; pages['WARNING PREFERENCES'] = 'warning';
	pages['ADVANCED PREFERENCES'] = 'advanced'; pages['AUTOMATION PREFERENCES'] = 'automation';
	pages['AUDIO/VISUAL PREFERENCES'] = 'audio'; pages['MAP DISPLAY PREFERENCES'] = 'map';
	for (header of menu.headers) {
		if (header.source == 'GAME') {
			for (entry of header.entries) {
				if (#typeof(entry.label) == 'String') {
					const parts = #split(#uppercase(entry.label),'.'); const label = parts[0] + '';
					if (#is_defined(pages[label])) {
						const previous = entry.open; const page = pages[label];
						entry.open = () => {
							if (!menu.menus.left_menu_game.is_open || !menu.menus.left_menu.is_open) { return; }
							if (#is_defined(p.modules) && #is_defined(p.modules.preferences)) { p.modules.preferences.open(page); }
							else if (#typeof(previous) == 'Callable') { previous(); }
						};
					}
					if (label == 'SWITCH TO SIMPLE MENUS') {
						const control = entry;
						control.open = () => {
							if (!menu.menus.left_menu_game.is_open || !#is_defined(p.modules.preferences)) { return; }
							const simple = p.modules.preferences.enabled('DETAILED MAIN MENUS.');
							p.modules.preferences.set_menu_detail(!simple);
							menu.menus.left_menu.clear_active();
							for (item of menu.menus.left_menu_game.items) {
								if (item.entry == control) { item.el.text = simple ? 'Switch to Detailed Menus' : control.label; }
							}
							const w = p.ui.root.window({align:'top center',top:(p.ui.get_height() - 250) / 2,width:614,height:88,header_height:0,
								class:'default-panel',zindex:0.98,blocker:'transparent'});
							w.text({class:'game-popup-text',align:'top center',top:6,text:simple ? 'SIMPLE MENUS' : 'DETAILED MENUS'});
							w.text({class:'game-popup-text',left:7,top:33,text:simple ? 'SWITCHING TO SIMPLIFIED MENUS FOR MAP, ACTION, AND TERRAFORM.' : 'SWITCHING TO DETAILED MENUS.'});
							w.button({class:'game-popup-button',text:'OK',left:6,right:8,top:63,height:20,is_ok:true}).on('click',() => { w.remove(); return true; });
						};
					}
				}
			}
		}
	}
};
