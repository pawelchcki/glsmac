const behavior = #include('./_behavior');
const mocks = #include('./_ui_mocks');

behavior.scenario('Retained Preferences controls follow production popup open and Escape',() => {
	const v = mocks.display(); v.ui.get_width = () => { return 1024; }; v.ui.get_height = () => { return 768; };
	const p = {modules:{bottom_bar:{height:256},menu:{close_all:() => {}}},game:{},glsmac:{}};
	p.ui = v.ui;
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['preferences']; manager.no_sliding = true; manager.init(p);
	const controls = () => { return p.modules.widget_registry.snapshot('preferences'); };
	const initial = controls(); test.assert(#sizeof(initial) == 35 && !initial[0].local_visible);
	p.modules.preferences.open('audio');
	const open = controls(); test.assert(open[1].id == 'preferences/music-toggle' && open[1].subtree_visible,#json_text_exact([open[0],open[1],p.modules.widget_registry.status()]));
	test.assert(open[1].viewport_bounds == [421,506,541,526] && open[1].registry_index == 0);
	manager.popup.el.emit('keydown',{code:'ESCAPE',modifiers:{}});
	const closed = controls(); test.assert(!closed[0].local_visible && closed[1].local_visible && !closed[1].subtree_visible);
	v.root.remove();
});

behavior.scenario('The active minimap surface moves to the first HUD registration',() => {
	const v = mocks.display(); v.ui.get_width = () => { return 1024; }; v.ui.get_height = () => { return 768; };
	const g = mocks.events(); g.get_year = () => { return 2101; };
	g.get_player = () => { return {id:0,get_energy_state:() => { return {credits:11}; }}; };
	const p = {modules:{popup:{}}}; p.game = g; p.ui = v.ui; p.el = v.root;
	p.modules.widget_registry = #include('../default/ui/parts/game/widget_registry')(p.ui);
	#include('../default/ui/parts/game/bottom_bar/mini_map').init(p);
	v.find('button','text','Detail Map').emit('click',{});
	const detail = p.modules.widget_registry.snapshot('lower-hud');
	test.assert(#sizeof(detail) == 97 && detail[1].id == 'detail-map' && detail[1].subtree_visible);
	test.assert(detail[1].viewport_bounds == [780,599,1019,718]);
	v.find('button','text','World Map').emit('click',{});
	const restored = p.modules.widget_registry.snapshot('lower-hud');
	test.assert(restored[1].id == 'world-map' && restored[2].id == 'world-map-control' && !restored[3].local_visible);
	v.ui.get_width = () => { return 800; }; test.assert(p.modules.widget_registry.snapshot('map') == null);
	v.root.remove();
});
