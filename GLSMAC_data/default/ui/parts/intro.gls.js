return (m) => {

	m.glsmac.on('intro', (e) => {

		const logo = m.root.surface({
			align: 'center',
			width: 800,
			height: 600,
			background: 'logo.pcx',
		});

		let finished = false;
		const next = () => {
			if (finished) { return; } finished = true;
			logo.remove();
			m.glsmac.mainmenu();
		};
		logo.on('mousedown',() => { next(); return true; });
		logo.listen(m.root, 'keydown', (e) => {
			if (e.code == 'ESCAPE') {
				next();
				return true;
			}
			return false;
		});
		logo.timer(1000, () => {
			next();
			return false;
		});

	});

};
