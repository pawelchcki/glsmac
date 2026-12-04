return (p, color) => {
	const frame = p.ui.root.panel({class:'default-panel',align:'bottom right',right:9,bottom:45,width:231,height:128,zindex:0.94});
	frame.widget({type:'minimap',left:0,top:0,right:0,bottom:0});
	const overlay = frame.panel({left:0,top:0,right:0,bottom:0});
	overlay.on('mousedown', (e) => { return true; }); overlay.on('mousescroll',(e) => { return true; });
	const mark = (city) => {
		overlay.clear();
		if (city != null) {
			const tile = city.get_tile(); const tm = p.game.get_tm();
			const width = tm.get_map_width(); const height = tm.get_map_height();
			const x = (tile.x + width / 2) % width;
			overlay.panel({left:2 + x * 219 / width,top:2 + tile.y * 116 / height,width:8,height:8,border:color + ',1'});
		}
	};
	return {mark:mark, close:() => { frame.remove(); }};
};
