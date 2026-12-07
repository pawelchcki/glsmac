return (frame,record,ok,cancel) => {
	frame.align = 'top left'; frame.left = 163; frame.top = 181;
	frame.text({class:'popup-header-text',align:'top center',top:9,text:'DIFFICULTY LEVEL: ' + #uppercase(record.difficulty)});
	const detail = frame.panel({class:'game-popup-block',left:141,top:32,width:328,height:43});
	detail.text({class:'popup-panel-text',align:'top center',top:4,text:#uppercase(record.leader)});
	detail.text({class:'popup-panel-text',align:'top center',top:21,text:'MISSION YEAR ' + #to_string(record.year)});
	frame.button({class:'popup-button',text:'OK',left:11,top:202,width:223,height:20}).on('click',() => { ok(); return true; });
	frame.button({class:'popup-button',text:'Cancel',left:238,top:202,width:223,height:20}).on('click',() => { cancel(); return true; });
};
