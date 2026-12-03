// HQ source slot one shares the actual Shift+R research controller.
return (menu, p) => {
	const root = menu.menus.left_menu; const state = {alive: true};
	root.el.on('remove', () => { state.alive = false; });
	for (header of menu.headers) {
		if (header.source == 'GAME' || header.source == 'HQ') {
			for (entry of header.entries) {
				if (#is_defined(entry.label) && (#uppercase(entry.label) + '')[0::12] == 'AUDIO/VISUAL') {
					entry.open = () => { if (#is_defined(p.modules.research_voice)) { p.modules.research_voice.open(); } };
				}
			}
		}
		if (header.source == 'SCENARIO') {
			for (entry of header.entries) {
				if (#is_defined(entry.source_index) && entry.source_index == 5) { entry.open = () => { if (#is_defined(p.modules.technology_editor)) { p.modules.technology_editor.open(); } }; }
			}
		}
		if (header.source == 'HQ') {
			for (entry of header.entries) {
				if (#is_defined(entry.source_index) && entry.source_index == 0) {
					entry.open = () => {
						if (state.alive && root.is_open && menu.menus.left_menu_hq.is_open && #is_defined(p.modules.social_engineering)) {
							p.modules.social_engineering.open();
						}
					};
				}
				if (#is_defined(entry.source_index) && entry.source_index == 1) {
					entry.open = () => {
						if (!state.alive || !root.is_open || !#is_defined(menu.menus.left_menu_hq) || !menu.menus.left_menu_hq.is_open || !#is_defined(p.modules) || !#is_defined(p.modules.research)) { return; }
						p.modules.research.open();
					};
				}
				if (#is_defined(entry.label) && (#uppercase(entry.label) == 'PLANETARY DATALINKS' || #uppercase(entry.label) == 'DATALINKS')) {
					entry.open = () => {
						if (state.alive && root.is_open && menu.menus.left_menu_hq.is_open && #is_defined(p.modules.research)) { p.modules.research.open_datalinks(); }
					};
				}
				if (#is_defined(entry.source_index) && entry.source_index == 5) {
					entry.open = () => {
						if (!state.alive || !root.is_open || !#is_defined(menu.menus.left_menu_hq) || !menu.menus.left_menu_hq.is_open || !#is_defined(p.modules) || !#is_defined(p.modules.research)) { return; }
						p.modules.research.open_laboratories();
					};
				}
			}
		}
	}
};
