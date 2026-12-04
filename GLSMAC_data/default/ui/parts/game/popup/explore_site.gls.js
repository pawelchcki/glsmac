const site = #include('../../../../game/event/explore_site');
const labels = {pod: 'Open Unity Pod', repair: 'Repair unit', upgrade: 'Upgrade morale'};
return {
	init: (p) => {
		this.active = false; this.generation = 0;
		const data = p.create(' ', 400, 170, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		return data;
	},
	attach: (p, manager) => {
		const show = (unit) => {
			if (manager.is_shown() || unit.owner != p.game.get_player().id || p.game.is_turn_complete(unit.owner)) { return; }
			const choices = site.choices(unit); if (#sizeof(choices) == 0) { return; }
			const tile = unit.get_tile();
			const request = {unit_id: unit.id + 0, x: tile.x + 0, y: tile.y + 0, turn: p.game.get_turn() + 0};
			manager.set('explore_site', {choices: choices, name: tile.features.unity_pod ? 'Unity Pod' : 'Monolith'});
			manager.show('explore_site', (choice) => {
				if (#typeof(choice) == 'String') { request.choice = choice; p.game.event('explore_site', request); }
			});
		};
		const el = #is_defined(manager.owner) ? manager.owner : manager.popups.explore_site.el;
		el.listen(p.game, 'unit_select', (e) => { show(e.unit); });
		el.listen(p.game, 'site_arrival', (e) => { show(e.unit); });
	},
	set: (input) => {
		this.body.clear(); this.header.text = input.name; this.generation = this.generation + 1;
		const generation = this.generation; let top = 12;
		for (entry of input.choices) {
			const choice = entry + '';
			const button = this.body.button({class: 'game-popup-button', text: labels[choice], top: top, left: 12, right: 12});
			button.on('click', () => { if (this.active && this.generation == generation) { this.finish(choice); } return true; }); top += 34;
		}
		this.body.button({class: 'game-popup-button', text: 'Leave', top: top, left: 12, right: 12}).on('click', () => {
			if (this.active && this.generation == generation) { this.finish(false); } return true;
		});
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; },
};
