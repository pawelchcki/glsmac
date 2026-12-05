/** Copied live world input. Seat IDs are GLSMAC slots; positive election votes
 * identify a candidate by slot + 1. A ballot freezes its voting weights. */
export interface CouncilState {
  revision: bigint;
  phase: string;
  proposal: bigint;
  governor: bigint;
  convener: bigint;
  outcome: bigint;
  winner: bigint;
  last_call: bigint;
  climate_steps: bigint;
  charter: boolean;
  trade: boolean;
  salvaged: boolean;
  last_motion: bigint[];
  last_calls: bigint[];
  votes: bigint[];
  weights: bigint[];
  seated: boolean[];
}
export interface Participant {
  id: bigint;
  faction: string;
  name: string;
  population: bigint;
  empath: boolean;
  human: boolean;
  known: boolean;
  ally: boolean;
  completed: boolean;
}
export interface CouncilInput {
  state: CouncilState;
  players: Participant[];
  technologies: bigint[];
  turn: bigint;
  caller: bigint;
  playable: boolean;
  diplomatic_victory: boolean;
}
interface Command extends CouncilInput {
  expected_turn: bigint;
  revision: bigint;
  action: string;
  value: bigint;
}
const governor = 0n,
  supreme = 1n,
  salvage = 2n,
  trade = 3n;
const shade = 4n,
  melt = 5n,
  repeal = 8n,
  reinstate = 9n;
const yea = -1n,
  nay = -2n,
  abstain = -3n;
const yearOf = (input: CouncilInput) => input.turn + 2100n;

export function initialState(): CouncilState {
  return {
    revision: 0n,
    phase: "idle",
    proposal: -1n,
    governor: -1n,
    convener: -1n,
    outcome: 0n,
    winner: -1n,
    last_call: 0n,
    climate_steps: 0n,
    last_calls: Array<bigint>(7).fill(0n),
    charter: true,
    trade: false,
    salvaged: false,
    last_motion: Array<bigint>(10).fill(0n),
    seated: Array<boolean>(7).fill(false),
    weights: Array<bigint>(7).fill(0n),
    votes: Array<bigint>(7).fill(0n),
  };
}
function weight(player: Participant) {
  const peacekeeper = ["PEACEKEEPERS", "PEACE"].includes(player.faction);
  const factionVotes = player.population * (peacekeeper ? 2n : 1n);
  return player.empath ? factionVotes + factionVotes / 2n : factionVotes;
}
function agenda(input: CouncilInput) {
  const { state, technologies } = input;
  const rows = [
    { id: governor, label: "Elect Planetary Governor", effect: "New Governor" },
  ];
  if (input.diplomatic_victory && technologies.includes(41n))
    rows.push({
      id: supreme,
      label: "Unite Behind Me as Supreme Leader",
      effect: "Diplomatic Victory",
    });
  if (!state.salvaged && technologies.includes(77n))
    rows.push({
      id: salvage,
      label: "Salvage Unity Fusion Core",
      effect: "+500 Energy Credits Every Faction",
    });
  if (!state.trade && technologies.includes(61n))
    rows.push({
      id: trade,
      label: "Global Trade Pact",
      effect: "Commerce Rates Doubled",
    });
  if (technologies.includes(62n)) {
    rows.push({
      id: shade,
      label: "Launch Solar Shade",
      effect: "Lower Sea Levels",
    });
    rows.push({
      id: melt,
      label: "Melt Polar Caps",
      effect: "Raise Sea Levels",
    });
  }
  if (technologies.includes(17n))
    rows.push(
      state.charter
        ? {
            id: repeal,
            label: "Repeal U.N. Charter",
            effect: "Atrocity Prohibitions Lifted",
          }
        : {
            id: reinstate,
            label: "Reinstate U.N. Charter",
            effect: "Atrocity Prohibitions Return",
          },
    );
  return rows;
}
function candidates(state: CouncilState) {
  const slots = state.weights
    .map((_, slot) => slot)
    .filter((slot) => state.seated[slot]);
  const descending = slots
    .map((slot) => state.weights[slot] ?? 0n)
    .sort((a, b) => (a > b ? -1 : a < b ? 1 : 0));
  const minimum = descending[1] ?? descending[0] ?? 0n;
  return slots
    .filter((slot) => (state.weights[slot] ?? 0n) >= minimum)
    .map(BigInt);
}
function tally(state: CouncilState) {
  let yes = 0n,
    no = 0n;
  const totals = Array<bigint>(7).fill(0n);
  for (let slot = 0; slot < 7; ++slot) {
    if (!state.seated[slot]) continue;
    const vote = state.votes[slot] ?? 0n,
      votes = state.weights[slot] ?? 0n;
    if (vote > 0n) {
      const i = Number(vote - 1n);
      totals[i] = (totals[i] ?? 0n) + votes;
    }
    if (vote === yea) yes += state.proposal === supreme ? votes : 1n;
    if (vote === nay) no += state.proposal === supreme ? votes : 1n;
  }
  return { yea: yes, nay: no, totals };
}
function incomingConvener(input: CouncilInput) {
  const { state } = input;
  if (
    (state.phase !== "idle" && state.phase !== "notice") ||
    state.governor >= 0n ||
    state.proposal !== trade ||
    state.outcome !== -1n ||
    state.last_call !== yearOf(input) ||
    !input.players.every((p) => p.known)
  )
    return -1n;
  // The recorded Yang call interrupts the single human's Turn Complete.
  if (input.players.filter((p) => p.human).length !== 1) return -1n;
  return input.players.find((p) => !p.human && p.faction === "HIVE")?.id ?? -1n;
}
export function view(input: CouncilInput) {
  const { state } = input;
  const seats = input.players.map((player) => ({
    id: player.id,
    faction: player.faction,
    name: player.name,
    weight:
      state.phase === "idle"
        ? weight(player)
        : state.weights[Number(player.id)],
    vote: state.votes[Number(player.id)],
  }));
  return {
    ...state,
    seats,
    incoming_convener: incomingConvener(input),
    eligible: input.players.length > 1 && input.players.every((p) => p.known),
    candidates: candidates(state),
    agenda: agenda(input),
    ...tally(state),
    year: yearOf(input),
    climate: state.climate_steps,
  };
}
export function validate(input: Command): string | undefined {
  const { state, action, value } = input;
  const actor = input.players.find((p) => p.id === input.caller);
  if (
    !input.playable ||
    !actor?.human ||
    (actor.completed && action !== "vote" && action !== "ack") ||
    input.expected_turn !== input.turn
  )
    return "Council requires the current unfinished turn";
  if (input.revision !== state.revision) return "Council state has changed";
  if (action === "summon" || action === "incoming") {
    if (
      state.phase !== (action === "summon" ? "idle" : "notice") ||
      value < 0n ||
      incomingConvener(input) !== value
    )
      return "No incoming Governor election";
    return;
  }
  if (action === "open") {
    if (state.phase !== "idle" || state.winner >= 0n)
      return "Council is already in session or a victory has been declared";
    if (input.players.length < 2 || !input.players.every((p) => p.known))
      return "You must possess the comm frequencies of all active players to call the Planetary Council.";
    const year = yearOf(input);
    if (!agenda(input).some((row) => row.id === value))
      return "Proposal is unavailable";
    const lastCall = state.last_calls[Number(input.caller)] ?? 0n;
    const last = state.last_motion[Number(value)] ?? 0n;
    if (
      value !== governor &&
      lastCall &&
      year - lastCall < (state.governor === input.caller ? 10n : 20n)
    )
      return `Except for elections, you cannot call a Council more than once in 20 years (10 if you are Planetary Governor). You last called a Council in M.Y. ${lastCall.toString()}.`;
    if (last && year - last < 20n)
      return `The same proposal cannot be made more than once in 20 years. This measure was last proposed in M.Y. ${last.toString()}.`;
    return;
  }
  if (action === "ack") {
    if (value !== 0n || state.phase !== "result")
      return "No Council result to acknowledge";
    const convener = input.players.find((p) => p.id === state.convener);
    if (convener?.human && input.caller !== state.convener)
      return "Only the convener may acknowledge this result";
    return;
  }
  if (action !== "vote" || state.phase !== "ballot")
    return "No open Council ballot";
  const slot = Number(input.caller);
  if (!state.seated[slot] || state.votes[slot] !== 0n)
    return "This seat cannot vote";
  if (state.proposal === governor) {
    if (value !== abstain && !candidates(state).includes(value - 1n))
      return "Ineligible Governor candidate";
  } else if (value !== yea && value !== nay && value !== abstain)
    return "Invalid Council vote";
  return;
}
// AI criteria outside the recorded stock electorate use the bilateral pact and
// faction preferences. Starting and repeat votes retain the observed variation.
function computerVote(
  player: Participant,
  state: CouncilState,
  eligible: bigint[],
  repeat: boolean,
) {
  if (state.proposal === governor)
    return eligible.includes(player.id) ? player.id + 1n : abstain;
  if (player.ally || player.id === state.convener) return yea;
  if (state.proposal === supreme) return nay;
  const morgan = ["MORGANITES", "MORGAN"].includes(player.faction);
  if (state.proposal === salvage) return morgan ? abstain : yea;
  if (state.proposal === trade) return morgan ? (repeat ? yea : abstain) : nay;
  if (state.proposal === repeal || state.proposal === reinstate) {
    if (
      ["UNIVERSITY", "UNIV"].includes(player.faction) &&
      state.governor === state.convener
    )
      return abstain;
    const permissive = ["HIVE", "SPARTANS", "BELIEVERS", "BELIEVE"].includes(
      player.faction,
    );
    return permissive === (state.proposal === repeal) ? yea : nay;
  }
  return abstain;
}
function resolve(state: CouncilState) {
  if (state.votes.some((v, i) => state.seated[i] && v === 0n)) return;
  const { yea: yes, nay: no, totals } = tally(state);
  let passed = false;
  if (state.proposal === governor) {
    const best = totals.reduce((a, b) => (a > b ? a : b));
    const tied = candidates(state).filter((id) => totals[Number(id)] === best);
    const elected =
      tied.length === 1
        ? (tied[0] ?? -1n)
        : tied.includes(state.governor)
          ? state.governor
          : -1n;
    passed = best > 0n && elected >= 0n;
    if (passed) state.governor = elected;
  } else if (state.proposal === supreme) {
    const total = state.weights.reduce((a, b) => a + b, 0n);
    // Integer three-quarters reproduces the observed adjacent 17/24 and 18/25 outcomes.
    passed = yes > 0n && yes >= (3n * total) / 4n;
    if (passed) state.winner = state.convener;
  } else {
    const others = state.seated
      .map((seated, i) => (seated && BigInt(i) !== state.governor ? i : -1))
      .filter((i) => i >= 0);
    const overridden =
      others.length > 0 && others.every((i) => state.votes[i] === yea);
    const vetoed =
      state.governor >= 0n &&
      state.votes[Number(state.governor)] === nay &&
      !overridden;
    passed = yes > no && !vetoed;
  }
  state.outcome = passed ? 1n : -1n;
  state.phase = "result";
}
export function plan(input: Command): CouncilState {
  const error = validate(input);
  if (error !== undefined) throw new Error(error);
  const old = input.state;
  const state = {
    ...old,
    last_calls: [...old.last_calls],
    last_motion: [...old.last_motion],
    votes: [...old.votes],
    weights: [...old.weights],
    seated: [...old.seated],
    revision: old.revision + 1n,
  };
  if (input.action === "summon") {
    state.phase = "notice";
  } else if (input.action === "open" || input.action === "incoming") {
    state.phase = "ballot";
    state.outcome = 0n;
    state.convener = input.action === "open" ? input.caller : input.value;
    state.proposal = input.action === "open" ? input.value : governor;
    state.seated.fill(false);
    state.votes.fill(0n);
    state.weights.fill(0n);
    for (const p of input.players) {
      state.seated[Number(p.id)] = true;
      state.weights[Number(p.id)] = weight(p);
    }
    const eligible = candidates(state);
    const previous = state.last_motion[Number(state.proposal)] ?? 0n;
    for (const p of input.players)
      if (!p.human)
        state.votes[Number(p.id)] = computerVote(
          p,
          state,
          eligible,
          previous > 0n,
        );
    state.last_motion[Number(state.proposal)] = yearOf(input);
    if (state.proposal !== governor) {
      state.last_call = yearOf(input);
      state.last_calls[Number(state.convener)] = yearOf(input);
    }
    resolve(state);
  } else if (input.action === "vote") {
    state.votes[Number(input.caller)] = input.value;
    resolve(state);
  } else {
    state.phase = "idle";
    if (state.outcome === 1n) {
      if (state.proposal === salvage) state.salvaged = true;
      if (state.proposal === trade) state.trade = true;
      if (state.proposal === repeal || state.proposal === reinstate)
        state.charter = state.proposal === reinstate;
      if (state.proposal === melt) ++state.climate_steps;
      if (state.proposal === shade) --state.climate_steps;
    }
  }
  return state;
}
