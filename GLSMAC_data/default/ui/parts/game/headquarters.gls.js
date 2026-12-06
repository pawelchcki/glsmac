return (p, popup) => {
	const compact = () => { return p.ui.get_width() <= 800; };
	const state = {bar: null};
	const close = () => {
		if (state.bar != null) { state.bar.remove(); state.bar = null; }
	};
	const open = (index) => {
		if (popup.is_shown()) { popup.clear(); }
		if (index == 0) { return p.modules.research.open_laboratories(true); }
		if (index == 2) { return p.modules.base_operations.open(); }
		if (index == 6) { return p.modules.score.open(); }
		popup.set('headquarters', index); popup.show('headquarters'); return true;
	};
	const show = (name) => {
		close(); let index = (0 - 1);
		if (name == 'headquarters') { index = popup.popup_def.kind; }
		if (name == 'laboratories') { index = 0; }
		if (name == 'base_operations') { index = 2; }
		if (name == 'score') { index = 6; }
		if (index < 0) { return; }
		const bar = p.ui.root.panel({align: 'bottom left', left: compact() ? 261 : 262, bottom: 20,
			height: 34, width: compact() ? 262 : 280, zindex: 0.96});
		state.bar = bar; const labels = ['Lab','E','Base','SP','Orb','Mil','Pts'];
		for (let i = 0; i < 7; i++) {
			const destination = i; const button = bar.button({class: 'game-popup-button', text: labels[i],
				left: i * (compact() ? 39 : 42), top: 0, width: 28, height: 34, font: 'arialnb.ttf:12'});
			button.active = destination == index;
			button.on('click', () => { if (state.bar == bar && destination != index) { open(destination); } return true; });
		}
	};
	return {show: show, close: close, open: open};
};
