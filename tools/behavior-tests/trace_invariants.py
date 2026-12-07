#!/usr/bin/env python3
"""Check reference provenance, output schemas and Classic/SMAX shared-input invariants.

Schema comparisons use top-level output keys and wire types. State-trace
checkpoint and domain structures also pass the existing state-trace validators.
Cross-edition comparisons use the entire typed input and output trees. Each
active Classic observation contributes one comparison or one unpaired case.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys
from typing import NamedTuple

from protocol import ProtocolError, fingerprint
import trace_audit
from trace_mode_layouts import MODE_LAYOUTS


WIRE_TYPE = {dict: "object", list: "array", str: "string", bool: "boolean",
             int: "integer", float: "float", type(None): "null"}
# These public contracts have observed mode, edition or checkpoint-dependent fields.
# Report every literal schema variant even when its contract permits it.
SCHEMA_SOURCES = {
    "base.facility_upkeep.v1": "units_facilities/upkeep-contract.md",
    "base_lifecycle.capture.v1": "base_lifecycle/capture.md",
    "base_lifecycle.growth_and_upkeep.v1": "base_lifecycle/growth.md",
    "combat.artillery_strengths.v1": "classic_smac_deep/combat-world.md",
    "combat.tactical_planetary.v1": "combat_tactical/planetary_contract.md",
    "combat.tactical_promotion.v1": "combat_tactical/promotion_contract.md",
    "combat.tactical_resolution.v1": "combat_tactical/resolution_contract.md",
    "combat.tactical_strength.v1": "classic_smac_combat/strength.md",
    "diplomacy.bilateral_treaty_transitions.v1": "diplomacy_deep/treaty.md",
    "diplomacy.classic_two_party_atrocity.v1": "classic_smac_deep/diplomacy.md",
    "diplomacy.council_agenda_votes_and_terms.v1": "diplomacy_deep/council.md",
    "diplomacy.negotiated_trade.v1": "diplomacy_deep/trade.md",
    "faction.score_and_rankings.v1": "ai_mapgen/score.md",
    "game.setup_roster_resolution.v1": "state_trace/setup-controls/contract-v1.md",
    "game.state_trace.v1": "state_trace/schema-contract.md",
    "planet_events.climate.v1": "planet_events/climate.md",
    "planet_events.game_rules.v1": "planet_events/rules.md",
    "planet_events.pods.v1": "planet_events/pods.md",
    "planet_events.stack_and_sensor.v1": "planet_events/stacks.md",
    "probe.field_quote_base_actions_and_theft_scan.v1": "diplomacy_deep/probe.md",
    "reference.workshop_heavy_transport.v1": "state_trace/design-workshop-heavy-transport.md",
    "smax.faction_rule_effects.v1": "smax_expansion/factions.md",
    "smax_expansion.native.v1": "smax_expansion/native.md",
    "technology.acquisition_and_research.v1": "diplomacy_deep/acquisition.md",
    "technology.ai_valuation_and_selection.v1": "ai_mapgen/tech.md",
    "ui.classic_dogpile_home_slots.v1": "ui/classic-dogpile-home-slots.md",
    "ui.custom_planet.v1": "ui/README.md",
    "ui.planetary_council_locations.v1": "ui/planetary-council-locations.md",
    "unit.mobility_capacity_range.v1": "units_facilities/mobility-contract.md",
    "units_facilities.repair.v1": "units_facilities/repair-contract.md",
}
HURRY = "economy.base_hurry.v1"
HURRY_RECORDS = {"classic": "observations/smac-gog-classic-economy.json",
                 "alien-crossfire": "observations/smacx-gog-2.0-economy-hurry.json"}
# Each published matrix below compares the complete outputs on the same typed
# public input. Pin its sorted (algorithm, input digest, Classic output digest,
# SMAX output digest) tuples for the differing rows in each archive pair.
# Count repeated Classic cases once per occurrence, as the matrices do.
EDITION_BASELINES = {
    "classic_smac/edition-diff.md": {
        ("economy", "economy-hurry"):
            "315573b6c4796ae4f0dcf04f31e526a45d729fb16ee183740205a40e1f6d9f75",
    },
    "classic_smac_chained/edition-diff-chained.md#diplomacy": {
        ("chain-diplomacy", "chained-scenarios-diplomacy-council"):
            "dd499337c5ff5d1c0d7163279adf3972e6b9ebdbe27f5a771ff9d8bca052ea6a",
    },
    "classic_smac_deep/edition-diff-deep.md": {
        ("deep-diplomacy", "diplomacy-probe-morale"):
            "7e53bd8a7751c09d7c4def06ed7c9362c62cb1754a92da2ce086330e06a848ac",
        ("deep-combat-world", "combat-artillery"):
            "bbe2e10267e0db3eb026ad481ca61ab59ba8f96fb83abc9a7a4ccf182c371788",
        ("deep-combat-world", "world-movement"):
            "ac75a1612e2b87f5daea49e0d02a46336fa15d8ad3ba343eb7ae4c62cb1c5e71",
        ("deep-ai-mapgen", "ai-mapgen-tech"):
            "efcf6973ddce3fc3068e9a7c9145c2eb81c8c432c9c4fb233e89fc84bb85d627",
        ("deep-ai-mapgen", "ai-mapgen-score"):
            "20078eebd70ab6a967a6f754268a95ea8000d93e9a002e911b8c7bc5d9e82763",
    },
    "classic_smac_units_base/edition-diff-ub.md": {
        ("ub-units", "units-facilities-mobility"):
            "f74638ef142fca5edd589f624fb260aee31176c5284343c35768da3710d8fe5f",
    },
    "classic_smac_ai/edition-diff-ai.md": {
        ("ai-production", "ai-strategy-production"):
            "70b4dae5b13b4e0b53b2c201c9f02dd97fe17648dbab90fc49e2c56c94748e87",
        ("ai-colony", "ai-strategy-colony"):
            "51a20e6546568edafd2eeb1b998506e03683cd2f6f6a47812cb256b4e829cf8d",
    },
    "classic_smac_combat/edition-diff-ct.md": {
        ("ct-strength", "combat-tactical-strength"):
            "db4cf17404ed49abd805d1439090cb40df50eae650f230e52a3ea4b014e9411f",
        ("ct-resolution", "combat-tactical-resolution"):
            "61a1928966869d3b28037704061a8c0863986e0fdcebd87a41c1284465cd91fb",
    },
    "classic_smac_events/edition-diff-pe.md": {
        ("pe-ecology", "planet-events-native"):
            "4a1790a49eb3f2364003427f3201d8ee3d46bf326cd1d7ef41067a2c81aaccf1",
        ("pe-ecology", "planet-events-climate"):
            "e8c98d96fed9bc694939897fbb35f0fa8275620c065bdb75afedad7714f130a5",
        ("pe-pods-rules", "planet-events-pods"):
            "20bc90ca6559cd2cb10be86e1f72b188208ce7afcd11d0cf15683ece2a555605",
        ("pe-pods-rules", "planet-events-rules"):
            "f462b6a2b357286d49819a7601788216221905e09425cf86fc64bc2a23aef904",
        ("pe-stacks", "planet-events-stacks"):
            "1f74c1a28a38b72f8e992753ffe87f2adcf6e91b18353a7eed300df3da6601fb",
        ("pe-diplomacy", "diplomacy-deep-treaty"):
            "7d152c5b760eafd0b0fcec238b3fadda60791c2f1e49a910f28cfb80c7eb4eca",
        ("pe-diplomacy", "diplomacy-deep-probe"):
            "2e4c6a7ddef0c70be72032967555ad74827d45e65fc585a99350f6b69a59f24b",
        ("pe-diplomacy", "diplomacy-deep-acquisition"):
            "bb50ec9c95ed4850e1e4c19cea6733c3ba981320f01c42fbc86eccb6ec32d09a",
        ("pe-diplomacy-council", "diplomacy-deep-council"):
            "8ee0e4d86465ca26cbba4d4563773f25e1efadc85ad1869fd6b40cea495c899b",
    },
}


def contract_shape(algorithm, inputs, output, shape, edition):
    """Validate contract-specific variations, returning the common field shape."""
    fields = dict(shape)

    def consume(field, *allowed):
        actual = fields.pop(field, "absent")
        if actual not in allowed:
            raise ProtocolError(f"{field} is {actual}, expected {' or '.join(allowed)}")

    if algorithm in MODE_LAYOUTS:
        return _mode_shape(algorithm, inputs, output, fields, consume)
    if algorithm in ("combat.artillery_strengths.v1", "combat.tactical_strength.v1"):
        if edition not in ("classic", "alien-crossfire"):
            raise ProtocolError(f"no documented strength layout for edition {edition}")
        consume("battle_state", "array" if edition == "alien-crossfire" else "absent")
        consume("terrain_label", "null", "string")
    elif algorithm == "base_lifecycle.capture.v1":
        follow = inputs.get("follow_acquisition")
        if type(follow) is not bool:
            raise ProtocolError("expected follow_acquisition boolean")
        if follow:
            consume("tech_picker", "object")
        else:
            consume("tech_picker", "object", "null")
        consume("acquisition", "object" if follow else "null")
    elif algorithm == "diplomacy.classic_two_party_atrocity.v1":
        checkpoint = output.get("checkpoint")
        if checkpoint not in ("before_sanction_notice", "return"):
            raise ProtocolError("unknown Classic atrocity checkpoint")
        consume("sanctions_after_notice", "integer" if checkpoint == "before_sanction_notice" else "absent")
    elif algorithm == "game.setup_roster_resolution.v1":
        consume("leader_prompt_confirmed", "boolean")
        consume("leader_initial_value", "null", "string")
        consume("leader_prompt", "object" if output["leader_prompt_confirmed"] else "null")
    elif algorithm == "game.state_trace.v1":
        consume("diagnostics", "absent", "object")
    elif algorithm == "reference.workshop_heavy_transport.v1":
        if "ship_prototype" not in inputs:
            raise ProtocolError("missing ship_prototype input for workshop output shape")
        for key in ("editor_warnings", "navigation", "placements", "trace"):
            kind = "object" if key == "placements" else "array"
            consume(key, "absent" if inputs["ship_prototype"] is None else kind)
    elif algorithm == "ui.classic_dogpile_home_slots.v1":
        consume("seed_readback", "object" if "seed" in inputs else "absent")
    elif algorithm == "ui.custom_planet.v1":
        if output.get("status") not in ("waiting", "canceled", "confirmed"):
            raise ProtocolError("unknown custom planet selection status")
        consume("parameters", "array" if output["status"] == "confirmed" else "null")
    elif algorithm == "ui.planetary_council_locations.v1":
        actions = inputs.get("actions")
        if not isinstance(actions, list):
            raise ProtocolError("expected Council action list for ballot_state")
        consume("ballot_state", "object" if "open-ballot" in actions else "null")
    return tuple(sorted(fields.items()))


def _mode_shape(algorithm, inputs, output, fields, consume):
    """Match the exact fields for the selected operation, including its endpoint."""
    selector, layouts = MODE_LAYOUTS[algorithm]
    mode = inputs.get(selector)
    if selector in inputs and not isinstance(mode, str):
        raise ProtocolError(f"{selector} must be a string")
    if algorithm == "planet_events.stack_and_sensor.v1" and mode == "placement":
        placement = inputs.get("mode")
        if not isinstance(placement, str):
            raise ProtocolError("expected placement mode")
        mode = (mode, placement)
    elif algorithm == "probe.field_quote_base_actions_and_theft_scan.v1" and mode == "field":
        if "notice" in output:
            mode = (mode, "notice")
        elif "closed_before_offer" in output:
            if output["closed_before_offer"] is not True:
                raise ProtocolError("expected closed_before_offer checkpoint")
            mode = (mode, "closed")
        else:
            mode = (mode, "offer")

    expected = layouts.get(mode)
    if expected is None:
        raise ProtocolError(f"unknown {selector} {mode!r}")
    if algorithm == "base_lifecycle.growth_and_upkeep.v1" and mode == "growth":
        storage = output.get("storage_after_nutrients")
        if type(storage) is not int:
            raise ProtocolError("expected integer storage_after_nutrients")
        consume("threshold", "null" if storage < 0 else "integer")
    elif algorithm == "combat.tactical_planetary.v1":
        if mode == "blast":
            consume("target_slot", "null" if output.get("next_action") == "sweep_complete" else "integer")
        elif mode == "atrocity":
            victims = (inputs.get("base_owner"), inputs.get("unit_owner"))
            consume("diplomacy_after", "absent" if victims == (-1, -1) else "object")
    elif algorithm == "combat.tactical_resolution.v1":
        if mode == "gas_decision":
            consume("diplomacy_after", "object" if output.get("activated") else "absent")
        elif mode == "elimination":
            consume("single_kill_result", "integer" if inputs.get("operation") == "unit" else "null")
        elif mode == "amphibious":
            # A local rejection can end silently. A notification dispatch also
            # writes its substitution, independently observed at that endpoint.
            consume("message", "string" if output.get("substitution") else "null")
    elif algorithm == "diplomacy.bilateral_treaty_transitions.v1" and mode == "contact":
        dispatch = output.get("checkpoint") == "invitation_dispatch"
        consume("return_value", "null" if dispatch else "integer")
    elif algorithm == "diplomacy.council_agenda_votes_and_terms.v1" and mode == "purchase":
        kind = "integer" if output.get("decision") == "terms" else "null"
        consume("energy_quote", kind)
        consume("vote_requested_in_terms", kind)
    elif algorithm == "planet_events.climate.v1":
        if mode == "spawn":
            consume("requested", "object", "null")
            consume("pool_result", "null" if output["requested"] is None else "string")
        elif mode == "pearls":
            native_kill = inputs.get("defeated_owner") == 0 and inputs.get("killer_owner") != 0
            consume("lifecycle", "integer" if native_kill else "null")
    elif algorithm == "planet_events.game_rules.v1" and mode == "event_draw":
        if output.get("checkpoint") == "event_index_drawn":
            consume("base_draw", "integer")
            consume("event_index", "integer")
        else:
            consume("base_draw", "integer", "null")
            consume("event_index", "null")
    elif algorithm == "planet_events.pods.v1":
        if mode == "artifact_pod":
            consume("spawn_arguments", "array" if output.get("route") == "spawn_call" else "null")
        elif mode == "artifact_base":
            consume("call_vehicle", "null" if output.get("route") == "continue" else "integer")
        elif mode == "artifact_study":
            consume("award_arguments", "array", "null")
            consume("base_flags", "null" if inputs.get("base") == -1 else "integer")
    elif algorithm == "planet_events.stack_and_sensor.v1" and mode == "design":
        consume("coast_index", "integer" if inputs.get("use_base") else "null")
    elif algorithm == "smax.faction_rule_effects.v1":
        if mode == "tech_share":
            consume("counted_owners", "integer", "null")
            if output["counted_owners"] is None:
                consume("share_call", "null")
            else:
                consume("share_call", "object", "null")
        elif mode == "tech_conquest":
            requested = inputs.get("spoils") or inputs.get("techsteal")
            consume("steal_call", "object" if requested else "null")
    if fields != expected:
        raise ProtocolError(f"fields for {selector} {mode!r}: expected {expected}, got {fields}")
    return ()


class Sample(NamedTuple):
    record: str
    case: str
    digest: str


def _verified_differences(samples, active_records, problems):
    # A missing baseline in a partial evidence root grants no exceptions.
    # Require both published archive paths under their expected executable.
    pins = {}
    for source, pairs in EDITION_BASELINES.items():
        for (classic, smax), pin in pairs.items():
            left = f"observations/smac-gog-classic-{classic}.json"
            right = f"observations/smacx-gog-2.0-{smax}.json"
            if left in active_records["classic"] and right in active_records["alien-crossfire"]:
                pins[left, right] = source, pin

    rows = defaultdict(list)
    for (algorithm, key), sides in samples.items():
        classic, expansion = sides.get("classic"), sides.get("alien-crossfire")
        if not classic or not expansion:
            continue
        peers = {(s.record, s.digest) for s in expansion}
        for sample in classic:
            for peer, digest in peers:
                pair = sample.record, peer
                if pair in pins and sample.digest != digest:
                    rows[pair].append((algorithm, key, sample.digest, digest))

    accepted = set()
    reports = []
    for pair, (source, pin) in sorted(pins.items()):
        differences = rows[pair]
        verified = fingerprint(sorted(differences)) == pin
        report = dict(source=source, classic=pair[0], smax=pair[1],
                      differing_classic_cases=len(differences), verified=verified)
        reports.append(report)
        if verified:
            accepted.update(differences)
        else:
            problems("edition_baseline", "published Classic/SMAX differences changed", **report)
    return accepted, reports


def _edition_report(samples, active_records, problems):
    accepted, baselines = _verified_differences(samples, active_records, problems)
    by_contract = defaultdict(Counter)
    totals = Counter()
    for (algorithm, key), sides in sorted(samples.items()):
        classic, expansion = sides.get("classic", []), sides.get("alien-crossfire", [])
        counts = by_contract[algorithm]
        if not classic or not expansion:
            counts["classic_unpaired" if classic else "smax_unpaired"] += len(classic or expansion)
            continue
        counts["shared_inputs"] += 1
        counts["paired_classic_cases"] += len(classic)
        if any(len({s.digest for s in rows}) != 1 for rows in (classic, expansion)):
            counts["ambiguous"] += len(classic)
            conflicting = next(rows for rows in (classic, expansion) if any(s.digest != rows[0].digest for s in rows))
            other = next(s for s in conflicting if s.digest != conflicting[0].digest)
            problems("edition_pair", "same edition has conflicting outputs on a shared input",
                     algorithm=algorithm, input_sha256=key, first=conflicting[0]._asdict(), other=other._asdict())
        elif classic[0].digest == expansion[0].digest:
            counts["equal"] += len(classic)
        elif (algorithm, key, classic[0].digest, expansion[0].digest) in accepted:
            counts["documented_differences"] += len(classic)
        else:
            counts["unexpected_differences"] += len(classic)
            problems("edition_pair", "unexpected difference on a shared input",
                     algorithm=algorithm, input_sha256=key, classic=classic[0]._asdict(),
                     smax=expansion[0]._asdict())

    for counts in by_contract.values():
        totals.update(counts)
    keys = ("shared_inputs", "paired_classic_cases", "equal", "documented_differences",
            "unexpected_differences", "ambiguous", "classic_unpaired", "smax_unpaired")
    hurry = next((b for b in baselines if b["classic"] == HURRY_RECORDS["classic"]), None)
    return {"summary": {key: totals[key] for key in keys}, "baselines": baselines,
            "contracts": {a: dict(sorted(c.items())) for a, c in sorted(by_contract.items())},
            "hurry_baseline_present": hurry is not None, "hurry_baseline_verified": bool(hurry and hurry["verified"])}


def verify(root=trace_audit.ROOT, *, strict_uniform=False, additional_pins=()):
    raw_shapes = defaultdict(Counter)
    common_shapes = {}
    samples = defaultdict(lambda: defaultdict(list))
    active_records = defaultdict(set)
    issues = Counter()
    examples = []
    checked = Counter()

    def problem(check, reason, **context):
        issues[check] += 1
        if issues[check] <= 12:
            examples.append(dict(check=check, reason=reason, **context))

    def observe(row, suite, _evidence, outputs):
        path, edition = row["record"], row["edition"]
        excluded = bool(row["excluded"])
        checked["record_files"] += 1
        if not excluded:
            active_records[edition].add(path)
        for case in suite["cases"]:
            ident, algorithm, inputs = case["id"], case["algorithm"], case["input"]
            output = outputs[ident]
            checked["excluded_cases" if excluded else "active_cases"] += 1
            raw = tuple(sorted((k, WIRE_TYPE[type(v)]) for k, v in output.items()))
            raw_shapes[algorithm][raw] += 1
            try:
                shape = (contract_shape(algorithm, inputs, output, raw, edition)
                         if algorithm in SCHEMA_SOURCES else raw)
                expected, source = common_shapes.setdefault(algorithm, (shape, (path, ident)))
                if shape != expected:
                    problem("schema", "different top-level output fields or types", algorithm=algorithm,
                            record=path, case=ident, expected_from=source, expected=dict(expected), actual=dict(shape))
            except ProtocolError as error:
                problem("schema", str(error), algorithm=algorithm, record=path, case=ident)
            if excluded or edition not in ("classic", "alien-crossfire"):
                continue
            key, digest = fingerprint(inputs), fingerprint(output)
            samples[algorithm, key][edition].append(Sample(path, ident, digest))

    inventory = None
    try:
        inventory = trace_audit.audit(Path(root), on_record=observe, additional_pins=additional_pins)
        if not checked["record_files"]:
            problem("provenance_or_structure", "no repeat-bound reference records found")
    except (OSError, ValueError) as error:
        problem("provenance_or_structure", str(error))

    editions = _edition_report(samples, active_records, problem) if inventory is not None else None
    variants = {alg: {"contract_source": SCHEMA_SOURCES.get(alg),
                      "shapes": [{"fields": dict(shape), "cases": n} for shape, n in sorted(shapes.items())]}
                for alg, shapes in sorted(raw_shapes.items()) if len(shapes) > 1}
    if strict_uniform:
        for algorithm in variants:
            problem("literal_schema", "multiple literal output shapes", algorithm=algorithm)
    return {"version": 1, "candidate_executed": False, "passed": not issues,
            "strict_uniform": strict_uniform,
            "scan_complete": inventory is not None, "record_files_checked": checked["record_files"],
            "active_cases_checked": checked["active_cases"], "excluded_cases_checked": checked["excluded_cases"],
            "unbound_archived_runs": inventory["unbound_archived_runs"] if inventory else None,
            "unbound_diagnostics": inventory["unbound_diagnostics"] if inventory else None,
            "contracts_checked": len(raw_shapes), "literal_schema_uniformity": (not variants if inventory is not None else None),
            "schema_variants": variants, "cross_edition": editions,
            "violations": dict(sorted(issues.items())), "examples": examples}


def markdown(report):
    result = "passed" if report["passed"] else "failed"
    lines = ["# Reference invariants", "",
             f"Verification {result}. Checked {report['record_files_checked']} bound records, "
             f"{report['active_cases_checked']} active and {report['excluded_cases_checked']} "
             f"archived, draft or rejected cases across {report['contracts_checked']} contracts."]
    if report["scan_complete"]:
        lines += ["", f"The inventory also contains {len(report['unbound_archived_runs'])} unbound archive runs "
                  f"and {len(report['unbound_diagnostics'])} unbound diagnostics."]
    else:
        lines += ["", "Reference scan incomplete."]
    if report["schema_variants"]:
        lines += ["", "## Contracts with multiple literal output schemas", "",
                  "| Algorithm | Observed field layouts | Contract |", "| --- | ---: | --- |"]
        for algorithm, row in report["schema_variants"].items():
            source = row["contract_source"]
            citation = f"[{source}]({source})" if source else "undeclared"
            lines.append(f"| {algorithm} | {len(row['shapes'])} | {citation} |")
    if report["cross_edition"]:
        result = report["cross_edition"]
        counts = result["summary"]
        lines += ["", "## Classic and Alien Crossfire", "",
                  f"The two editions share {counts['shared_inputs']} distinct contract/input pairs. "
                  "Counts below use one comparison per Classic observation.", "",
                  "| Equal | Documented differences | Unexpected differences | Ambiguous | Classic unpaired | SMAX unpaired |",
                  "| ---: | ---: | ---: | ---: | ---: | ---: |",
                  "| " + " | ".join(str(counts[k]) for k in ("equal", "documented_differences", "unexpected_differences",
                                                            "ambiguous", "classic_unpaired", "smax_unpaired")) + " |"]
        if result["baselines"]:
            counts = Counter()
            for row in result["baselines"]:
                if row["verified"]:
                    counts[row["source"]] += row["differing_classic_cases"]
            if counts:
                lines += ["", "| Published edition comparison | Verified differing Classic cases |",
                          "| --- | ---: |"]
                for source, number in sorted(counts.items()):
                    lines.append(f"| [{source}]({source}) | {number} |")
    if report["violations"]:
        lines += ["", "## Violations", ""]
        lines.extend(f"- {k}: {n}" for k, n in report["violations"].items())
        lines += ["", "Examples (up to twelve per check)", "", "```json",
                  json.dumps(report["examples"], indent=2, sort_keys=True), "```"]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=trace_audit.ROOT)
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    parser.add_argument("--strict-uniform", action="store_true",
                        help="fail on every literal schema variant, including declared optional or nullable fields")
    parser.add_argument("--pin-executable", action="append", default=[], metavar="SHA256",
                        help="include an additional explicitly pinned original executable")
    args = parser.parse_args(argv)
    report = verify(args.root, strict_uniform=args.strict_uniform, additional_pins=args.pin_executable)
    print(json.dumps(report, indent=2, sort_keys=True) if args.format == "json" else markdown(report))
    return int(not report["passed"])


if __name__ == "__main__":
    sys.exit(main())
