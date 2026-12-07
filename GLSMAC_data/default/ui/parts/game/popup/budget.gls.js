const income = #include('../../../../game/energy_income');
return (body, p, player) => {
	const column = (x) => { return body.panel({class:'game-popup-block',align:'top left',left:x,top:0,width:316,bottom:0}); };
	const summary = column(0); const city_pane = column(320);
	const heading = (pane,title) => { pane.text({class:'game-popup-text',align:'top center',top:1,text:#uppercase(title)}); };
	heading(summary,'Summary');
	const cities = [];
	for (base of p.game.get_bm().get_bases()) { if (base.get_owner().id == player.id) { cities :+ base; } }
	let cost = 0;
	for (city of cities) { for (facility of city.get_facilities(true)) { cost += facility.maintenance; } }
	const total = income.income(p.game,player.id);
	const summary_row = (label,value,y) => {
		summary.text({class:'game-popup-text',font:'arialnb.ttf:14',align:'top left',left:8,top:y,text:label});
		summary.text({class:'game-popup-text',font:'arialnb.ttf:14',align:'top right',right:8,top:y,text:#to_string(value)});
	};
	summary_row('ENERGY RESERVES',player.get_energy_state().credits,30);
	summary_row('TOTAL INCOME',total,58); summary_row('TOTAL MAINTENANCE',cost,72);
	const annual_loans = #is_defined(p.game.diplomacy) ? p.game.diplomacy.annual_loan_balance(player.id) : 0;
	summary_row('TOTAL LOAN',annual_loans,86);
	summary_row('NET INCOME',total - cost + annual_loans,114);
	const ledger = city_pane.scrollview({left:3,right:3,top:0,bottom:3,has_hscroll:false,vscroll_class:'default-scroll-v'});
	let y = 0;
	for (city of cities) {
		ledger.text({class:'game-popup-text',align:'top center',top:y,text:#uppercase(city.name + ' Budget')}); y += 26;
		let fees = 0;
		for (facility of city.get_facilities(true)) {
			ledger.text({class:'game-popup-text',font:'arialnb.ttf:14',left:4,top:y,text:facility.name});
			ledger.text({class:'game-popup-text',font:'arialnb.ttf:14',align:'top right',right:3,top:y,text:#to_string(facility.maintenance)});
			fees += facility.maintenance; y += 18;
		}
		ledger.text({class:'game-popup-text',font:'arialnb.ttf:14',left:4,top:y,text:'TOTAL COST: ' + #to_string(fees)}); y += 32;
	}
};
