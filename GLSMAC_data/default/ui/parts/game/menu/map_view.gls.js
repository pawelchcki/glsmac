const commands = {
	Z: 'in', X: 'out', SHIFT_Z: 'standard_in', SHIFT_X: 'standard_out',
	CTRL_Z: 'full_in', CTRL_X: 'full_out', C: 'center',
};
const command = (key, modifiers) => {
	let prefix = '';
	if (modifiers == {shift: true}) { prefix = 'SHIFT_'; }
	else if (modifiers == {ctrl: true}) { prefix = 'CTRL_'; }
	else if (modifiers != {}) { return null; }
	const name = prefix + key;
	return #is_defined(commands[name]) ? commands[name] : null;
};
return {
	key: command,
	bind: (menu, p) => {
		for (header of menu.headers) {
			if (header.source == 'MAP') {
				for (entry of header.entries) {
					if (#typeof(entry.shortcut) == 'String') {
						let key = #uppercase(#trim(entry.shortcut));
						let modifiers = {};
						for (separator of ['+', '-']) {
							const parts = #split(key, separator);
							if (#sizeof(parts) == 2) {
								if (parts[0] == 'SHIFT') { modifiers = {shift: true}; key = parts[1] + ''; }
								if (parts[0] == 'CTRL') { modifiers = {ctrl: true}; key = parts[1] + ''; }
							}
						}
						const hint = #uppercase(entry.shortcut);
						if (hint == 'CTRL+G' || hint == 'CTRL+SHIFT+G') {
							const grid = hint == 'CTRL+G' ? 'regular' : 'bases';
							entry.open = () => {
								if (menu.menus.left_menu_map.is_open && #is_defined(p.modules.map_grid)) {
									p.modules.map_grid.toggle(grid); menu.menus.left_menu.clear_active();
								}
							};
						}
						const action = command(key, modifiers);
						if (action != null) {
							entry.open = () => {
								if (menu.menus.left_menu.is_open && menu.menus.left_menu_map.is_open && p.glsmac.zoom_map(action)) {
									menu.close('left_menu_map');
									menu.menus.left_menu.clear_active();
								}
							};
						}
					}
				}
			}
		}
	},
};
