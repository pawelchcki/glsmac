const f = test.natural_startup_fixture(fixture.width,fixture.height,fixture.terrain);
#include('./_natural_startup_mechanics')(f);
f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'],fixture.difficulty);
f.configure_declared_world();
const g = f.game;
f.with_write(() => {
	for (b of bases) { g.bm.spawn_base(g.get_player(b[0]),g.tm.get_tile(b[1],b[2]),{facilities:['HEADQUARTERS']}); }
	for (u of scouts) { g.um.spawn_unit({def:'ScoutPatrol',owner:g.get_player(u[0]),tile:g.tm.get_tile(u[1],u[2]),morale:1,health:1.0}); }
	g.set_relationship(0,1,0,fixture.contact_words[0] + 2); g.set_relationship(1,0,0,fixture.contact_words[1] + 2);
});
const check_maps = (expected) => {
	for (let i = 0; i < 7; i++) { test.assert(g.get_known_tiles(i,true) == expected[i], 'faction ' + #to_string(i)); }
};
const upload = #include('../default/game/event/share_pact_maps');
const req = {caller:0,data:{peer:1,turn:g.get_turn() + 0}}; req.game = g;
test.assert(#is_defined(upload.validate(req)));
g.event('contact_research',{action:'pact',peer:1,turn:g.get_turn(),expected:g.get_relationship(0,1)});
f.process_events();
test.assert(!#is_defined(upload.validate(req)));
check_maps(before);
f.with_write(() => { req.applied = upload.apply(req); }); check_maps(after);
f.with_write(() => { upload.rollback(req); }); check_maps(before);
g.event('share_pact_maps',req.data); f.process_events(); check_maps(after);
