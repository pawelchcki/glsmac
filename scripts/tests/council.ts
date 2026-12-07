import { initialState, plan, validate, view } from "../game/council.js";
import type { CouncilInput, Participant } from "../game/council.js";

export function run() {
  const factionIds = [
    "GAIANS",
    "HIVE",
    "UNIVERSITY",
    "MORGANITES",
    "SPARTANS",
    "BELIEVERS",
    "PEACEKEEPERS",
  ];
  const players: Participant[] = factionIds.map((faction, id) => ({
    id: BigInt(id),
    faction,
    name: faction,
    population: 1n,
    empath: false,
    human: id === 0,
    known: true,
    ally: false,
    completed: false,
  }));
  const input: CouncilInput = {
    players,
    technologies: [17n, 41n, 61n, 62n, 77n],
    caller: 0n,
    turn: 1n,
    state: initialState(),
    playable: true,
    diplomatic_victory: true,
  };
  const command = (action: string, value: bigint) => ({
    ...input,
    revision: input.state.revision,
    expected_turn: input.turn,
    action,
    value,
  });
  const act = (action: string, value: bigint) => {
    input.state = plan(command(action, value));
  };
  let assertions = 0n;
  const check = (condition: boolean, explanation: string) => {
    if (!condition) throw new Error(explanation);
    ++assertions;
  };
  const [human, other] = players;
  const peacekeeper = players[6];
  if (!human || !other || !peacekeeper)
    throw new Error("Seven-seat test fixture incomplete");
  peacekeeper.population = 3n;
  peacekeeper.empath = true;
  check(
    view(input).seats[6]?.weight === 9n,
    "Population, Peacekeepers and Empath Guild bonuses must combine",
  );
  input.diplomatic_victory = false;
  check(
    validate(command("open", 1n)) !== undefined,
    "Disabled diplomatic victory suppresses Supreme Leader",
  );
  input.diplomatic_victory = true;
  act("open", 1n);
  peacekeeper.population = 1n;
  check(
    view(input).seats[6]?.weight === 9n,
    "Weights must remain frozen on the ballot",
  );
  check(
    validate({ ...command("vote", -1n), revision: 0n }) !== undefined,
    "Stale ballot must reject",
  );
  check(
    validate({ ...command("vote", -1n), expected_turn: 2n }) !== undefined,
    "Stale turn must reject",
  );
  check(
    validate(command("vote", 7n)) !== undefined,
    "Policy ballot cannot accept candidate codes",
  );
  for (const [support, passes] of [
    [17n, false],
    [18n, true],
    [20n, true],
    [21n, true],
  ] as const) {
    input.state = initialState();
    human.population = support;
    peacekeeper.empath = false;
    act("open", 1n);
    act("vote", -1n);
    check(
      input.state.outcome > 0 === passes &&
        (input.state.winner === 0n) === passes,
      "Supreme Leader boundary",
    );
  }
  input.state = initialState();
  human.population = 1n;
  for (const p of players) p.ally = true;
  act("open", 3n);
  act("vote", -3n);
  act("ack", 0n);
  check(input.state.trade, "Pact passage must apply commerce policy");
  check(
    !view(input).agenda.some((m) => m.id === 3n),
    "Enacted pact already in force",
  );
  input.turn = 21n;
  act("open", 8n);
  act("vote", -1n);
  act("ack", 0n);
  check(!input.state.charter, "Repeal lifts atrocity prohibitions");
  input.turn = 41n;
  act("open", 9n);
  act("vote", -1n);
  act("ack", 0n);
  check(input.state.charter, "Reinstatement restores atrocity prohibitions");
  input.state = initialState();
  other.human = true;
  act("open", 2n);
  act("vote", -1n);
  check(input.state.phase === "ballot", "Second human must receive a ballot");
  check(
    validate(command("vote", -2n)) !== undefined,
    "Second vote from same seat",
  );
  input.caller = 1n;
  act("vote", -2n);
  check(
    input.state.phase === "result" && input.state.outcome === 1n,
    "Final human vote resolves ballot",
  );
  check(
    validate(command("ack", 0n)) !== undefined,
    "Result belongs to its convener",
  );
  input.caller = 0n;
  act("ack", 0n);
  input.caller = 1n;
  check(
    validate(command("open", 8n)) === undefined,
    "Another convener has a separate general cooldown",
  );
  // Governor veto blocks non-unanimous support, but unanimous remaining Yea overrides it.
  other.human = false;
  input.caller = 0n;
  input.state = { ...initialState(), governor: 0n };
  for (const p of players) p.ally = true;
  act("open", 2n);
  act("vote", -2n);
  if (input.state.phase !== "result" || input.state.outcome !== 1n) {
    throw new Error("Unanimous remaining Yea must override Governor veto");
  }
  input.state = { ...initialState(), governor: 0n };
  for (const p of players) p.ally = p.id !== 3n;
  act("open", 2n);
  act("vote", -2n);
  if (input.state.phase !== "result" || input.state.outcome !== -1n) {
    throw new Error("Governor veto must block non-unanimous measures");
  }
  return assertions;
}
