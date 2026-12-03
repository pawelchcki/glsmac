return {
	init: (p) => {
		this.enabled = true;
		const data = p.create('Audio/Visual Preferences',400,110,(body,finish) => {
			this.button = body.button({class:'game-popup-button',top:14,left:20,right:20,text:'Voice On'});
			this.button.on('click',() => { this.draft = !this.draft; this.paint(); return true; });
			this.ok = body.button({class:'game-popup-button',text:'OK',top:65,left:201,right:20});
			this.ok.on('click',() => { finish(true); return true; });
			body.button({class:'game-popup-button',text:'Cancel',top:65,left:20,right:201}).on('click',() => { finish(false); return true; });
		});
		return data;
	},
	attach: (p,manager) => {
		this.announce = (tech,successors) => {
			if (!this.enabled || !#is_defined(p.glsmac) || #typeof(p.glsmac.research_voice) != 'Callable') { return; }
			let message = 'Our researchers have made a breakthrough. ' + tech + '.';
			if (#sizeof(successors) > 0) {
				message += ' Further research includes ';
				for (let i = 0; i < #sizeof(successors); i++) { if (i > 0) { message += ', '; } message += successors[i]; }
				message += '.';
			}
			p.glsmac.research_voice(message);
		};
		this.stop = () => { if (#is_defined(p.glsmac) && #typeof(p.glsmac.research_voice) == 'Callable') { p.glsmac.research_voice(''); } };
		this.open = () => {
			if (manager.is_shown()) { return; }
			this.draft = this.enabled; this.paint(); manager.show('research_voice',(applied) => {
				if (applied) { this.enabled = this.draft; if (!this.enabled) { this.stop(); } }
			});
		};
		manager.popups.research_voice.el.on('remove',() => { this.stop(); });
		p.modules.research_voice = this;
	},
	paint: () => { this.button.text = this.draft ? 'Voice On' : 'Voice Off'; },
};
