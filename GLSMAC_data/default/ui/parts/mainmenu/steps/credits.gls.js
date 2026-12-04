return (i) => {
	const viewport = #is_defined(i.ui);
	let dismissed = false;
	const dismiss = () => { if (!dismissed) { dismissed = true; i.popup.back(); } return true; };
	const scene = {
		fullscreen: viewport,
		on_keydown: (e) => { if (e.code == 'ESCAPE') { return dismiss(); } return false; },
		title: 'Credits',
		width: viewport ? i.ui.get_width() : 620,
		height: viewport ? i.ui.get_height() : 350,
		generator: (body) => {
			const rows = [
				[14, 'GLSMAC'],
				[42, 'Created by afwbkbc and contributors.'],
				[68, 'Browser port by contributors to this fork.'],
				[110, 'Original Sid Meier\'s Alpha Centauri'],
				[136, 'and Alien Crossfire by Firaxis Games.'],
				[178, 'GLSMAC code: GNU AGPL version 3.'],
				[204, 'Original game assets remain separately owned.'],
			];
			const moving = [];
			for (row of rows) {
				const el = body.text({
					class: 'popup-text',
					align: 'top center',
					top: viewport ? i.ui.get_height() * 3 / 4 + row[0] - 14 : row[0],
					text: row[1],
				});
				if (viewport) {
					el.align = 'top left';
					el.left = i.ui.get_width() * 75 / 1024;
					if (#sizeof(moving) == 0) {
						el.font = 'arialnb.ttf:26';
						if (#is_defined(el.presentation_role)) { el.presentation_role('heading','credits.heading'); }
					}
					moving :+ el;
				}
			}
			if (viewport) {
				body.on('mousedown',dismiss);
				body.timer(40,() => {
					if (dismissed) { return false; }
					for (el of moving) { el.top = el.top - 1; }
					const last = moving[#sizeof(moving) - 1]; if (last.top < -24) { dismiss(); return false; }
					return true;
				});
			}
		},
	};
	if (!viewport) {
		scene.buttons = [
			{
				style: {
					text: 'OK',
					align: 'center',
					is_ok: true,
					is_cancel: true,
				},
				onclick: dismiss,
			},
		];
	}
	i.popup.show(scene);
};
