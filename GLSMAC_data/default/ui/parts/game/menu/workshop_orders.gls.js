// Shortcuts come from the installed menu declarations. Avoid binding another
// action when a modified menu uses the same source position for a different row.
return (menu, p) => {
	const root = menu.menus.left_menu;
	for (header of menu.headers) {
		const child_id = header.id + '';
		for (entry of header.entries) {
			if (#typeof(entry.shortcut) == 'String') {
				const hint = #uppercase(#trim(entry.shortcut));
				const design = header.source == 'HQ' && hint == 'U';
				const upgrade = header.source == 'ACTION' && (hint == 'CTRL+U' || hint == 'CTRL-U');
				const preferences = header.source == 'GAME' && (#uppercase(entry.label) == 'PREFERENCES...' || #uppercase(entry.label) == 'PREFERENCES');
				const save = header.source == 'GAME' && (hint == 'CTRL+S' || hint == 'CTRL-S');
				const load = header.source == 'GAME' && (hint == 'CTRL+L' || hint == 'CTRL-L');
				const restart = header.source == 'GAME' && (#uppercase(entry.label) == 'SAVE AND RESTART' || #uppercase(entry.label) == 'SAVE AND RESTART...');
				if (design || upgrade || preferences || save || load || restart) {
					entry.open = () => {
						const child = menu.menus[child_id];
						if (root.is_open && #is_defined(child) && child.is_open && #is_defined(p.modules.workshop)) {
							if (design) { p.modules.workshop.open(); }
							else if (load) { p.modules.workshop.load(); }
							else if (save || restart) { p.modules.workshop.save(restart); }
							else if (preferences) { p.modules.workshop.preferences(); }
							else { p.modules.workshop.upgrade(); }
						}
					};
				}
			}
		}
	}
};
