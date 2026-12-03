return {
	init: (p) => {
		const data = p.create('Our researchers have made a breakthrough!', 550, 210, (body, finish) => {
			this.body = body; this.finish = finish; this.modules = p.modules;
		});
		data.on_keydown = (e) => {
			if (e.modifiers == {} && (e.code == 'ENTER' || e.code == 'ESCAPE')) { this.finish(true); return true; }
			return false;
		};
		return data;
	},
	set: (input) => {
		this.body.clear();
		this.body.text({class: 'game-popup-text', left: 18, top: 16, text: #uppercase(input.name)});
		if (#sizeof(input.successors) > 0) {
			this.body.text({class: 'game-popup-text', left: 18, top: 54, text: 'Technologies'});
			let y = 81;
			for (name of input.successors) {
				this.body.text({class: 'game-popup-text', left: 25, top: y, text: name}); y += 20;
			}
		}
		if (#is_defined(this.modules.research_voice)) {
			this.body.button({class:'game-popup-button',text:'Play Voice',bottom:8,left:12,width:115})
				.on('click',() => { this.modules.research_voice.announce(input.name,input.successors); return true; });
		}
		this.body.button({class: 'game-popup-button', text: 'OK', align: 'bottom center', bottom: 8, width: 140})
			.on('click', () => { this.finish(true); return true; });
	},
};
