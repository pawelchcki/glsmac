// Lay out the active research card between its prerequisite and dependent columns.
return (body,p,input,active) => {
	const compact = p.ui.get_height() <= 600;
	const graph = body.panel({left:0,right:0,top:compact ? 57 : 172,height:compact ? 195 : 161});
	const draw = (id) => {
		input.diagram = id; graph.clear();
		const entry = input.rules[id];
		const card = graph.panel({class:'game-popup-block',left:221,top:0,width:compact ? 198 : 196,bottom:0});
		card.text({class:'game-popup-text',align:'top center',top:5,text:#uppercase(entry.name)});
		const cats = ['EXPLORE','DISCOVER','BUILD','CONQUER'];
		const category = p.game.technologies.category(id);
		if (category >= 0 && category < 4) {
			card.text({class:'game-popup-text',align:'top center',top:25,text:cats[category] + (entry.prerequisites == [(0 - 1),(0 - 1)] ? ' 1' : '')});
		}
		for (side of [false,true]) {
			const links = [];
			for (other of input.rules) {
				const adjacent = side ? other.prerequisites : entry.prerequisites;
				const match = side ? id : other.id;
				if (adjacent[0] == match || adjacent[1] == match) { links :+ other; }
			}
			const count = #sizeof(links);
			if (count > 0) {
				const height = compact ? 195 : 161;
				const visible = #min(3,count); const start = #max(0,(height - visible * 56 + 17) / 2 + (compact ? 8 : 0));
				const col = graph.scrollview({left:side ? 446 : 2,top:start,width:190,bottom:0,has_hscroll:false,vscroll_class:'default-scroll-v'});
				let y = 0;
				for (other of links) {
					const dest = other.id + 0;
					const b = col.button({class:'game-popup-button',left:0,top:y,width:190,height:40,text:other.name});
					b.on('click',() => { if (active()) { draw(dest); } return true; }); y += 56;
				}
				const x = side ? 417 : 192;
				const rail = side ? x + 23 : x + 5;
				graph.surface({left:rail,top:start + 20,width:1,height:(visible - 1) * 56 + 1,background:'rgb(130,152,145)'});
				graph.surface({left:x,top:height / 2,width:29,height:1,background:'rgb(130,152,145)'});
			}
		}
	};
	draw(input.diagram);
};
