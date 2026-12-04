// Fixed left and right HUD columns surround the report summary and icon bar.
return (p, heading) => {
	const width = #typeof(p.ui.get_width) == 'Callable' ? p.ui.get_width() : 1024;
	const compact = width <= 800;
	const roots = [];
	const panel = (left,bottom,w,h) => {
		const el = p.ui.root.panel({class:'default-panel',align:'bottom left',left:left,bottom:bottom,width:w,height:h,zindex:0.94});
		roots :+ el; return el;
	};
	const left = panel(7,8,235,compact ? 196 : 190);
	const right = panel(compact ? width - 248 : width - 242,compact ? 5 : 8,compact ? 247 : 235,compact ? 199 : 190);
	const middle = panel(compact ? 255 : 266,compact ? 80 : 89,width - (compact ? 514 : 531),compact ? 122 : 98);
	const text = (pane,caption,y) => { pane.text({class:'game-popup-text',font:'arialnb.ttf:14',align:'top center',top:y,text:caption}); };
	if (heading != '') { text(middle,#uppercase(heading),compact ? 17 : 5); }
	const classic_footer = compact && #is_defined(p.glsmac) && #is_defined(p.glsmac.config) && p.glsmac.config['ui-edition'] == 'classic';
	const actions = panel(width / 2 - (classic_footer ? 240 : 247),238,494,20);
	const action = (label,x,cb) => {
		const b = actions.button({class:'game-popup-button',text:label,align:'top left',left:classic_footer && x > 0 ? 250 : x,top:0,width:classic_footer ? (x == 0 ? 248 : 227) : 246,height:20}); b.on('click',() => { cb(); return true; }); return b;
	};
	const result = {text:text,action:action,close:() => { for (el of roots) { el.remove(); } }};
	result.left = left; result.right = right; result.middle = middle; return result;
};
