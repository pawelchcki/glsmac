// The short city view puts the mission pane below commerce and omits the
// separate allocation pane. Resizing reuses the mounted city controls.
return (screen, dialog, p) => {
	const sections = screen.sections;
	const layout = () => {
		const compact = p.ui.get_height() <= 600; screen.compact = compact;
		const height = compact ? 346 : 442;
		const width = p.ui.get_width();
		const ui = #js_call('ui/city-layout','layout',{width:width,height:p.ui.get_height()});
		const place = (nodes,boxes,x,y) => {
			for (let i = 0; i < #sizeof(nodes); i++) {
				const b = nodes[i]; const box = boxes[i]; b.align = 'top left';
				b.left = box.x - x; b.top = box.y - y; b.width = box.width; b.height = box.height;
			}
		};
		dialog.height = height + 27; dialog.el.top = ui.top; dialog.el.bottom = 0;
		screen.body.height = height; screen.body.top = 0;
		const center = width / 2;
		const middle = sections.middle_area; const top = sections.top_buttons; const footer = sections.buttons;
		if (#is_defined(middle) && #is_defined(middle.tab_buttons)) { place(middle.tab_buttons,ui.tabs,center-202,ui.top+32); }
		if (#is_defined(top) && #is_defined(top.all_buttons)) { place(top.all_buttons,ui.controls,center-337,ui.top+3); }
		if (#is_defined(footer) && #typeof(footer.layout) == 'Callable') { footer.layout(ui.footer,center,ui.top); }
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
