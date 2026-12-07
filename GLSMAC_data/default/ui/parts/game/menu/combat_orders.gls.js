// The map owns hit testing. Keep selection until the drag is released.
return (menu,p) => {
	if (!#is_defined(p.game) || !#is_defined(p.modules)) { return; }
	const frame = menu.menus.left_menu.el;
	const state = {listener:null,points:[]};
	const clear = () => {
		for (dot of state.points) { dot.remove(); }
		state.points = [];
	};
	const cancel = () => {
		if (state.listener != null) { frame.unlisten(state.listener); state.listener = null; }
		clear();
	};
	p.modules.combat_target = {cancel:cancel,is_active:() => { return state.listener != null; }};
	for (event of ['unit_select','tile_select','turn']) {
		frame.listen(p.game,event,() => { if (state.listener != null) { cancel(); } });
	}
	const line = (x,y,tx,ty) => {
		const steps = #max(1,#max(#abs(tx-x),#abs(ty-y)) / 5);
		for (let i=0; i<=steps; i++) {
			state.points :+ p.ui.root.surface({left:x+(tx-x)*i/steps,top:y+(ty-y)*i/steps,width:2,height:2,background:'rgb(0,255,0)'});
		}
	};
	const begin = (command) => {
		cancel();
		const preview = p.modules.bottom_bar.pp.sections.object_preview;
		const unit = preview.get_order_unit(false); if (unit == null || p.modules.popup.is_shown()) { return; }
		if (command == 'fire' && !#include('../../../../game/event/bombard_tile').battery(unit)) { return; }
		const id = unit.id + 0; const turn = p.game.get_turn(); const epoch = unit.get_automation().epoch;
		const drag = {x:(0 - 1),y:(0 - 1),wx:(0 - 1),wy:(0 - 1),sx:(0 - 1),sy:(0 - 1)};
		menu.close_all();
		state.listener = frame.listen(p.game,'combat_map_order',(e) => {
			if (!p.game.um.has_unit(id) || p.game.get_turn() != turn || p.modules.popup.is_shown()) { cancel(); return false; }
			const tile = e.tile;
			if (e.phase == 'release') {
				cancel();
				if (command == 'fire') { p.game.event('bombard_tile',{attacker:unit,tile:tile}); }
				else { p.game.event('unit_terraform_plan',{unit_id:id,command:'patrol',expected_epoch:epoch,target_x:tile.x + 0,
					target_y:tile.y + 0,waypoint_x:drag.wx,waypoint_y:drag.wy}); }
			} else {
				if (drag.x < 0) { drag.x = e.screen_x; drag.y = e.screen_y; }
				if (e.phase == 'waypoint' && command == 'patrol') { drag.wx = tile.x + 0; drag.wy = tile.y + 0; drag.sx = e.screen_x; drag.sy = e.screen_y; }
				clear();
				if (drag.sx >= 0) { line(drag.x,drag.y,drag.sx,drag.sy); line(drag.sx,drag.sy,e.screen_x,e.screen_y); }
				else { line(drag.x,drag.y,e.screen_x,e.screen_y); }
			}
			return true;
		});
	};
	p.modules.combat_target.fire = () => {
		const preview = p.modules.bottom_bar.pp.sections.object_preview;
		const unit = preview.get_order_unit(false);
		if (unit == null || !#include('../../../../game/event/bombard_tile').battery(unit)) { return false; }
		begin('fire'); return true;
	};
	for (header of menu.headers) {
		if (header.source == 'ACTION') {
			for (entry of header.entries) {
				if (#is_defined(entry.label)) {
					const label = #uppercase(entry.label);
					if (label == 'PATROL') { entry.open = () => { begin('patrol'); }; }
					if (entry.only_for_battery == true) { entry.open = () => { begin('fire'); }; }
				}
			}
		}
	}
};
