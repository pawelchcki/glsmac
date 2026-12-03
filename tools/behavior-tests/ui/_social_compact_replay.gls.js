const behavior = #include('./_behavior');
const boundary = #include('./_ui_mocks');
behavior.scenario('compact Social Engineering allocation controls', () => {
	const fixture = #include('./_research_fixture')(false);
	const game = boundary.events();
	game.get_player = () => { return fixture.owner; };
	game.get_turn = fixture.game.get_turn; game.is_started = fixture.game.is_started;
	game.is_turn_complete = fixture.game.is_turn_complete;
	game.event = (name, data) => {
		fixture.command(name, data);
		const result = {name: name, caller: fixture.owner.id, success: true}; result.data = data;
		game.emit('event_result', result);
	};
	const view = boundary.display();
	view.ui.get_width = () => { return 800; }; view.ui.get_height = () => { return 600; };
	const p = {modules: {bottom_bar: {height: 256}, menu: {close_all: () => {}}}};
	p.ui = view.ui; p.root = view.root; p.game = game;
	const manager = #include('../default/ui/parts/game/popup/popup');
	p.modules.popup = manager;
	manager.available_popups = ['social_engineering']; manager.no_sliding = true; manager.init(p);
	const panel = manager.popup_defs.social_engineering;
	for (step of __STEPS__) {
		if (step.action == 'e') { test.assert(view.root.emit('keydown', {code: 'E', modifiers: {}})); }
		if (#typeof(step.action) == 'Array') {
			test.assert(manager.is_shown());
			let hit = null;
			for (node of panel.body.children) {
				if (node.kind == 'button' && node.left <= step.action[0] && step.action[0] < node.left + node.width &&
					node.top <= step.action[1] && step.action[1] < node.top + node.height) {
					test.assert(hit == null); hit = node;
				}
			}
			test.assert(hit != null, 'Original click missed the candidate control at ' + step.id); hit.emit('click', {});
		}
		test.assert(manager.is_shown() == (step.view != 'map'));
		if (manager.is_shown()) { test.assert(panel.tour == (step.view == 'tour')); }
		let rates = fixture.owner.get_social_allocation(); let locked = false;
		if (step.view == 'social') {
			test.assert(rates == panel.draft.allocation, 'Native allocation disagrees with social controls');
			const names = ['ECONOMY', 'PSYCH', 'LABS'];
			for (let i = 0; i < 3; i++) {
				view.find('text', 'text', names[i] + ' ' + #to_string(rates[i]) + '%');
			}
			const lock = view.find('button', 'id', 'social-labs-lock');
			test.assert(lock.left == 366 && lock.top == 571 && lock.width == 24 && lock.height == 14);
			locked = lock.text == 'X';
		}
		#print('SOCIAL_CHECK|' + step.id + '|' + #to_string(rates[0]) + '|' + #to_string(rates[1]) + '|' +
			#to_string(rates[2]) + '|' + #to_string(locked));
	}
	view.root.remove();
});
