return {
	init: (p) => {
		this.active = false;
		const data = p.create('Monuments',655,300,(body,finish) => { this.body = body; this.finish = finish; });
		data.on_keydown = (e) => {
			if (this.active && e.modifiers == {} && (e.code == 'ENTER' || e.code == 'ESCAPE')) {
				this.finish(this.gallery ? 'close' : 'back'); return true;
			}
			return false;
		};
		return data;
	},
	set: (input) => {
		this.body.clear(); const gallery = input.gallery; this.gallery = gallery;
		const title = #uppercase(input.faction + ' Scientists Discover ' + input.name);
		this.headline = this.body.text({class:'game-popup-text',left:26,top:40,text:gallery ? 'MONUMENTS' : title});
		if (this.gallery) { this.body.text({class:'game-popup-text',left:26,top:92,text:title}); }
		this.button = this.body.button({class:'game-popup-button',align:'bottom right',right:4,bottom:3,width:200,height:20,text:gallery ? 'CLOSE' : 'BACK'});
		this.button.on('click',() => { if (this.active) { this.finish(this.gallery ? 'close' : 'back'); } return true; });
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
