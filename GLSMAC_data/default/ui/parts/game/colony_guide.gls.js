// The Explore tutorial follows the selected unit. Its dismissals last for
// this game UI session and never change the unit's orders or movement.
return (p,owner) => {
	const game = p.game;
	let dialog = null; let colony_disabled = false; let nutrient_seen = false;
	const close = () => {
		const previous = dialog; dialog = null;
		if (previous != null) { previous.remove(); }
	};
	owner.on('remove',close);
	for (event of ['turn','tile_select','base_select']) { owner.listen(game,event,close); }
	owner.listen(game,'unit_select',(e) => {
		close();
		const unit = e.unit;
		if (unit.owner != game.get_player().id || unit.def != 'ColonyPod' || p.modules.popup.is_shown() ||
			(#is_defined(p.modules.preferences) && !p.modules.preferences.enabled('TUTORIAL MESSAGES.'))) { return; }
		const tile = unit.get_tile();
		let nearby = tile.bonuses.nutrient;
		if (unit.movement <= 0.0 && !nutrient_seen && !nearby) {
			for (near of tile.get_surrounding_tiles()) { if (near.bonuses.nutrient) { nearby = true; break; } }
		}
		const topic = #js_call('ui/colony-guide','topic',{spent:unit.movement <= 0.0,nearbyNutrient:nearby,
			colonyDisabled:colony_disabled,nutrientSeen:nutrient_seen});
		if (topic == '') { return; }
		const nutrient = topic == 'nutrient';
		const layout = #js_call('ui/colony-guide','layout',{viewportWidth:p.ui.get_width(),nutrient:nutrient});
		const width = layout.width;
		const win = p.ui.root.window({align:'bottom left',left:18,bottom:23,width:width,height:97,header_height:0,
			zindex:0.98,blocker:'transparent'});
		dialog = win;
		const inset = layout.inset;
		const panel = win.panel({class:'default-panel',left:inset,top:nutrient ? 0 : 2,width:width - inset,height:69});
		const lines = nutrient ? ['NUTRIENT','Working a nutrient bonus square increases the food a base produces.',
			'Food supports citizens and helps the base grow.'] :
			['COLONY POD','Move the Pod to an open land square to establish a base.',
			'Choose Build Base when the Pod has movement remaining.'];
		for (let i = 0; i < #sizeof(lines); i++) {
			panel.text({text:lines[i],left:7,top:4 + i * 20,font:'arialnb.ttf:16',color:i == 0 ? 'rgb(236,212,130)' : 'rgb(174,199,153)'});
		}
		if (nutrient) {
			win.surface({left:32,top:7,width:43,height:26,background:'ter1.pcx:crop(203,253,302,314)'});
		}
		const finish = (disable) => {
			if (dialog == win) {
				if (nutrient) { nutrient_seen = true; } else if (disable) { colony_disabled = true; }
				close();
			}
			return true;
		};
		const button_width = layout.buttonWidth;
		if (!nutrient) {
			win.button({class:'game-popup-button',text:'DON\'T SHOW AGAIN',left:6,top:77,width:button_width,height:20})
				.on('click',() => { return finish(true); });
		}
		win.button({class:'game-popup-button',text:'CLOSE',left:layout.closeLeft,
			top:77,width:button_width,height:20}).on('click',() => { return finish(false); });
		win.on('keydown',(key) => {
			if (key.modifiers == {} && (key.code == 'ESCAPE' || key.code == 'ENTER')) { return finish(false); }
			return true;
		});
	});
};
