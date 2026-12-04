return {

	init: (p) => {

		this.base = null; this.p = p; this.actions = #include('facility_actions')(p, this);
		p.body.on('remove', () => { this.actions.close(); });
		this.frame = p.body.panel({
			class: 'base-screen-side-frame',
			align: 'top right',
			top: 32,
			right: 3,
			height: 225,
		});

		const header = this.frame.panel({
			class: 'base-screen-header',
		});
		header.text({
			class: 'base-screen-frame-title',
			text: 'BASE FACILITIES',
		});

		this.editor = header.button({class:'game-popup-button', text:'Edit', right:1, top:0, width:34, height:18});
		this.editor.on('click', () => { this.actions.edit(); return true; }); this.editor.hide();
		this.list = this.frame.listview({
			class: 'base-screen-body',
			itemsize: 17,
			padding: 4,
		});

		return this.frame;
	},

	set: (data, base) => {
		if (base != this.base) { this.actions.close(); } this.base = base;
		if (#is_defined(this.p.modules.menu.scenario_editor_enabled) && this.p.modules.menu.scenario_editor_enabled()) { this.editor.show(); } else { this.editor.hide(); }
		this.list.clear();
		for (id in data) {
			const item = id + '';
			this.list.button({
				class: 'base-screen-frame-text',
				text: data[id].name,
			}).on('click', () => { this.actions.sell(item); return true; });
		}
	},

};
