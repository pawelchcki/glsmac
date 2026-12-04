return (i) => {
	let choices = null;
	const layout = #js_call('ui/world-layout','multiplayer',{width:i.ui.get_width(),role:false});
	i.popup.show({
		title: 'Multiplayer Setup', cancel_scope: 'multiplayer',
		width: layout.width,
		height: layout.height,
		generator: (body) => {
			body.text({
				class: 'popup-text',
				text: 'Select a service...',
				align: 'top center',
				top: 5,
			});
			choices = body.choicelist({
				left: 10,
				right: 10,
				top: 30,
				keyboard: true,
				itemclass: 'popup-list-button',
				itemheight: 19,
				itempadding: 1,
				items: [
					['simple_tcpip', 'Internet TCP/IP Connection for DirectPlay'],
					['ipx', 'IPX Connection for DirectPlay'],
					['modem', 'Modem Connection for DirectPlay'],
					['serial', 'Serial Connection for DirectPlay'],
					['hotseat', 'Hotseat/Play-by-Email'],
				],
			});
			choices.value = 'simple_tcpip';
		},
		buttons: [
			{
				style: {
					text: 'OK',
					align: 'left',
					is_ok: true,
				},
				onclick: (x) => {
					if (choices.value == 'hotseat') {
						i.settings.local.network_type = 'hotseat';
						i.popup.complete(); i.sliding.manager.select(4);
						i.sliding.show({title:'Hotseat/Email Game', entries:[
							['New Multiplayer Game',() => { i.steps.notimpl(i); }],
							['Multiplayer Scenario',() => { i.steps.notimpl(i); }],
							['Load Multiplayer Game',() => { i.steps.notimpl(i); }],
						]}); return true;
					}
					if (choices.value != 'simple_tcpip') { i.steps.notimpl(i); return true; }
					i.settings.local.network_type = choices.value;
					if (i.settings.local.network_type == 'simple_tcpip') {
						i.steps.multiplayer_role(i);
					} else {
						#include('hotseat')(i);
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
