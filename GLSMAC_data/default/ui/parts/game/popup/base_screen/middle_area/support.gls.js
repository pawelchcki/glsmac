return {
	init:(p) => { this.game = p.game; this.el = p.area.panel({class:'base-screen-middle-area'}); },
	set:(data) => {
		this.el.clear(); let top = 32;
		this.el.text({class:'game-popup-text',left:8,top:6,text:'Forces Supported'});
		for (unit of this.game.get_um().supported_units(data.base.id)) {
			this.el.text({class:'game-popup-text',left:12,top:top,text:unit.get_def().name}); top += 16;
		}
	},
};
