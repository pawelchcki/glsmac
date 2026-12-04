// Dogpile's opening overlays belong to the revealed local seat.
return (p,seat) => {
	const popup = p.modules.popup;
	const show = (id,title,message,rows,accept) => {
		const close = () => { popup.clear(); };
		popup.set('commlink',{id:id,title:title,message:message,rows:rows,buttons:[{label:'OK',run:accept}],escape:close});
		popup.show('commlink');
	};
	if (seat.turn == 1) {
		const guide = p.root.window({class:'default-panel',align:'bottom left',left:18,bottom:23,width:614,height:115,
			header_height:0,zindex:0.93});
		guide.text({class:'game-popup-text',left:12,top:15,text:seat.slot == 1 ?
			'Speeder units can travel farther each turn than infantry.' : 'Use your Probe Team to conduct intelligence operations.'});
		const dismiss = () => { p.modules.dismiss_dogpile_guide = null; guide.remove(); };
		p.modules.dismiss_dogpile_guide = dismiss;
		guide.button({class:'popup-button',text:'CLOSE',left:6,right:8,bottom:0,height:20}).on('click',() => {
			dismiss(); return true;
		});
		guide.listen(p.game,'turn_status',(event) => {
			if (p.game.get_hotseat_handoff().covered) { dismiss(); }
		});
		return;
	}
	if (seat.turn != 2 || seat.slot != 0) { return; }
	let peer = null;
	for (player of p.game.get_players()) { if (player.get_faction().id == 'BELIEVERS') { peer = player; } }
	if (peer == null) { return; }
	const identity = peer.get_faction().identity;
	const leader = identity[4] + ' ' + identity[0] + ' of the ' + identity[2];
	const channel = #to_string(#random_int(1,10));
	let incoming = null;
	const confirm = (row) => {
		if (row == 2) { popup.clear(); p.modules.intelligence.open(peer.id, incoming); }
		else if (row == 1) { popup.clear(); }
		else {
			const title = identity[2] + ' - Obstinate';
			show('greeting',title,'Greetings to you, Chairman Yang.',[],(index) => {
				show('hostile_reply',title,'Nothing personal, Chairman.',[],() => { popup.clear(); });
			});
		}
	};
	incoming = () => {
		show('incoming','Communications Officer',leader + ' is hailing us on channel ' + channel + '.',
			['Yes, switch to main viewscreen.','No, close the channel.','Display faction leader profile.'],confirm);
	};
	incoming();
};
