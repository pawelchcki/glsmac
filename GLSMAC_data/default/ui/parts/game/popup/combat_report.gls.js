return {
	init:(p) => {
		const popup = p.create('Security Chief',660,164,(body,finish) => { this.body=body; this.finish=finish; });
		this.header=popup.header_text;
		popup.on_keydown=(e) => {
			if (e.modifiers != {}) { return false; }
			if (e.code == 'DOWN' || e.code == 'UP') { this.select(#max(0,#min(#sizeof(this.rows)-1,this.index + (e.code == 'DOWN' ? 1 : (0-1))))); return true; }
			if (e.code == 'ENTER') { this.finish(this.options[this.index][0]); return true; }
			if (e.code == 'ESCAPE') { this.finish(this.options[0][0]); return true; } return false;
		};
		return popup;
	},
	select:(index) => {
		this.index=index; let i=0;
		for (row of this.rows) { row.border=i==index ? 'rgb(120,164,212),2' : 'transparent,2'; i++; }
	},
	attach:(p,manager) => {
		let panel = null; let left = null; let right = null;
		const ensure_panel = () => {
			if (panel != null) { return; }
			panel=p.ui.root.panel({class:'default-panel',align:'bottom center',bottom:23,width:501,height:168,zindex:0.75});
			const card=(x) => {
				const frame=panel.panel({class:'default-panel-inner',left:x,top:4,width:245,height:160});
				const text=(tx,ty) => { return frame.text({class:'game-popup-text',left:tx,top:ty,font:'arialnb.ttf:14'}); };
				const c={}; c.image=frame.panel({left:6,top:5,width:110,height:66});
				c.title=text(4,76); c.faction=text(4,99); c.stats=text(122,7); c.psi=text(122,21);
				c.morale=text(122,35); c.strength=text(122,49); c.power=text(122,64); c.casualty=text(5,20); return c;
			};
			left=card(4); right=card(252);
			panel.hide();
		};
		const update=(c,id,name,psi,power,strength,stage) => {
			if (stage=='battle') {
				c.image.clear(); c.stats.text=''; c.morale.text=''; c.faction.text='';
				if (p.game.um.has_unit(id)) {
					const unit=p.game.um.get_unit(id); const def=unit.get_def(); const data={}; data.unit=unit;
					c.image.widget({type:'unit-preview',left:0,right:0,top:0,bottom:0,data:data});
					if (unit.owner<7) { c.faction.text=p.game.get_player(unit.owner).get_faction().identity[2] + ''; }
					c.morale.text=p.game.um.get_moraleset(def.morale)[unit.morale] + '';
					c.stats.text=#to_string(def.combat.offense) + '-' + #to_string(def.combat.defense) + '-' + #to_string(#round(def.movement_per_turn));
				}
			}
			c.strength.text=#typeof(strength)=='String' && strength!='' ? 'Strength: ' + strength : '';
			c.title.text=name; c.psi.text=psi>0 ? 'Psi: ' + #to_string(psi) : '';
			c.power.text='Power: ' + #to_string(power); c.casualty.text=stage=='destroyed' && power==0 ? 'DESTROYED' : '';
		};
		const w=#is_defined(manager.owner) ? manager.owner : manager.popups.combat_report.el; let volley=null;
		w.listen(p.game,'turn',() => { if (panel != null) { panel.hide(); } });
		w.listen(p.game,'combat_presentation',(s) => {
			if (s.stage == 'battle' || s.stage == 'destroyed' || s.stage == 'promotion' || s.stage == 'call' || s.kind == 'bombard') {
				const cue = #is_defined(s.sound) ? s.sound : s.stage;
				const enabled = !#is_defined(p.glsmac) || #typeof(p.glsmac.sfx_enabled) != 'Callable' || p.glsmac.sfx_enabled();
				p.game.trigger('combat_audio',{cue:cue,enabled:enabled,phase:s.stage,x:s.x,y:s.y});
			}
			if (s.stage == 'refused') { p.process_message(s.reason); return; }
			if (s.stage == 'spotted') { p.process_message(s.defender + ' spotted!'); return; }
			if (s.stage == 'battle' || s.stage == 'destroyed') {
				ensure_panel();
				update(left,s.actor,s.attacker,s.attacker_psi,s.attacker_power,s.attacker_strength,s.stage);
				update(right,s.target,s.defender,s.defender_psi,s.defender_power,s.defender_strength,s.stage);
				panel.show(); if (s.stage == 'battle' && s.attacker_owner != p.game.get_player().id) { p.game.select_tile(p.game.tm.get_tile(s.x,s.y),true); } return;
			}
			if (s.kind == 'bombard') {
				if (volley==null) { volley=p.ui.root.sound({sound:'sounds/artillery.wav',volume:0.7}); }
				volley.play(); p.process_message(s.attacker + ' bombards (' + #to_string(s.x) + ', ' + #to_string(s.y) + ')'); return; }
			if (panel != null) { panel.hide(); } manager.set('combat_report',s);
			manager.show('combat_report',(choice) => {
				if (choice == 'viewscreen' || choice == 'profile') {
					const done=() => { p.game.event('combat_response',{action:'close',stage:s.stage,actor:s.actor,target:s.target}); };
					if (choice == 'profile') { p.modules.intelligence.open(s.peer,done); }
					else { done(); p.modules.research_channel.open(s.peer,s.actor,false); } return;
				}
				if (#typeof(choice) == 'String') { p.game.event('combat_response',{action:choice,stage:s.stage,actor:s.actor,target:s.target}); }
			});
		});
	},
	set:(s) => {
		this.body.clear(); this.header.text='Security Chief'; this.options=[]; let msg='';
		const stage=s.stage == 'probe_call' ? 'call' : s.stage; this.quiet_close = stage == 'call';
		switch (stage) {
			case 'odds': { msg=s.attacker + ' attacks ' + s.defender + '. Odds ' + #to_string(s.odds.numerator) + ' to ' + #to_string(s.odds.denominator);
				if (#typeof(s.odds.attackLabel) == 'String') { msg += '\n' + s.attacker + ' ' + s.odds.attackLabel + '    ' + s.defender + ' ' + s.odds.defenseLabel; }
				if (#typeof(s.modifiers) == 'Array') { for (label of s.modifiers) { msg += '    ' + label; } }
				this.options=[['cancel','No. Call off the attack.'],['proceed','Proceed with attack.']]; break; }
			case 'gas': { this.header.text='Operations Director'; msg='Use Nerve Gas Pods?';
				this.options=[['plain','Negative, conventional attack only.'],['armed','Authorize nerve gas attack.']]; break; }
			case 'seizure': { msg=s.city + ' seized. ' + #to_string(s.amount) + ' energy credits diverted.'; this.options=[['ok','OK']]; break; }
			case 'call': { this.header.text='Communications Officer'; msg='Incoming transmission on Channel 10';
				this.options=#is_defined(s.peer) && s.peer < 7 ? [['viewscreen','Switch to main viewscreen'],['close','Close the Channel'],['profile','Leader profile']] : [['close','Close the Channel']]; break; }
			case 'promotion': { msg=s.name + ' promoted'; this.options=[['ok','OK']]; break; }
			case 'milestone': { this.header.text='First Planetary Battle'; this.options=[['back','Back']]; break; }
			case 'gallery': { this.header.text='Monument Gallery'; this.options=[['close','Close']]; break; }
		}
		this.body.text({class:'game-popup-text',text:msg,left:18,top:14}); this.rows=[]; let i=0;
		for (option of this.options) {
			const index=i + 0; const b=this.body.button({class:'popup-choice',text:option[1],volume:this.quiet_close ? 0.0 : 1.0,left:4,right:4,top:64+i*22,height:20});
			b.on('click',() => { this.select(index); return true; }); this.rows :+ b; i++;
		}
		this.select(0);
		this.body.button({class:'game-popup-button',text:'OK',volume:this.quiet_close ? 0.0 : 1.0,top:120,left:4,right:4}).on('click',() => { this.finish(this.options[this.index][0]); return true; });
	},
};
