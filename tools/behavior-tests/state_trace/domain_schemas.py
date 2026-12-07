"""Optional world-checkpoint domains. New profiles use schema="<domain>.v1".

Field names and required types are specified by the records below. All rows
are closed. Maps keyed by player or city include the complete current roster
or city inventory, including opponents. Ordered arrays compare in wire order.
An omitted domain is unobserved, an empty event list is observed inactivity.

* diplomacy: player_order gives mask bit positions (first ID = least significant
  bit). Each player's masks cover pact, treaty, vendetta, truce, commlink and
  infiltrator. Directed peer rows record friction points and commerce credits.
  sunspots_turns is the remaining duration.
* council: governor/winner are nullable roster IDs, proposal a nullable rule ID.
  seats is keyed by seated player. Weight is a vote count. A null vote is uncast;
  a cast vote is a player ID or yes/no/abstain. Cooldowns are turns by proposal.
* social_engineering: models are native choice IDs in politics, economics,
  values, future-society order. Ratings use native order (economy, efficiency,
  support, talent, morale, police, growth, planet, probe, industry, research).
  Allocation is integer percent totaling 100; credits and upkeep use energy.
* research: target_id is -1 for no target. accumulated is labs already invested.
  Both owned and available lists use distinct, nonnegative native technology IDs.
* workshop: each faction lists occupied design slots. Slot numbers, component
  and ability IDs are nonnegative native integers. Empty catalogs are valid.
* combat_event: ordered events identify logical units, even if killed before
  the checkpoint. Odds are integer relative weights. Damage is integer hit
  points inflicted on each side, modifiers are signed percentages by named
  effect and side. Casualties and retreat use logical unit IDs.
* probe_event: ordered events identify the acting unit and the action's logical
  target (unit, base or faction). Cost is energy credits, morale is a native
  integer rating, and success/caught/escaped are individually observed booleans.
* ecology: city eco-damage points, faction clean-mineral allowances, global
  warming and sea-level steps use integer native units. Fungal blooms are
  ordered tile positions in native map coordinates since the prior checkpoint.
* presentation: ordered events since the prior checkpoint, timed in integer
  milliseconds from scenario start. Window/dialog events carry visible text,
  widget events carry focus and selection, media requests carry the asset ID,
  animation events carry frame index and requested duration in milliseconds.

Older untagged projections remain recognizable by their field sets. Their
narrower observations stay in their original units and compare verbatim.
Standalone presentation.trace.v1 continues to use presentation_schema.py.
"""

from protocol import ProtocolError
from state_trace.presentation import CLOCK, SCHEMA as RAW_PRESENTATION

DOMAIN_NAMES = (
    "diplomacy", "council", "social_engineering", "research", "workshop",
    "combat_event", "probe_event", "ecology", "presentation",
)


def _require(condition, path, message):
    if not condition:
        raise ProtocolError(f"{path}: {message}")


def _type(expected):
    def validate(value, path):
        _require(type(value) is expected, path, f"expected {expected.__name__}")
    return validate


integer, string, boolean = _type(int), _type(str), _type(bool)
object_type, array_type = _type(dict), _type(list)


def identifier(value, path):
    string(value, path)
    _require(bool(value), path, "expected a nonempty identifier")


def count(value, path):
    integer(value, path)
    _require(value >= 0, path, "expected a nonnegative integer")


def _one_of(options):
    def validate(value, path):
        identifier(value, path)
        _require(value in options, path, f"unknown value {value!r}")
    return validate


def _nullable(check):
    def validate(value, path):
        if value is not None:
            check(value, path)
    return validate


def _array(check, length=None, unique=False):
    def validate(value, path):
        array_type(value, path)
        if length is not None:
            _require(len(value) == length, path, f"expected {length} entries")
        for index, item in enumerate(value):
            check(item, f"{path}[{index}]")
        if unique:
            # Used only with scalar-ID validators.
            _require(len(value) == len(set(value)), path, "duplicate entry")
    return validate


def _map(check, keys=None):
    def validate(value, path):
        object_type(value, path)
        if keys is not None:
            _require(set(value) == keys, path, "keys differ from the checkpoint inventory")
        for key, item in value.items():
            identifier(key, path)
            check(item, f"{path}[{key!r}]")
    return validate


def _record(**fields):
    def validate(value, path):
        object_type(value, path)
        _require(value.keys() == fields.keys(), path, f"expected fields {', '.join(fields)}")
        for key, check in fields.items():
            check(value[key], f"{path}.{key}")
    return validate


def _profile(domain, **fields):
    return _record(schema=_one_of((domain + ".v1",)), **fields)


IDS = _array(count, unique=True)
MODELS = _array(count, length=4)
RATINGS = _array(integer, length=11)
MASKS = ("pact", "treaty", "vendetta", "truce", "commlink", "infiltrator")
RELATION = _record(friction=integer, commerce=count)
DESIGN = _record(slot=count, chassis=count, weapon=count, armor=count, reactor=count,
                 abilities=IDS, prototyped=boolean, obsolete=boolean)
ALLOCATION = _record(econ=count, psych=count, labs=count)


def _diplomacy(value, path, roster):
    def mask(value, path):
        count(value, path)
        _require(value.bit_length() <= len(roster), path, "mask contains a non-roster bit")

    player = _record(relations=_map(RELATION), **{name: mask for name in MASKS})
    _profile("diplomacy", player_order=_array(_one_of(roster), unique=True),
             players=_map(player, roster), sunspots_turns=count)(value, path)
    _require(set(value["player_order"]) == roster, path, "player_order must cover the roster")
    for owner, row in value["players"].items():
        _require(set(row["relations"]) == roster - {owner}, f"{path}.players[{owner!r}].relations",
                 "expected one directed relation per other player")


def _council(value, path, roster):
    member = _one_of(roster)
    vote = _nullable(_one_of(roster | {"yes", "no", "abstain"}))
    _profile("council", phase=_one_of(("idle", "convened", "nomination", "proposal", "voting", "resolved")),
             governor=_nullable(member), winner=_nullable(member), proposal=_nullable(identifier),
             seats=_map(_record(weight=count, vote=vote)), cooldowns=_map(count))(value, path)
    _require(value["seats"].keys() <= roster, path, "seat for a non-roster player")
    for seat in value["seats"].values():
        choice = seat["vote"]
        if choice in roster:
            _require(choice in value["seats"], path, "vote for an unseated player")


def _social(value, path, roster):
    row = _record(models=MODELS, ratings=RATINGS, allocation=ALLOCATION, credits=integer, upkeep=count)
    _profile("social_engineering", players=_map(row, roster))(value, path)
    for owner, row in value["players"].items():
        _require(sum(row["allocation"].values()) == 100, f"{path}.players[{owner!r}].allocation",
                 "energy allocation must total 100 percent")


def _target(value, path):
    integer(value, path)
    _require(value >= -1, path, "expected a technology ID or -1")


def _research(value, path, roster):
    row = _record(target_id=_target, accumulated=count, owned_tech_ids=IDS,
                  mode=_one_of(("blind", "directed")), available_tech_ids=IDS)
    _profile("research", players=_map(row, roster))(value, path)


def _workshop(value, path, roster):
    _profile("workshop", players=_map(_array(DESIGN), roster))(value, path)
    for owner, catalog in value["players"].items():
        slots = [design["slot"] for design in catalog]
        _require(len(set(slots)) == len(slots), f"{path}.players[{owner!r}]", "duplicate design slot")


COMBAT = _record(attacker=identifier, defender=identifier, domain=_one_of(("land", "sea", "air")),
                 odds=_record(attacker=count, defender=count),
                 modifiers=_record(attacker=_map(integer), defender=_map(integer)),
                 damage=_record(attacker=count, defender=count), casualties=_array(identifier, unique=True),
                 retreat=_nullable(identifier), artillery=boolean, psi=boolean, air=boolean, naval=boolean)
PROBE = _record(actor=identifier, target=identifier, action=identifier, energy_cost=count,
                morale=integer, success=boolean, caught=boolean, escaped=boolean)
TILE = _record(x=integer, y=integer)


def _combat(value, path):
    _profile("combat_event", events=_array(COMBAT))(value, path)
    for index, event in enumerate(value["events"]):
        location = f"{path}.events[{index}]"
        _require(event["attacker"] != event["defender"], location, "combatants must differ")
        _require(any(event["odds"].values()), location, "both odds weights are zero")
        if event["retreat"] is not None:
            _require(event["retreat"] in (event["attacker"], event["defender"]), location,
                     "unknown retreating combatant")
            _require(event["retreat"] not in event["casualties"], location, "retreating casualty")


def _ecology(value, path, roster, cities):
    _profile("ecology", cities=_map(_record(eco_damage=count), cities),
             players=_map(_record(clean_minerals=count), roster),
             global_warming_steps=integer, sea_level_steps=integer,
             fungal_blooms=_array(TILE))(value, path)


def _ui_event(value, path):
    object_type(value, path)
    channel = value.get("channel")
    common = dict(channel=identifier, id=identifier, at_ms=count)
    if channel in ("window", "dialog"):
        check = _record(**common, kind=_one_of(("open", "update", "close")), text=string)
    elif channel == "widget":
        check = _record(**common, kind=_one_of(("create", "update", "destroy")), text=string,
                        focused=boolean, selected=boolean)
    elif channel in ("audio", "music", "video"):
        check = _record(**common, kind=_one_of(("request", "start", "pause", "stop", "end")),
                        source=identifier)
    elif channel == "animation":
        check = _record(**common, kind=_one_of(("request", "start", "frame", "stop", "end")),
                        source=identifier, frame=count, duration_ms=count)
    else:
        raise ProtocolError(f"{path}: unknown presentation channel {channel!r}")
    check(value, path)


def _presentation(value, path):
    _profile("presentation", events=_array(_ui_event))(value, path)
    times = [event["at_ms"] for event in value["events"]]
    _require(times == sorted(times), path, "presentation events break time order")


# Historical field layouts from frozen projections. Their scenario-specific
# recorders/contracts own the interpretation of UI paint and terrain internals.
LEGACY_RELATION = _record(energy=integer, **{
    key: _array(integer, length=8) for key in ("agenda", "friction", "last_spoke", "native_counter", "patience", "status")
})
LEGACY_SOCIAL = _record(models=MODELS, pending_models=MODELS, ratings=RATINGS,
                        pending_ratings=RATINGS, energy=integer, upheaval_cost_paid=integer)
LEGACY_RESEARCH = _record(owned_tech_ids=IDS, target_id=_target, accumulated=count)

RECT = _array(integer, 4)
VIEW_SIZE = _array(count, 2)
NATIVE_VIEW = _record(camera=_array(integer, 11), hud_mode=integer, modal_state=integer,
                      battle_rectangles=_map(RECT))
PAINT = _record(elements=_map(object_type), size=VIEW_SIZE, space=identifier)
LABEL = _record(bounds=RECT, glyph_bounds=RECT, label=string)
TEXT = _record(glyph_bounds=RECT, text=string)
LEGACY_VIEWS = [
    dict(native=NATIVE_VIEW, paint=PAINT),
    dict(native=NATIVE_VIEW, painted=PAINT),
    dict(event_index=count, native=NATIVE_VIEW, painted=PAINT),
    dict(elements=_map(object_type), size=VIEW_SIZE, space=identifier, view=identifier),
    dict(ok=LABEL, size=VIEW_SIZE, space=identifier, text=_array(object_type), view=identifier),
    dict(caption=TEXT, choices=_array(_record(bounds=RECT, highlighted=boolean, text=string)),
         editor_locations=_record(elements=_array(object_type), size=VIEW_SIZE, space=identifier), ok=RECT),
    dict(city=TEXT, edit_base=RECT, population=_record(bounds=RECT, population=integer,
                                                       digit=_record(bounds=RECT, label=string))),
    {"edit-secret-projects": LABEL},
    dict(cancel=LABEL, ok=LABEL, rows=_array(object_type), title=_record(glyph_bounds=RECT, label=string)),
    dict(channel=integer, choices=_array(string), elements=_array(object_type), selected=integer,
         size=VIEW_SIZE, space=identifier, view=identifier),
]


def _old_presentation(value, path):
    if "schema" in value:
        raw = value["schema"] == RAW_PRESENTATION
        inventory = "nodes" if raw else "objects"
        event = (_record(seq=count, target=identifier, kind=identifier, data=object_type) if raw else
                 _record(seq=count, after_input=identifier, domain=identifier, kind=identifier,
                         object_id=identifier, fields=object_type))
        _record(schema=_one_of((RAW_PRESENTATION, "presentation.trace.v1")),
                clock=_record(kind=_one_of((CLOCK["kind"],)), unit=_one_of((CLOCK["unit"],))),
                focus=_nullable(identifier), modal_stack=_array(identifier, unique=True),
                events=_array(event), media=_map(object_type), **{inventory: _map(object_type)})(value, path)
        return
    for layout in LEGACY_VIEWS:
        if value.keys() == layout.keys():
            _record(**layout)(value, path)
            return
    raise ProtocolError(f"{path}: unrecognized presentation snapshot")


def _legacy(domain, value, path, roster, cities):
    if domain == "presentation":
        _old_presentation(value, path)
    elif domain == "research":
        # The earlier accounting profile records only a science counter per player.
        counters = all(type(row) is dict and row.keys() == {"science"} for row in value.values())
        _map(_record(science=count) if counters else LEGACY_RESEARCH, roster)(value, path)
    elif domain == "social_engineering":
        _map(LEGACY_SOCIAL, roster)(value, path)
    elif domain == "diplomacy":
        _record(commlink=integer, modal=integer, peer_slot=integer, session=integer,
                relationships=_map(LEGACY_RELATION, roster))(value, path)
    elif domain == "ecology":
        tile = _array(integer, 11)
        terrain_view = _record(tile_count=count, census_sha256=identifier,
                               changes_from_entry=_array(_record(before=tile, after=tile)),
                               fungus_tiles=_array(_array(integer, 2)))
        terrain = {"terrain": terrain_view} if "terrain" in value else {}
        _record(cities=_map(_record(damage=integer, facility_ids=IDS), cities),
                faction_counters=_map(_record(clean_minerals_modifier=integer, ecology_accumulator=integer), roster),
                treasuries=_map(_record(credits=integer, facility_maintenance=integer), roster),
                **terrain)(value, path)
    else:
        raise ProtocolError(f"{path}: missing schema {domain}.v1")


def validate_domain(domain, value, checkpoint_id, state, roster):
    """Validate a present optional domain. Unknown extension objects stay opaque."""
    path = f"checkpoint {checkpoint_id} {domain}"
    object_type(value, path)
    if domain not in DOMAIN_NAMES:
        return
    cities = {base["id"] for base in state["bases"]} if domain == "ecology" else None
    # Player IDs in v1 are arbitrary nonempty strings, including "schema".
    legacy_player_map = (domain in ("research", "social_engineering") and
                         type(value.get("schema")) is dict and value.keys() == roster)
    if "schema" not in value or legacy_player_map or (
        domain == "presentation" and value["schema"] in (RAW_PRESENTATION, "presentation.trace.v1")
    ):
        # In the original outbreak traces native life owns actors but does not
        # participate in the seven factions' research, treasuries or minerals.
        if domain in ("ecology", "research") and any(
            row["id"] == "player:0" and row.get("faction") == "NATIVE LIFE" for row in state["players"]
        ):
            inventory = value.get("faction_counters") if domain == "ecology" else value
            if type(inventory) is dict and "player:0" not in inventory:
                roster = roster - {"player:0"}
        _legacy(domain, value, path, roster, cities)
        return
    _one_of((f"{domain}.v1",))(value["schema"], f"{path}.schema")
    if domain == "diplomacy":
        _diplomacy(value, path, roster)
    elif domain == "council":
        _council(value, path, roster)
    elif domain == "social_engineering":
        _social(value, path, roster)
    elif domain == "research":
        _research(value, path, roster)
    elif domain == "workshop":
        _workshop(value, path, roster)
    elif domain == "combat_event":
        _combat(value, path)
    elif domain == "probe_event":
        _profile(domain, events=_array(PROBE))(value, path)
    elif domain == "ecology":
        _ecology(value, path, roster, cities)
    elif domain == "presentation":
        _presentation(value, path)
