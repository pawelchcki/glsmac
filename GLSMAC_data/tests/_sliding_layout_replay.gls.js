return (width,height,emit) => {
	const v = #include('./_ui_mocks').display(); const style = {};
	const m = {}; m.root = v.root; m.ui = v.ui;
	v.ui.get_width = () => { return width; }; v.ui.get_height = () => { return height; };
	v.ui.class = (name) => { return {set:(value) => { style[name] = value; }}; };
	m.glsmac = {deinit:() => {},init:() => {}}; m.glsmac.ui = v.ui;
	m.sliding = #include('../default/ui/parts/mainmenu/sliding')(m);
	const owner = test.natural_startup_fixture(16,16,'flat-arid'); const rules = owner.game.get_settings().global.rules;
	m.settings = {global:{map:{type:'random',size_x:0,size_y:0}},local:{}};
	m.settings.global.rules = rules;
	const capture = (name,caption) => {
		const menus = v.live('area'); const menu = menus[0];
		const skin = style['menublock-item-body']; const block = style['menublock-items'];
		const controls = [];
		for (panel of menu.children) {
			if (panel.kind == 'panel') {
				const b = panel.children[#sizeof(panel.children)-1]; const label = #uppercase(b.text);
				if (label != caption) {
					const x = width - block.width + skin.left;
					const y = height - block.bottom - panel.bottom - style['menublock-item'].height + skin.top;
					controls :+ {label:label,selected:b.class == 'menublock-item-active',bounds:[x,y,x+skin.width,y+skin.height]};
				}
			}
		}
		emit('sliding'+#to_string(width)+name,controls);
	};
	const key = (code) => { const menus = v.live('area'); menus[0].emit('keydown',{code:code,modifiers:{}}); };
	#include('../default/ui/parts/mainmenu/steps/main')(m); capture('main','');
	key('DOWN'); capture('quick-start-focused',''); key('UP'); capture('start-game-focused','');
	#include('../default/ui/parts/mainmenu/steps/start_game')(m); capture('map-type','');
	#include('../default/ui/parts/mainmenu/steps/select_mapsize')(m); capture('size-default','SELECT SIZE OF PLANET');
	key('DOWN'); capture('size-large-focused','SELECT SIZE OF PLANET'); key('UP'); capture('size-standard-focused','SELECT SIZE OF PLANET');
	#include('../default/ui/parts/mainmenu/steps/select_difficulty_level')(m); capture('difficulty-default','PICK A DIFFICULTY LEVEL');
	key('DOWN'); capture('difficulty-specialist-focused','PICK A DIFFICULTY LEVEL'); key('UP'); capture('difficulty-citizen-focused','PICK A DIFFICULTY LEVEL');
	#include('../default/ui/parts/mainmenu/steps/select_rules')(m); capture('rules-standard-focused','GAME RULES');
	#include('../default/ui/parts/mainmenu/steps/main')(m); capture('returned-main','');
	m.sliding.select(4); capture('multi-focus','');
	if (width == 800) {
		m.popup = #include('../default/ui/parts/mainmenu/popup')(m);
		#include('../default/ui/parts/mainmenu/steps/multiplayer_type')(m);
		const choices = v.live('choicelist'); choices[0].value = 'hotseat';
		v.find('button','text','OK').emit('click',{});
		capture('hotseat-submenu','');
	}
	v.root.remove(); owner.retire();
};
