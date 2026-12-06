return {

	init: (p) => {

		this.frame = p.body.panel({
			class: 'base-screen-side-frame',
			align: 'top left',
			top: 188,
			left: 3,
			height: 194,
		});

		const header = this.frame.panel({
			class: 'base-screen-header',
		});
		this.header = header.text({
			class: 'base-screen-frame-title',
		});

		const body = this.frame.panel({
			class: 'base-screen-body',
		});

		this.value = body.text({
			class: 'base-screen-frame-title',
			text: 'NONE',
		});

		return this.frame;
	},

	set_commerce: (data) => {
		this.header.text = 'COMMERCE';
		this.value.text = data > 0 ? '+' + #to_string(data) + ' Energy' : 'NONE';
	},

	set_energy_grid: (data) => {
		this.header.text = 'ENERGY GRID';
		this.value.text = 'NONE';
	},

};
