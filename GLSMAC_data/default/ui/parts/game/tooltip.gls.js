// The tooltip belongs to the hovered control. Leaving or removing the control
// removes its overlay, including during a city or HUD rebuild.
return (node, ui, text, width, left, bottom) => {
	let panel = null;
	const clear = () => { if (panel != null) { panel.remove(); panel = null; } };
	node.on('mouseover', () => {
		clear();
		panel = ui.root.panel({align:'bottom left',left:left(),bottom:bottom(),width:width,height:14,
			zindex:0.98,background:'black',border:'white,1'});
		panel.text({align:'center',font:'arialnb.ttf:12',color:'white',text:text});
	});
	node.on('mouseout',clear); node.on('remove',clear);
	return clear;
};
