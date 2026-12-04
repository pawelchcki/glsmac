// The short city view puts the mission pane below commerce and omits the
// separate allocation pane. Resizing reuses the mounted city controls.
return (screen, dialog, p) => {
	const sections = screen.sections;
	const layout = () => {
		const compact = p.ui.get_height() <= 600; screen.compact = compact;
		const height = compact ? 346 : 442;
		const map_height = p.ui.get_height() - p.modules.bottom_bar.height + 40;
		dialog.height = height + 27; dialog.el.top = compact ? 0 : (map_height - dialog.height) / 2; dialog.el.bottom = 0;
		screen.body.height = height;
		for (entry of [['nutrients',32,110,32,154],['economy',145,150,188,194],['game_state',298,48,384,55]]) {
			const section = sections[entry[0]];
			if (#is_defined(section) && #is_defined(section.body)) {
				section.body.top = compact ? entry[1] : entry[3];
				section.body.height = compact ? entry[2] : entry[4];
			}
		}
		if (#is_defined(sections.energy) && #is_defined(sections.energy.body)) {
			if (compact || screen.production_selection != null) { sections.energy.body.hide(); } else { sections.energy.body.show(); }
		}
	};
	dialog.resize = layout; layout();
};
