const landmarks = ['Garland Crater','Mount Planet','Monsoon Jungle','Uranium Flats','New Sargasso','The Ruins','Great Dunes',
	'Freshwater Sea','Sunny Mesa','Nessus Canyon','Geothermal Shallows','Pholus Ridge','Borehole Cluster','Manifold Nexus'];
return {
	init:(p) => {
		const data = p.create('Scenario Editor',490,205,(body,finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text; return data;
	},
	set:(data) => {
		this.body.clear(); const activate = data.mode == 'activate';
		this.header.text = activate ? 'Scenario Editor' : 'Select Natural Landmark to ' + (data.mode == 'place' ? 'Place' : 'Remove');
		let selected = 0;
		const buttons = [];
		if (activate) {
			this.body.text({class:'game-popup-text',left:18,top:45,text:data.enabled ? 'Deactivate Scenario Editor?' : 'Activate Scenario Editor?'});
		} else {
			for (let i = 0; i < #sizeof(landmarks); i++) {
				const index = i + 0;
				const item = this.body.button({class:'game-popup-button',text:landmarks[i],left:4 + (i / 7) * 240,width:237,top:4 + (i % 7) * 22,active:i == 0});
				buttons :+ item;
				if (index == 4) {
					item.on('click',() => { buttons[selected].active = false; selected = index; item.active = true; return true; });
				} else { item.color = 'black'; }
			}
		}
		this.body.button({class:'game-popup-button',text:'OK',top:172,left:4,width:236,is_ok:true}).on('click',() => {
			if (activate || selected == 4) { this.finish(true); } return true;
		});
		this.body.button({class:'game-popup-button',text:'Cancel',top:172,left:244,width:236,is_cancel:true}).on('click',() => { this.finish(false); return true; });
	},
};
