return (i) => {

	let parts = {};

	let game_starting = false;

	const sections = [
		'game_settings',
		'players',
		'chat',
		'custom_game_options',
	];
	let cleanups = [];

	let countdown_timer = null;

	i.popup.show({
		title: 'Multiplayer Setup', cancel_through: 'multiplayer',
		width: 800,
		height: 600,
		generator: (body, lobby) => {

			let pending_messages = [];
			const message = (text) => {
				if (#is_defined(parts.chat)) {
					parts.chat.add_message(text);
				} else {
					pending_messages :+text;
				}
			};

			body.listen(i.glsmac.game, 'chat_message', (e) => {
				message(e.player.name + ': ' + e.text);
			});

			i.connection = i.glsmac.connect();

			let opened = false;
			const f_error = (e) => {
				if (#is_defined(i.connection)) {
					if (!opened && i.glsmac.tcp_address_entry == false && !#is_defined(i.glsmac.config.host) && !#is_defined(i.glsmac.config.join)) {
						i.connection = #undefined;
						if (i.settings.local.network_role == 'server') { i.popup.back(); }
						else {
							i.popup.show({title:'Game Not Found',width:502,height:102,cancel_through:'multiplayer',
								generator:(pane) => { pane.text({class:'popup-text',text:'No game was found.',align:'center'}); },
								buttons:[
									{style:{text:'Try Again',align:'left'},onclick:() => { i.popup.complete(); return true; }},
									{style:{text:'OK',align:'right',is_ok:true},onclick:() => { i.popup.back(); return true; }},
								]});
						}
						return;
					}
					i.connection.close();
					i.connection = #undefined;
					i.popup.error(e.message, () => {
						i.popup.back();
					});
				}
			};

			const f_start_game = () => {
				game_starting = true; // keep connection open
				i.popup.hide();
				i.glsmac.start_game();
			};

			body.listen(i.connection, 'error', f_error);
			body.listen(i.connection, 'connect', (e) => {
				//#print('CONNECTED');
				//#print(e);
			});
			body.listen(i.connection, 'disconnect', (e) => {
				if (#is_defined(i.connection)) {
					i.connection = #undefined;
					i.popup.back();
					if (e.reason == '') {
						e.reason = 'Connection lost';
					}
					i.popup.error(e.reason);
				}
			});
			let state_listen_id = 0;
			state_listen_id = body.listen(i.connection, 'game_state', (e) => {
				body.unlisten(state_listen_id); // only initial state was needed
				switch (e.state) {
					case 'lobby': {
						// nothing
						break;
					}
					case 'initializing': {
						f_error({
							message: 'Server is initializing, try again later',
						});
						break;
					}
					case 'running': {
						f_start_game();
						break;
					}
					default: {
						f_error({
							message: 'Unexpected game state: ' + e.state,
						});
					}
				}
			});
			body.listen(i.connection, 'player_join', (e) => {
				message(e.player.name + ' joined the game.');
			});
			body.listen(i.connection, 'player_leave', (e) => {
				message(e.player.name + ' left the game.');
			});

			let countdown_value = 0;

			i.connection.open(() => {
				opened = true;

				const ii = i + {
					start_countdown: () => {
						if (countdown_timer == null) {
							countdown_value = 3;
							message('All players are ready. Starting game in ' + #to_string(countdown_value) + ' seconds...');
							countdown_timer = body.timer(3 * 1000, () => {
								countdown_timer = null;

								f_start_game();

								return false;
							});
						}
					},
					stop_countdown: () => {
						if (countdown_timer != null) {
							countdown_timer.stop();
							countdown_timer = null;
						}
					},
					chat_message: message,
					make_section: (title, properties, generator, cleanup) => {
						let section = body.panel({
							class: 'popup-panel',
						} + properties);
						if (#is_defined(title)) {
							section.panel({
								class: 'popup-panel-header',
							}).text({
								class: 'popup-panel-header-text',
								text: title,
							});
						}
						let cls = 'popup-panel-body';
						if (!#is_defined(title)) {
							cls += '-noheader';
						}
						let inner = section.panel({
							class: cls,
						});
						generator(inner, this);
						if (#is_defined(cleanup)) {
							cleanups :+cleanup;
						}
						return section;
					},
				};

				for (section of sections) {
					parts[section] = #include('multiplayer_lobby/' + section)(ii);
				}
				for (text of pending_messages) {
					parts.chat.add_message(text);
				}
				pending_messages = [];

			});
		},
		destructor: () => {
			for (cleanup of cleanups) {
				cleanup();
			}
			if (!game_starting) {
				if (#is_defined(i.connection)) {
					i.connection.close();
					i.connection = #undefined;
				}
			}
		},
	});

};
