return (i) => {
	const brief = () => {
		i.popup.show({title:'Dogpile on the Hive',width:620,height:180,
			generator:(body) => {
				body.text({class:'popup-text',align:'top center',top:16,text:'Chairman Yang and Colonel Santiago'});
				body.text({class:'popup-text',align:'top center',top:48,text:'Control as many objective bases as possible by M.Y. 2300.'});
			},buttons:[
				{style:{text:'OK',align:'left',is_ok:true},onclick:() => { i.glsmac.start_dogpile(); return true; }},
				{style:{text:'Cancel',align:'right',is_cancel:true},onclick:() => { i.popup.back(); return true; }},
			]});
	};
	const difficulty = () => {
		const entries = [];
		for (option of i.settings.global.rules.difficulty_levels) {
			const value = option + '';
			entries :+ [value,() => { i.settings.global.difficulty_level = value; brief(); }];
		}
		i.sliding.show({title:'Pick a difficulty level',entries:entries});
	};
	let browse = null;
	browse = (folder) => {
		const name = folder ? 'Dogpile.sc' : 'MP--2 PlayerA';
		let list = null;
		i.popup.show({title:'Load Scenario',width:440,height:270,
			generator:(body) => {
				list = body.choicelist({left:8,right:8,top:8,keyboard:true,itemclass:'popup-list-button',
					itemheight:21,itempadding:1,items:[['..','..'],[name,name]],value:name});
			},buttons:[
				{style:{text:'OK',is_ok:true,align:'left'},onclick:() => {
					if (list.value == '..') { i.popup.back(); }
					else if (folder) { difficulty(); } else { browse(true); }
					return true;
				}},
				{style:{text:'Cancel',is_cancel:true,align:'right'},onclick:() => { i.popup.back(); return true; }},
			]});
	};
	browse(false);
};
