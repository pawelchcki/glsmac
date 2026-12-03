// Scoped to one game UI. Clearing its root removes the sole subscription,
// while removing an individual controller disables its own shortcuts.
return (p, owner, on_key) => {
	if (!#is_defined(p.shortcut_handlers)) {
		const handlers = [];
		p.shortcut_handlers = handlers;
		const lifetime = p.ui.root.area({});
		lifetime.hide();
		lifetime.listen(p.ui.root, 'keydown', (event) => {
			for (entry of handlers) {
				if (entry.callback != null && entry.callback(event)) { return true; }
			}
			return false;
		});
	}
	const entry = {}; entry.callback = on_key;
	p.shortcut_handlers :+ entry;
	owner.on('remove', () => { entry.callback = null; });
};
