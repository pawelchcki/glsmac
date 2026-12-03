return {
	validate: (e) => {
		if (e.caller != 0) { return 'Only the host can schedule planetary climate events'; }
		const d = e.data;
		if (#typeof(d.pending) != 'Int' || d.pending < (0-1) || d.pending > 1 || #typeof(d.threshold) != 'Int' || d.threshold < 1 ||
			#typeof(d.progress) != 'Int' || d.progress < 0 || d.progress >= d.threshold || #typeof(d.increment) != 'Int' ||
			d.increment < 1 || #typeof(d.sunspots) != 'Int' || d.sunspots < 0 || d.sunspots > 2147483647 ||
			d.threshold > 2147483647 || d.increment > 2147483647) { return 'Invalid planetary schedule'; }
	},
	apply: (e) => {
		const tm = e.game.get_tm();
		const previous = tm.get_climate();
		const data = e.data;
		tm.schedule_climate(data.pending,data.progress,data.increment,data.threshold,data.sunspots);
		if (data.sunspots > 0 && previous.sunspots == 0) { e.game.trigger('solar_flare',{duration:data.sunspots}); }
		return {old:previous,expected:tm.get_climate()};
	},
	rollback: (e) => {
		if (e.game.get_tm().get_climate() != e.applied.expected) { throw Error('Planetary schedule has advanced'); }
		const old = e.applied.old;
		e.game.get_tm().schedule_climate(old.pending,old.progress,old.increment,old.threshold,old.sunspots);
	},
};
