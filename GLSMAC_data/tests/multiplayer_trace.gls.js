const behavior = #include('./_behavior');
const mocks = #include('./_ui_mocks');
behavior.scenario('Multiplayer title, transport, roles, local seats and two failed TCP attempts', () => {
	const view = mocks.display(); const i = {glsmac:{config:{},reset:() => {},exit:() => {}}};
	i.root = view.root;
	i.ui = view.ui; i.glsmac.ui = i.ui; i.ui.get_width = () => { return 1024; };
	i.settings = {global:{},local:{account:{}}}; i.steps = {};
	i.glsmac.init = () => {}; i.glsmac.deinit = () => {}; i.glsmac.tcp_address_entry = false;
	i.glsmac.game = mocks.events(); i.glsmac.game.get_settings = () => { return i.settings; };
	let attempts = 0;
	i.glsmac.connect = () => {
		attempts++; const connection = mocks.events();
		connection.open = (callback) => {}; connection.close = () => {}; return connection;
	};
	for (name of ['type','role','host','join','lobby']) {
		i.steps['multiplayer_' + name] = #include('../default/ui/parts/mainmenu/steps/multiplayer_' + name);
	}
	i.sliding = #include('../default/ui/parts/mainmenu/sliding')(i);
	i.popup = #include('../default/ui/parts/mainmenu/popup')(i);
	const manager = #include('../default/ui/parts/mainmenu/manager')('sliding',i.sliding);
	manager.register('popup',i.popup); manager.data_stack = [];
	const settle = () => {
		for (let n = 0; n < 20; n++) { for (t of view.timers) { if (t.running) { t.tick(); } } }
	};
	const menu = (text) => { view.find('button','text',text).emit('mousedown',{}); settle(); };
	const button = (text) => { view.find('button','text',text).emit('click',{}); settle(); };
	const first = (kind) => { const live = view.live(kind); return live[0]; };
	const select = (value) => { const list = first('choicelist'); list.value = value; };
	const sample = (name) => {
		const windows = view.live('window'); const caption = #sizeof(windows) == 1 ? #uppercase(windows[0].title) : null;
		const texts = []; for (t of view.live('text')) { texts :+ #uppercase(t.text); }
		const buttons = []; const active = []; const entries = []; const fields = [];
		for (b of view.live('button')) {
			buttons :+ #uppercase(b.text);
			if (b.class == 'menublock-item-active') { active :+ #uppercase(b.text); }
		}
		for (list of view.live('choicelist')) {
			for (row of list.items) {
				entries :+ #uppercase(row[1]); if (row[0] == list.value) { active :+ #uppercase(row[1]); }
			}
		}
		for (field of view.live('input')) { fields :+ field.value + ''; }
		const size = #sizeof(windows) == 1 ? [windows[0].width,windows[0].height] : [];
		#print('MP_UI ' + #json_text_exact([name,caption,texts,buttons,active,entries,fields,size]));
	};
	#include('../default/ui/parts/mainmenu/steps/main')(i); settle(); sample('title');
	menu('Multiplayer'); sample('transport');
	first('window').emit('keydown',{code:'END',modifiers:{}}); sample('transport-end');
	button('OK'); sample('role'); select('client'); sample('selected-join');
	button('Cancel'); sample('cancel');
	menu('Multiplayer'); sample('reopen'); select('hotseat'); sample('selected-hotseat');
	button('OK'); sample('hotseat'); first('area').emit('keydown',{code:'ESCAPE',modifiers:{}}); settle(); sample('escape');
	for (role of ['host','join']) {
		menu('Multiplayer'); button('OK');
		if (role == 'join') { select('client'); }
		button('OK'); const fields = view.live('input'); sample(role + '-form');
		fields[0].value = role == 'host' ? 'Trace Session' : 'Trace Guest'; sample(role + '-first-name');
		if (role == 'host') { fields[1].value = 'Trace Host'; sample('host-both-names'); }
		button('OK'); i.connection.emit('error',{message:'provider unavailable'}); settle();
		if (role == 'join') {
			sample('not-found'); button('Try Again'); test.assert(attempts == 3);
			i.connection.emit('error',{message:'provider unavailable'}); settle(); sample('after-retry'); button('OK');
		}
		sample(role + '-returned');
	}
	test.assert(attempts == 3 && i.settings.local.player_name == 'Trace Guest');
	view.root.remove();
});
