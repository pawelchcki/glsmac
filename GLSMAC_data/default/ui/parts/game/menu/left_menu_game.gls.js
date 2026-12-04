return {

	init: (p) => {
		for (header of p.menu.headers) {
			if (header.source != 'GAME') { continue; }
			const entries = header.entries;
			for (entry of entries) {
				if (#is_defined(entry.separator)) { continue; }
				if (entry.source_index == 7) { entry.open = () => { p.menu.modules.popup.show('map_preferences'); }; }
				if (entry.source_index == 10) { entry.open = () => { if (#is_defined(p.menu.modules.endgame)) { p.menu.modules.endgame.resign(); } }; }
				if (entry.source_index == 11) { entry.open = () => { p.maybe_quit(false); }; }
				if (entry.source_index == 12) { entry.open = () => { p.maybe_quit(true); }; }
			}
			const layout = #js_call('ui/world-layout','cascade',{height:p.ui.get_height(),index:0,rows:#sizeof(entries),menuTop:0});
			return p.create(entries,layout.width);
		}
		throw Error('Missing installed Game menu definition');
	},

};
