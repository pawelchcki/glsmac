const psych = #include('../../../../../../game/base_psych');
return {
	init: (p) => {
		this.game = p.game; this.el = p.area.panel({class:'base-screen-middle-area'});
	},
	set: (data) => {
		this.el.clear();
		const mood = psych(data.base);
		const renders = this.game.get_bm().get_pop_renders(data.base.get_owner());
		let left = 2;
		for (pop of data.base.get_pops()) {
			const role = pop.get_type(); const images = renders[role];
			if (#is_defined(images) && #sizeof(images) > 0) {
				const variant = #is_defined(images[pop.variant]) ? pop.variant : 0;
				this.el.surface({background:images[variant],left:left,top:2,width:30,height:38});
				left += 30; if (left > 225) { break; }
			}
		}
		this.el.text({class:'base-screen-frame-text', left:264, top:12, text:'UNMODIFIED'});
		let top = 44;
		for (step of [['Inhabitants',mood.drones],['Unmodified',mood.unmodified],['Police',mood.after_police]]) {
			this.el.text({class:'base-screen-frame-text',left:15,top:top,text:step[0] + ': ' +
				#to_string(mood.workers - step[1]) + ' workers, ' + #to_string(step[1]) + ' drones'}); top += 18;
		}
		for (row of [['Talents', mood.talents], ['Drones', mood.drones], ['Police suppression', mood.police],
			['Facility and project suppression', mood.facilities]]) {
			this.el.text({class:'base-screen-frame-text', left:15, top:top, text:row[0] + '  ' + #to_string(row[1])});
			top += 18;
		}
	},
};
