const roster = ['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'];
return (i,editing) => {
	if (!#is_defined(i.glsmac.game) || #typeof(i.glsmac.game.list_scenarios) != 'Callable') { i.steps.notimpl(i); return; }
	i.glsmac.init(); i.settings.local.game_mode = 'single'; i.settings.local.network_type = 'none';
	const stock = [{folder:'1Explore',file:'Explore.SC',id:'explore',title:'Explore & Expand',brief:'Explore the local Mind Worms and found a base with a Colony Pod.'},
		{folder:'3Conquer',file:'Conquer.SC',id:'conquer',title:'Conquer',brief:'Capture both Gaian bases before the scenario deadline.'}];
	const launch = (row) => {
		i.popup.show({title:row.title,width:620,height:205,
			generator:(body) => { body.text({class:'popup-text',align:'top center',top:36,text:row.brief}); },
			buttons:[{style:{text:'OK',align:'center',is_ok:true},onclick:() => {
				i.settings.global.map.type = 'custom'; i.settings.global.map.size_x = 48; i.settings.global.map.size_y = 48;
				i.settings.local.player_name = 'Santiago';
				i.set_editor_on_start(editing);
				i.glsmac.start_game('SPARTANS',null,{factions:roster,human_slot:4,random_human:false,stock_scenario:row.id});
				return true;
			}}]});
	};
	let browse = null;
	browse = (folder) => {
		const items = [['..','..']]; let selected = '..';
		if (folder == null) {
			for (row of stock) { items :+ [row.folder,row.folder]; }
			for (name of i.glsmac.game.list_scenarios()) { items :+ ['file/' + name,name]; }
		} else { items :+ [folder.file,folder.file]; selected = folder.file; }
		let choices = null;
		i.popup.show({title:'Load Scenario',cancel_through:folder == null ? 'scenario_menu' : '',width:620,height:355,generator:(body) => {
			const list = body.scrollview({left:10,right:10,top:12,bottom:28,has_hscroll:false,vscroll_class:'default-scroll-v'});
			choices = list.choicelist({left:0,right:20,top:0,height:#sizeof(items)*23,keyboard:true,itemclass:'popup-list-button',itemheight:22,itempadding:1,items:items});
			choices.value = selected;
			const filename = body.text({class:'popup-panel-text',align:'bottom left',left:14,bottom:3,text:selected});
			choices.on('select',(e) => { for (item of items) { if (item[0] == e.value) { filename.text = item[1]; } } return true; });
		},buttons:[
			{style:{text:'OK',align:'left',is_ok:true},onclick:() => {
				const name = choices.value;
				if (name == '..') { i.popup.back(); return true; }
				if (folder != null) { launch(folder); return true; }
				for (row of stock) { if (row.folder == name) { browse(row); return true; } }
				for (file of i.glsmac.game.list_scenarios()) { if ('file/' + file == name) {
					try { i.set_editor_on_start(editing); i.glsmac.load_scenario(file); }
					catch { : (err) => { i.set_editor_on_start(false); i.popup.error(err.reason); } }
					return true;
				} }
				return true;
			}},
			{style:{text:'Cancel',align:'right',is_cancel:true},onclick:() => { i.popup.back(); return true; }},
		]});
	};
	browse(null);
};
