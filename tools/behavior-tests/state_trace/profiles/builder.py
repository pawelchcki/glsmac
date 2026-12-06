"""Build detached game.state_trace.v1 checkpoints and hash their observed fields.

The TypedDicts describe the tagged authoring interface. Runtime validation is
owned by state_trace.schema, including its legacy and opaque extension rules.
"""

from math import isfinite
from typing import Any, Literal, NotRequired, TypedDict, Unpack, cast

from protocol import ProtocolError, fingerprint
from state_trace.schema import validate_output, validate_state


class MapSize(TypedDict):
    width: int
    height: int


class Player(TypedDict):
    id: str
    faction: NotRequired[str]
    is_human: NotRequired[bool]


class Tile(TypedDict):
    x: int
    y: int


class Entity(Tile):
    id: str
    owner: str


class Unit(Entity):
    prototype: str
    moves_remaining: NotRequired[int]
    order: NotRequired[str]


class Base(Entity):
    population: int


class Relation(TypedDict):
    friction: int
    commerce: int


class DiplomaticPlayer(TypedDict):
    relations: dict[str, Relation]
    pact: int
    treaty: int
    vendetta: int
    truce: int
    commlink: int
    infiltrator: int


class Diplomacy(TypedDict):
    schema: Literal["diplomacy.v1"]
    player_order: list[str]
    players: dict[str, DiplomaticPlayer]
    sunspots_turns: int


class Seat(TypedDict):
    weight: int
    vote: str | None


class Council(TypedDict):
    schema: Literal["council.v1"]
    phase: Literal["idle", "convened", "nomination", "proposal", "voting", "resolved"]
    governor: str | None
    winner: str | None
    proposal: str | None
    seats: dict[str, Seat]
    cooldowns: dict[str, int]


class Allocation(TypedDict):
    econ: int
    psych: int
    labs: int


class SocialPlayer(TypedDict):
    models: list[int]
    ratings: list[int]
    allocation: Allocation
    credits: int
    upkeep: int


class SocialEngineering(TypedDict):
    schema: Literal["social_engineering.v1"]
    players: dict[str, SocialPlayer]


class ResearchPlayer(TypedDict):
    target_id: int
    accumulated: int
    owned_tech_ids: list[int]
    mode: Literal["blind", "directed"]
    available_tech_ids: list[int]


class Research(TypedDict):
    schema: Literal["research.v1"]
    players: dict[str, ResearchPlayer]


class Design(TypedDict):
    slot: int
    chassis: int
    weapon: int
    armor: int
    reactor: int
    abilities: list[int]
    prototyped: bool
    obsolete: bool


class Workshop(TypedDict):
    schema: Literal["workshop.v1"]
    players: dict[str, list[Design]]


class CombatAmounts(TypedDict):
    attacker: int
    defender: int


class CombatModifiers(TypedDict):
    attacker: dict[str, int]
    defender: dict[str, int]


class Battle(TypedDict):
    attacker: str
    defender: str
    domain: Literal["land", "sea", "air"]
    odds: CombatAmounts
    modifiers: CombatModifiers
    damage: CombatAmounts
    casualties: list[str]
    retreat: str | None
    artillery: bool
    psi: bool
    air: bool
    naval: bool


class CombatEvent(TypedDict):
    schema: Literal["combat_event.v1"]
    events: list[Battle]


class ProbeAction(TypedDict):
    actor: str
    target: str
    action: str
    energy_cost: int
    morale: int
    success: bool
    caught: bool
    escaped: bool


class ProbeEvent(TypedDict):
    schema: Literal["probe_event.v1"]
    events: list[ProbeAction]


class CityEcology(TypedDict):
    eco_damage: int


class PlayerEcology(TypedDict):
    clean_minerals: int


class Ecology(TypedDict):
    schema: Literal["ecology.v1"]
    cities: dict[str, CityEcology]
    players: dict[str, PlayerEcology]
    global_warming_steps: int
    sea_level_steps: int
    fungal_blooms: list[Tile]


class TimedEvent(TypedDict):
    id: str
    at_ms: int


class WindowEvent(TimedEvent):
    channel: Literal["window", "dialog"]
    kind: Literal["open", "update", "close"]
    text: str


class WidgetEvent(TimedEvent):
    channel: Literal["widget"]
    kind: Literal["create", "update", "destroy"]
    text: str
    focused: bool
    selected: bool


class MediaEvent(TimedEvent):
    channel: Literal["audio", "music", "video"]
    kind: Literal["request", "start", "pause", "stop", "end"]
    source: str


class AnimationEvent(TimedEvent):
    channel: Literal["animation"]
    kind: Literal["request", "start", "frame", "stop", "end"]
    source: str
    frame: int
    duration_ms: int


class Presentation(TypedDict):
    schema: Literal["presentation.v1"]
    events: list[WindowEvent | WidgetEvent | MediaEvent | AnimationEvent]


class CoreSnapshot(TypedDict):
    turn: int
    map: MapSize
    players: list[Player]
    units: list[Unit]
    bases: list[Base]


class Snapshot(CoreSnapshot, total=False):
    tiles: dict[str, Any]
    diplomacy: Diplomacy
    council: Council
    social_engineering: SocialEngineering
    research: Research
    workshop: Workshop
    combat_event: CombatEvent
    probe_event: ProbeEvent
    ecology: Ecology
    presentation: Presentation


class Checkpoint(TypedDict):
    id: str
    after_action: str
    state: dict[str, Any]
    coverage: NotRequired[dict[str, bool]]


def _copy_json(value: Any, path: str) -> Any:
    """Copy JSON values, rejecting Python values that JSON would silently coerce."""
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise ProtocolError(f"{path}: JSON object keys must be strings")
        return {key: _copy_json(value[key], f"{path}.{key}") for key in sorted(value)}
    if type(value) is list:
        return [_copy_json(item, f"{path}[{i}]") for i, item in enumerate(value)]
    if value is None or type(value) in (str, bool, int) or (type(value) is float and isfinite(value)):
        return value
    raise ProtocolError(f"{path}: expected a JSON value, got {type(value).__name__}")


def _normalize_validated(state: dict, checkpoint_id: str) -> dict:
    try:
        result = _copy_json(state, f"checkpoint {checkpoint_id} state")
    except RecursionError as error:
        raise ProtocolError(f"checkpoint {checkpoint_id}: cyclic or excessively nested state") from error
    # The frozen v1 comparison declares only these three arrays unordered.
    for field in ("players", "units", "bases"):
        result[field].sort(key=lambda row: row["id"])
    return result


def normalize_snapshot(state: object, checkpoint_id: str = "snapshot") -> dict[str, Any]:
    """Validate a wire state and return a canonical copy. Omitted fields stay omitted."""
    validated = validate_state(state, checkpoint_id)
    return _normalize_validated(validated, checkpoint_id)


def build_snapshot(**fields: Unpack[Snapshot]) -> Snapshot:
    """Construct a snapshot with named core fields and optional observed domain objects."""
    return cast(Snapshot, normalize_snapshot(fields))


def build_checkpoint(checkpoint_id: str, after_action: str, state: object, *,
                     coverage: dict[str, bool] | None = None) -> Checkpoint:
    """Build one checkpoint. Validate sequence and action membership with the actual case input."""
    point: dict[str, Any] = {"id": checkpoint_id, "after_action": after_action, "state": state}
    if coverage is not None:
        point["coverage"] = coverage
    # Reuse the wire validator for ids, coverage (including subdomains), and
    # inventory consistency. A single checkpoint has no multi-action plan.
    action_id = "observe" if after_action == "initial" else after_action
    case = {"fixture": {"kind": "snapshot"}, "actions": [{"id": action_id, "kind": "observe"}]}
    validated = validate_output({"checkpoints": [point]}, case)[0]
    point["state"] = _normalize_validated(validated["state"], checkpoint_id)
    if coverage is not None:
        point["coverage"] = dict(sorted(coverage.items()))
    return cast(Checkpoint, point)


def domain_digests(state: object) -> dict[str, str]:
    """SHA-256 of protocol canonical JSON for each present top-level state field."""
    return {name: fingerprint(value) for name, value in normalize_snapshot(state).items()}
