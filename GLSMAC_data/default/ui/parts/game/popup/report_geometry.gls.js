// Lay out the large production report inside the game popup. All coordinates
// passed to child nodes are relative to their owning panel.
return (popup, definition, ui, title) => {
	const geometry = #js_call('ui/world-layout','reportLayout',{width:ui.get_width(),height:ui.get_height()});
	popup.el.align = 'top left'; popup.el.left = geometry.title.left - 3;
	popup.el.top = geometry.title.top - 3;
	popup.el.width = geometry.title.width + 6;
	definition.body.left = 3; definition.body.top = 3; definition.body.width = geometry.title.width;
	definition.body.height = geometry.footer.top + geometry.footer.height - geometry.title.top;
	const heading = definition.body.panel({class:'game-popup-block',left:0,top:0,width:geometry.title.width,height:geometry.title.height});
	const inset = heading.panel({class:'game-popup-block',left:3,right:3,top:3,height:20});
	definition.header = inset.text({class:'game-popup-text',align:'center',text:title});
	const footer = definition.body.panel({class:'game-popup-block',left:geometry.footer.left - geometry.title.left,
		top:geometry.footer.top - geometry.title.top,width:geometry.footer.width,height:geometry.footer.height});
	const out = {geometry:geometry}; out.heading = heading; out.footer = footer;
	return out;
};
