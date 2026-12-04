return (i) => {
	let choices = null;
	const layout = #js_call('ui/world-layout','multiplayer',{width:i.ui.get_width(),role:true});
	i.popup.show({
		title: 'Host or Join Session', cancel_through: 'multiplayer',
		width: layout.width,
		height: layout.height,
		generator: (body) => {
			body.text({class:'popup-text', text:'Would you like to host a new game or join an existing one?',
				left:8,right:8,top:2,font:'arialnb.ttf:14'});
			choices = body.choicelist({
				left: 10,
				right: 10,
				top: 39,
				keyboard: true,
				itemclass: 'popup-list-button',
				itemheight: 19,
				itempadding: 1,
				items: [
					['server', 'Host'],
					['client', 'Join'],
				],
			});
			choices.value = 'server';
		},
		buttons: [
			{
				style: {
					text: 'OK',
					align: 'left',
					is_ok: true,
				},
				onclick: (x) => {
					i.settings.local.network_role = choices.value;
					if (i.settings.local.network_role == 'server') {
						i.steps.multiplayer_host(i);
					} else {
						i.steps.multiplayer_join(i);
					}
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
