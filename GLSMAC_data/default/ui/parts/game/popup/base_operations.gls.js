return {
 init: (p) => {
  this.p = p; this.locator = null; this.lower = null; this.settings = null; this.active = false; this.generation = 0; this.click_id = null; this.click_timer = null;
  p.ui.class('base-operations-row').set({background: 'rgb(8,32,32)', border: 'transparent,1'});
  const data = p.create(' ', 640, #min(500, p.ui.get_height() - 268), (body, finish) => { this.body = body; this.finish = finish; });
  this.header = data.header_text; this.default_header = data.header_text; this.popup = data;
  data.resize = () => {
   if (p.ui.get_height() >= 700 && p.ui.get_width() >= 650) {
    data.el.top = 3; data.el.bottom = 0;
   } else { data.el.top = (p.ui.get_height() - p.modules.bottom_bar.height + 40 - data.height) / 2; data.el.bottom = 0; }
  };
  data.on_keydown = (e) => {
   if (this.settings != null) { return true; }
   if (this.active && e.modifiers == {} && e.code == 'ESCAPE') { this.finish(false); return true; }
   return this.active;
  };
  data.el.on('remove', () => { if (this.locator != null) { this.locator.close(); this.locator = null; } if (this.lower != null) { this.lower.remove(); this.lower = null; } if (this.settings != null) { this.settings.close(); } this.active = false; this.generation = this.generation + 1; this.disarm(); });
  return data;
 },
 disarm: () => {
  if (this.click_timer != null) { this.click_timer.stop(); this.click_timer = null; }
  this.click_id = null;
 },
 paint_selection: (id) => {
  if (this.locator != null) { this.locator.mark(id == null || this.controller.session.all ? null : this.controller.resolve(id)); }
  for (row of this.rows) { row.el.border = (this.controller.session.all || row.id == id) ? 'rgb(0,235,0),1' : 'rgb(59,90,51),1'; }
 },
 set: (input) => {
  if (this.settings != null) { this.settings.close(); }
  this.disarm(); this.generation = this.generation + 1; const generation = this.generation;
  this.body.clear(); this.header = this.default_header; this.header.text = input.title; this.rows = []; this.controller = input.controller;
  this.tabs = [];
  const large = this.p.ui.get_height() >= 700 && this.p.ui.get_width() >= 650;
  if (large) { this.default_header.hide(); } else { this.default_header.show(); }
  const regions = large ? #include('report_geometry')(this.popup,this,this.p.ui,input.title) : null;
  const heading = large ? regions.heading : this.body;
  for (tab of [[input.definition.production, 0], [input.definition.citizens, 1], [input.definition.garrison, 2]]) {
   const face = large ? regions.geometry.tabs[tab[1]] : {left:210 * tab[1],top:0,width:210,height:24};
   const button = heading.button(face + {class:'game-popup-button',text:tab[0] + ''});
   const index = tab[1]; button.active = this.controller.session.tab == index; this.tabs :+ button;
   button.on('click', () => {
    if (this.active && generation == this.generation) { this.controller.session.tab = index; this.controller.refresh(); }
    return true;
   });
  }
  const list_area = large ? {left:0,top:regions.geometry.list.top - regions.geometry.title.top,width:regions.geometry.list.width,height:regions.geometry.list.height} : {left:0,right:0,top:28,bottom:72};
  const list = this.body.scrollview(list_area + {has_hscroll:false,vscroll_class:'default-scroll-v'});
  let top = large ? regions.geometry.row.top : 0;
  for (record of input.rows) {
   const id = record.id; const identity = record.base;
   const row = {id: id};
   const face = large ? {left:regions.geometry.row.left,width:regions.geometry.row.width,height:regions.geometry.row.height} : {left:0,right:0,height:43};
   row.el = list.button(face + {class:'base-operations-row',top:top,border:'rgb(59,90,51),1'});
   const city = {}; city.base = identity;
   row.el.widget({type: 'base-preview', data: city, left: 0, top: 2, width: 48, height: 38});
   row.name = row.el.text({class: 'game-popup-text', text: #uppercase(record.name), left: 52, top: 8, font: 'arialnb.ttf:17'});
   row.status = row.el.text({class: 'game-popup-text', text: record.governor, left: 52, top: 25, font: 'arialnb.ttf:13'});
   if (this.controller.session.tab == 0) {
    row.project = row.el.text({class: 'game-popup-text', text: record.project + '', left: 275, top: 4, font: 'arialnb.ttf:16'});
    const unit_income = identity.get_intake().MINERALS - identity.get_consumption().MINERALS;
    const remaining = #max(0, record.cost - record.minerals);
    const estimate = remaining == 0 ? '0' : (unit_income > 0 ? #to_string((remaining + unit_income - 1) / unit_income) : '-');
    row.progress = row.el.text({class: 'game-popup-text', text: #to_string(record.minerals) + ' / ' + #to_string(record.cost) + '    Turns: ' + estimate, left: 275, top: 23, font: 'arialnb.ttf:13'});
   } else {
    let details = '';
    if (this.controller.session.tab == 1) {
     const portrait = this.p.game.get_bm().get_pop_renders(identity.get_owner()); let x = 275;
     for (pop of identity.get_pops()) {
      const role = pop.get_type(); if (details != '') { details += ', '; } details += role;
      const variants = portrait[role];
      if (#is_defined(variants) && #sizeof(variants) > 0 && x < 565) {
       const index = #is_defined(variants[pop.variant]) ? pop.variant : 0;
       row.el.surface({background:variants[index],left:x,top:2,width:30,height:38}); x += 32;
      }
     }
    } else {
     let left = 275;
     for (unit of identity.get_tile().get_units()) {
      if (unit.owner == identity.get_owner().id && left < 595) {
       const data = {}; data.unit = unit;
       row.el.widget({type: 'unit-preview', data: data, left: left, width: 40, top: 0, height: 40}); left += 42;
      }
     }
    }
    row.detail = row.el.text({class: 'game-popup-text', text: details, left: 500, top: 8, font: 'arialnb.ttf:16'});
   }
   row.el.on('click', (e) => {
    if (!this.active || generation != this.generation || this.controller.resolve(id) != identity) { return true; }
    const twice = this.click_id == id;
    this.disarm();
    if (!this.controller.select(id)) { return true; }
    this.paint_selection(id);
    if (twice) { this.finish(id); return true; }
    this.click_id = id;
    // Application click cadence only; exact original timing is unobserved.
    this.click_timer = row.el.timer(400, () => {
     if (generation == this.generation) { this.click_id = null; this.click_timer = null; }
     return false;
    });
    return true;
   });
   this.rows :+ row; top = top + face.height;
  }
  if (this.locator == null && #typeof(this.p.game.get_tm) == 'Callable') { this.locator = #include('../report_location')(this.p,'rgb(240,240,240)'); }
  this.paint_selection(input.selected);
  if (this.lower != null) { this.lower.remove(); }
  this.lower = this.p.ui.root.panel({class: 'default-panel', align: 'bottom left', left: 7, bottom: 8, width: 235, height: 190, zindex: 0.94});
  const toggle = (label,left,best) => {
   const button = this.lower.button({class:'game-popup-button',text:label,top:5,left:left,width:110,height:20});
   button.active = this.controller.session.best == best;
   button.on('click', () => { if (this.active && generation == this.generation) { this.controller.session.best = best; this.controller.refresh(); } return true; });
  };
  toggle('Governor',5,false); toggle('Best Bases',117,true);
  if (this.controller.session.best) {
   const names = ['Minerals','Nutrient','Energy reserves','Lab output','Psych output','Population','Garrison','Infrastructure'];
   const best = this.controller.best_bases(); let i = 0;
   for (city of best) { this.lower.text({class:'game-popup-text',left:5,top:35 + i * 17,font:'arialnb.ttf:12',text:names[i] + ':   ' + city.city}); i++; }
  } else {
  this.all = this.lower.button({class: 'game-popup-button', text: 'Select All', left: 5, top: 31, width: 223, height: 20});
  this.all.on('click', () => {
   if (this.active && generation == this.generation) { this.disarm(); this.controller.session.all = true; this.paint_selection(null); }
   return true;
  });
  const modes = #include('../../../../game/base_governor');
  for (let i = 0; i < 4; i++) {
   const bit = [1,2,4,8][i]; const label = modes.modes[i];
   const button = this.lower.button({class:'game-popup-button',text:'Set to ' + label,left:5,top:53 + i * 22,width:223,height:20});
   button.on('click', () => {
    if (this.active && generation == this.generation) {
     const selected = this.controller.selected_rows(); if (#sizeof(selected) > 0) { modes.submit(this.p.game, selected, 'set_objective', bit); }
    }
    return true;
   });
  }
  this.advanced = this.lower.button({class: 'game-popup-button', text: 'Advanced Settings', left: 5, top: 141, width: 223, height: 20});
  this.advanced.on('click', () => {
   if (!this.active || generation != this.generation || this.settings != null) { return true; }
   const selected = this.controller.selected_rows(); if (#sizeof(selected) == 0) { return true; }
   const first = this.controller.resolve(selected[0].id);
   this.settings = #include('governor_settings')(this.p.ui, 'Governor Settings for ' + first.name, selected[0].options,
    () => { return this.active && generation == this.generation; },
    (draft) => { #include('../../../../game/base_governor').submit(this.p.game, selected, 'settings', draft); },
    () => { this.settings = null; });
   return true;
  });
  const off = this.lower.button({class:'game-popup-button',text:'Turn Governor Off',left:5,top:163,width:223,height:20});
  off.on('click', () => {
   if (this.active && generation == this.generation) {
    const selected = this.controller.selected_rows(); if (#sizeof(selected) > 0) { modes.submit(this.p.game, selected, 'off', 0); }
   }
   return true;
  });
  }
  const footer = large ? regions.footer : this.body;
  const link_box = large ? regions.geometry.buttons[0] : {align:'bottom left',left:70,bottom:6,width:220,height:26};
  const close_box = large ? regions.geometry.buttons[1] : {align:'bottom right',right:70,bottom:6,width:220,height:26};
  this.datalinks = footer.button(link_box + {class:'game-popup-button',text:input.definition.datalinks + ''});
  this.close = footer.button(close_box + {class:'game-popup-button',text:input.definition.close + ''});
  this.close.on('click', () => { if (this.active && generation == this.generation) { this.finish(false); } return true; });
 },
 on_show: () => { this.active = true; },
 on_hide: () => { if (this.locator != null) { this.locator.close(); this.locator = null; } if (this.lower != null) { this.lower.remove(); this.lower = null; } if (this.settings != null) { this.settings.close(); } this.active = false; this.generation = this.generation + 1; this.disarm(); },
};
