return {
	init: (p) => {
		this.recenter_disabled = false; this.active = false;
		const data = p.create('Advanced Preferences', 498, 152, (body, finish) => {
			const toggle = body.button({class: 'game-popup-button', text: 'Zoom-to-base doesn\'t recenter map.', left: 8, right: 8, top: 16});
			this.toggle = toggle;
			toggle.on('click', () => { if (this.active) { toggle.active = !toggle.active; } return true; });
			const commit = () => { if (this.active) { this.recenter_disabled = toggle.active; finish(true); } };
			this.commit = commit;
			body.button({class: 'game-popup-button', text: 'OK', left: 8, right: 8, top: 65}).on('click', () => { commit(); return true; });
			body.button({class: 'game-popup-button', text: 'Cancel', left: 8, right: 8, top: 90}).on('click', () => { if (this.active) { finish(false); } return true; });
		});
		data.on_keydown = (e) => {
			if (this.active && e.modifiers == {} && e.code == 'ENTER') { this.commit(); return true; }
			return false;
		};
		return data;
	},
	on_show: () => { this.active = true; this.toggle.active = this.recenter_disabled; },
	on_hide: () => { this.active = false; },
};
