return {
	init: (p) => {
		this.game = p.game;
		this.el = p.area.panel({class:'base-screen-middle-area'});
		this.names = this.el.panel({left:8,right:8,top:163,bottom:0});
		this.map = this.el.panel({left:21, right:22, top:24, height:118, background:'rgb(12,26,27)'});
		this.summary = this.el.text({class:'base-screen-frame-text-important',left:8,top:2});
		this.expense = this.el.text({class:'base-screen-frame-text',left:8,top:151});
		this.police = this.el.text({class:'base-screen-frame-text',right:8,top:151});
	},
	set: (data) => {
		if (#typeof(data.base.get_unit_support) != 'Callable') { return; }
		const report = data.base.get_unit_support();
		this.summary.text = 'Forces Supported: ' + #to_string(#sizeof(report.units));
		this.expense.text = 'Mineral support: ' + #to_string(report.minerals);
		this.police.text = 'Military police: ' + #to_string(report.police);
		this.names.clear(); let left = 0;
		for (unit of report.units) {
			this.names.text({class:'base-screen-frame-text',left:left,top:0,text:unit.get_def().name}); left += 88;
		}
		this.map.clear();
		for (let x = 0; x < 355; x += 16) { this.map.surface({top:0,bottom:0,left:x,width:1,background:'rgb(32,59,48)'}); }
		for (let y = 0; y < 118; y += 12) { this.map.surface({left:0,right:0,top:y,height:1,background:'rgb(32,59,48)'}); }
		const tm = this.game.get_tm(); const width = tm.get_map_width(); const height = tm.get_map_height();
		const center = data.base.get_tile();
		for (unit of report.units) {
			const tile = unit.get_tile(); const dx = (tile.x - center.x + width + width / 2) % width - width / 2;
			const px = 177 + dx * 350 / width; const py = 60 + (tile.y - center.y) * 114 / height;
			if (py >= 0 && py <= 114) { this.map.surface({left:px,top:py,width:3,height:3,background:'rgb(128,184,184)'}); }
		}
		this.map.surface({left:175,top:58,width:5,height:5,background:'rgb(128,222,144)'});
	},
};
