return {
	init: (p) => {
		const data = p.create('OPERATIONS DIRECTOR', 482, 126, (body, finish) => {
			body.text({class: 'game-popup-text', top: 4, text: 'Some of our units have not yet moved this turn.'});
			body.text({class: 'game-popup-text', top: 25, text: 'Do you really want to end the turn now?'});
			const cancel = body.button({class: 'game-popup-button', top: 49, text: 'Cancel.'});
			const yes = body.button({class: 'game-popup-button', top: 71, text: 'Yes, end the turn.'});
			this.select = (value) => { yes.active = value; cancel.active = !value; };
			cancel.on('click', () => { this.select(false); return true; });
			yes.on('click', () => { this.select(true); return true; });
			this.submit = () => { finish(yes.active); return true; };
			body.button({class: 'game-popup-button', top: 101, text: 'OK', is_ok: true}).on('click', this.submit);
		});
		data.on_keydown = (e) => {
			if (e.modifiers != {}) { return false; }
			if (e.code == 'ENTER') { return this.submit(); }
			if (e.code == 'UP' || e.code == 'DOWN') { this.select(e.code == 'DOWN'); return true; }
			return false;
		};
		return data;
	},
	on_show: () => { this.select(false); },
};
