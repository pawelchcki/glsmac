return (p, event, on_close) => {
	const frame = p.ui.root.window({class: 'default-panel', align: 'center', width: 560, height: 290,
		header_height: 0, zindex: 0.97, blocker: 'rgba(0,0,0,120)'});
	if (#is_defined(frame.presentation_role)) { frame.presentation_role('dialog', 'game.vehicle_prototype_milestone'); }
	const panel = frame.panel({left: 0, right: 0, top: 0, bottom: 0}); let gallery = false; let closed = false;
	const close = () => { if (!closed) { closed = true; frame.remove(); on_close(); } };
	const draw = () => {
		panel.clear();
		panel.text({class: 'base-screen-frame-title', align: 'top center', top: 22,
			text: gallery ? 'MILESTONES' : 'FIRST VEHICLE PROTOTYPE ON PLANET'});
		panel.text({class: 'base-screen-frame-text-important', align: 'center', text: gallery ? 'First Vehicle Prototype' : event.name});
		panel.button({class: 'game-popup-button', text: gallery ? 'CLOSE' : 'BACK', align: 'bottom center', bottom: 14, width: 172, height: 23})
			.on('click', () => { if (gallery) { close(); } else { gallery = true; draw(); } return true; });
	};
	frame.on('keydown', (e) => {
		if (!closed && e.modifiers == {} && (e.code == 'ESCAPE' || e.code == 'ENTER')) {
			if (gallery) { close(); } else { gallery = true; draw(); }
		}
		return true;
	});
	draw(); return {close: close};
};
