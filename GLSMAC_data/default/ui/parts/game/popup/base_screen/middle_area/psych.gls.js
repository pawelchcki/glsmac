return {
	init:(p) => { this.el = p.area.panel({class:'base-screen-middle-area'}); },
	set:(data) => {
		this.el.clear();
		const citizens = #include('../../../../../../game/base_police')(data.base);
		const row = (title,top,drones) => {
			this.el.text({class:'game-popup-text',left:8,top:top,text:title + ': ' +
				#to_string(citizens.workers - drones) + ' workers, ' + #to_string(drones) + ' drones'});
		};
		row('Inhabitants',10,citizens.after);
		row('Unmodified',36,citizens.drones);
		if (citizens.after < citizens.drones) { row('Police',62,citizens.after); }
	},
};
