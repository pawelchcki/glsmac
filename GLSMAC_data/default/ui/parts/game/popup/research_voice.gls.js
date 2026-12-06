return {
	init: (p) => {
		if (!#is_defined(this.enabled)) { this.enabled = true; }
		const data = p.create('Audio/Visual Preferences',400,166,(body,finish) => {
			this.button = body.button({class:'game-popup-button',top:14,left:20,right:20,text:'Voice On'});
			this.button.on('click',() => { this.draft = !this.draft; this.paint(); return true; });
			this.sfx = body.button({class:'game-popup-button',top:43,left:20,right:20,text:'Sound Effects On'});
			this.sfx.on('click',() => { this.effects = !this.effects; this.paint(); return true; });
			this.music = body.button({class:'game-popup-button',top:72,left:20,right:20,text:'Music On'});
			this.music.on('click',() => { this.music_on = !this.music_on; this.paint(); return true; });
			this.ok = body.button({class:'game-popup-button',text:'OK',top:122,left:201,right:20});
			this.ok.on('click',() => { finish(true); return true; });
			body.button({class:'game-popup-button',text:'Cancel',top:122,left:20,right:201}).on('click',() => { finish(false); return true; });
		});
		return data;
	},
	attach: (p,manager) => {
		if (!#is_defined(this.enabled)) { this.enabled = true; }
		let fallback = null;
		this.announce = (tech,successors) => {
			if (!this.enabled || !#is_defined(p.glsmac) || #typeof(p.glsmac.research_voice) != 'Callable') { return; }
			let message = 'Our researchers have made a breakthrough. ' + tech + '.';
			if (#sizeof(successors) > 0) {
				message += ' Further research includes ';
				for (let i = 0; i < #sizeof(successors); i++) { if (i > 0) { message += ', '; } message += successors[i]; }
				message += '.';
			}
			if (fallback != null) { fallback.stop(); }
			if (p.glsmac.research_voice(message) == false && tech == 'Applied Physics') {
				if (fallback == null) { fallback = p.root.sound({sound:'sounds/applied-physics.wav',voice:true}); }
				fallback.play();
			}
		};
		this.stop = () => {
			if (fallback != null) { fallback.stop(); }
			if (#is_defined(p.glsmac) && #typeof(p.glsmac.research_voice) == 'Callable') { p.glsmac.research_voice(''); }
		};
		this.open = () => {
			if (#is_defined(p.modules.preferences)) { return p.modules.preferences.open('audio'); }
			if (manager.is_shown()) { return; }
			this.music_on = !#is_defined(p.glsmac) || #typeof(p.glsmac.music_enabled) != 'Callable' || p.glsmac.music_enabled();
			this.effects = !#is_defined(p.glsmac) || #typeof(p.glsmac.sfx_enabled) != 'Callable' || p.glsmac.sfx_enabled();
			if (#typeof(manager.mount) == 'Callable') { manager.mount('research_voice'); }
			this.draft = this.enabled; this.paint(); manager.show('research_voice',(applied) => {
				if (applied) {
					if (#is_defined(p.glsmac) && #typeof(p.glsmac.music_enabled) == 'Callable') { p.glsmac.music_enabled(this.music_on); }
					if (#is_defined(p.glsmac) && #typeof(p.glsmac.sfx_enabled) == 'Callable') { p.glsmac.sfx_enabled(this.effects); }
					this.enabled = this.draft; if (!this.enabled) { this.stop(); } }
			});
		};
		const owner = #is_defined(manager.owner) ? manager.owner : manager.popups.research_voice.el;
		owner.on('remove',() => { this.stop(); });
		p.modules.research_voice = this;
	},
	paint: () => { this.music.text=this.music_on ? 'Music On' : 'Music Off'; this.sfx.text = this.effects ? 'Sound Effects On' : 'Sound Effects Off'; this.button.text = this.draft ? 'Voice On' : 'Voice Off'; },
};
