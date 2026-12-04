return (i) => {
	const local_search = i.glsmac.tcp_address_entry == false;
	let l_address = null;
	let l_yourname = null;
	let settings = i.glsmac.game.get_settings();
	let account = settings.local.account;
	i.popup.show({
		title: 'Join Multiplayer Game',
		width: 502,
		height: local_search ? 114 : 137,
		generator: (body) => {
			if (!local_search) {
			body.text({
				class: 'popup-text',
				text: 'Enter address:',
				align: 'left',
				top: 13,
				left: 15,
			});
			l_address = body.input({
				class: 'popup-input',
				top: 12,
				left: 150,
				width: 310,
				value: account.remote_address,
			});
			}
			body.text({
				class: 'popup-text',
				text: 'Enter your name:',
				align: 'left',
				top: local_search ? 13 : 40,
				left: 15,
			});
			l_yourname = body.input({
				class: 'popup-input',
				top: local_search ? 12 : 39,
				left: 150,
				width: 310,
				value: local_search ? '' : account.player_name,
			});
		},
		buttons: [
			{
				style: {
					text: 'OK',
					align: 'left',
					is_ok: true,
				},
				onclick: (x) => {
					if (!local_search) { account.remote_address = #trim(l_address.value); }
					account.player_name = #trim(l_yourname.value);
					if (!local_search && account.remote_address == '') {
						i.popup.error('Enter address!');
						return true;
					}
					if (account.player_name == '') {
						i.popup.error('Enter your name!');
						return true;
					}
					settings.local.remote_address = local_search ? '127.0.0.1' : account.remote_address;
					settings.local.player_name = account.player_name;
					i.steps.multiplayer_lobby(i);
					return true;
				},
			},
			{
				style: {
					text: 'Cancel',
					align: 'right',
					is_cancel: true,
				},
				onclick: (x) => {
					i.popup.back();
					return true;
				},
			},
		],
	});
};
