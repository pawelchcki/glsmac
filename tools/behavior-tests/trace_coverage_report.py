#!/usr/bin/env python3
"""Inventory canonical cases, recorded contracts, candidate adapters and state profiles.

A repeat-verified case is a distinct case_sha256 in an active bound record.
An observation is one row in one record. Several editions or suites can record
the same input. Repeat counts describe recording integrity and do not multiply
either total. Candidate implementation is a contract-level declaration that an
adapter can return a full output for at least one fixture. Individual fixtures
can still be unsupported, require assets, or produce a mismatch on replay.
"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

from compare import read_json
from domain_adapters import DOMAIN_ADAPTERS
import glsmac
from trace_audit import ROOT, audit
from trace_catalog import domain_for


# Candidate adapters outside glsmac.py implement these named wire contracts.
# Keep the adapter path with the declaration so it can be checked independently
# of catalog membership. Diagnostic-only projections (e.g. first-city source
# controls) do not produce the full output under the original algorithm ID.
ADAPTERS = {
    **dict.fromkeys(glsmac.ALGORITHMS, "glsmac.py"),
    **DOMAIN_ADAPTERS,
    "economy.base_square_resources.v1": "economy/headless.py",
    "economy.land_worker_resources.v1": "economy/worker_resources_headless.py",
    "game.state_trace.v1": "state_trace/candidate.py",
    "economy.starvation_mineral_credit.v1": "ui/starvation_mineral_headless.py",
    "game.colony_join_base.v1": "ui/colony_join_headless.py",
    "game.faction_identity.v1": "ui/faction_identity_headless.py",
    "game.faction_social_ratings.v1": "ui/faction_ratings_headless.py",
    "game.former_road_movement.v1": "ui/former_movement_headless.py",
    "game.former_work.v1": "ui/former_work_headless.py",
    "game.natural_first_city.v1": "ui/natural_first_city_headless.py",
    "game.road_network.v1": "ui/road_network_headless.py",
    "game.startup_inventory.v1": "ui/startup_inventory_headless.py",
    "game.startup_inventory_sources.v1": "ui/startup_inventory_sources_headless.py",
    "game.unit_selection.v1": "ui/unit_selection_headless.py",
    "game.unit_sentry_lifecycle.v1": "ui/unit_sentry_headless.py",
    "game.unit_wait_state.v1": "ui/unit_selection_headless.py",
    "game.world_base_ownership.v1": "ui/world_base_ownership_headless.py",
    "map.custom_grid_dimensions.v1": "ui/world_dimensions_headless.py",
    "ui.base_open_citizens.v1": "ui/base_open_headless.py",
    "ui.base_open_city_recalc.v1": "ui/base_open_headless.py",
    "ui.base_rename.v1": "ui/base_rename_headless.py",
    "ui.base_resource_hud.v1": "ui/base_resource_hud_headless.py",
    "ui.citizen_job.v1": "ui/citizen_job_headless.py",
    "ui.colony_adjacent_warning.v1": "ui/colony_near_headless.py",
    "ui.colony_found_menu.v1": "ui/colony_found_menu_headless.py",
    "ui.colony_menu_join.v1": "ui/colony_menu_headless.py",
    "ui.custom_planet.v1": "ui/headless.py",
    "ui.custom_size_kind.v1": "ui/size_kind_headless.py",
    "ui.faction_setup.v1": "ui/faction_setup_headless.py",
    "ui.ingame_menu_trace.v1": "ui/ingame_menu_headless.py",
    "ui.initial_directed_research.v1": "ui/research_headless.py",
    "ui.initial_blind_priorities.v1": "ui/research_headless.py",
    "ui.interface_tour_controls.v1": "ui/interface_tour_candidate.py",
    "ui.interface_tour_controls.v2": "ui/interface_tour_headless.py",
    "ui.large_map_warning.v1": "ui/large_map_headless.py",
    "ui.map_dimension_dialog.v1": "ui/dimension_dialog_headless.py",
    "ui.map_size_keyboard.v1": "ui/size_keyboard.py",
    "ui.menu_trace.v1": "ui/headless.py",
    "ui.opening_art.v1": "ui/opening_art_candidate.py",
    "ui.opening_sequence.v1": "ui/opening_sequence_candidate.py",
    "ui.pod_landing.v1": "ui/pod_landing_candidate.py",
    "ui.starvation_dialog.v1": "ui/starvation_dialog_headless.py",
    "ui.starvation_notice_controls.v1": "ui/starvation_notice_controls_headless.py",
    "ui.terraform_menu_presentation.v1": "ui/terraform_presentation_headless.py",
    "ui.terraform_menu_work.v1": "ui/terraform_menu_headless.py",
    "ui.unit_activation_picker.v1": "ui/unit_activation_headless.py",
    "ui.unit_disband.v1": "ui/unit_disband_headless.py",
    "ui.unit_disband_shortcut.v1": "ui/unit_disband_shortcut_headless.py",
    "ui.unit_menu_context.v1": "ui/unit_menu_context_headless.py",
    "ui.unit_menu_orders.v1": "ui/unit_menu_orders_headless.py",
    "ui.unit_orders.v1": "ui/unit_orders_headless.py",
    "ui.unit_recycling.v1": "ui/unit_recycling_headless.py",
    "ui.unit_sentry_activation.v1": "ui/unit_sentry_activation_headless.py",
}


def _scope():
    return dict(records=0, repeat_verified_observations=0, excluded_observations=0)


def coverage(root=ROOT, *, additional_pins=()):
    root = Path(root)
    case_hashes = defaultdict(set)
    observed = Counter()
    excluded = Counter()
    catalogs = defaultdict(_scope)
    uncataloged = _scope()

    def visit(row, request, evidence, outputs):
        algorithms = {case["id"]: case["algorithm"] for case in request["cases"]}
        for observation in evidence["observations"]:
            algorithm = algorithms[observation["id"]]
            if row["excluded"]:
                excluded[algorithm] += 1
            else:
                case_hashes[algorithm].add(observation["case_sha256"])
                observed[algorithm] += 1

        for name in row["catalogs"] or [None]:
            scope = catalogs[name] if name else uncataloged
            scope["records"] += 1
            inactive = row["excluded"] or name in row["archived_catalogs"]
            key = "excluded_observations" if inactive else "repeat_verified_observations"
            scope[key] += len(outputs)

    inventory = audit(root, on_record=visit, additional_pins=additional_pins)
    suite_counts = defaultdict(Counter)
    for suite in inventory["case_suite_inventory"]:
        for algorithm, count in suite["algorithms"].items():
            suite_counts[algorithm]["case_suites"] += 1
            suite_counts[algorithm][suite["status"]] += count

    contracts = {}
    totals = Counter()
    domains = defaultdict(Counter)
    for algorithm, suites in sorted(suite_counts.items()):
        domain = domain_for(algorithm)
        if observed[algorithm]:
            status = "candidate_implemented" if algorithm in ADAPTERS else "original_only"
        elif suites["unobserved"]:
            status = "unobserved"
        else:
            status = "excluded_only"
        counts = {
            "repeat_verified_cases": len(case_hashes[algorithm]),
            "repeat_verified_observations": observed[algorithm],
            "excluded_observations": excluded[algorithm],
            "observed_suite_cases": suites["observed"],
            "unobserved_suite_cases": suites["unobserved"],
            "excluded_suite_cases": suites["excluded"],
        }
        contracts[algorithm] = dict(domain=domain, status=status, candidate_adapter=ADAPTERS.get(algorithm),
                                    case_suites=suites["case_suites"], **counts)
        for summary in (totals, domains[domain]):
            summary.update(counts)
            summary["total_contracts"] += 1
            summary[status + "_contracts"] += 1

    # Include zero-valued status columns so downstream sums work for a single
    # archived suite or a catalog of entirely unimplemented contracts.
    for summary in (totals, *domains.values()):
        for status in ("candidate_implemented", "original_only", "unobserved", "excluded_only"):
            summary.setdefault(status + "_contracts", 0)

    regressions = {}
    for catalog, entries in inventory["catalogs"].items():
        catalogs[catalog]["entries"] = entries
        scripts = read_json(root / catalog).get("suites", [])
        if scripts:
            regressions[catalog] = [{"id": s["id"], "script": s["script"], "domains": s["domains"]}
                                    for s in sorted(scripts, key=lambda s: s["id"])]

    profiles = {}
    for domain, counts in sorted(inventory["domains"].items()):
        with_v1 = counts["v1_profile_checkpoints"]
        observed_points = counts["observed_checkpoints"]
        status = "unobserved"
        if observed_points:
            status = ("legacy_only" if not with_v1 else "v1_only" if with_v1 == observed_points else "mixed")
        profiles[domain] = dict(counts, legacy_checkpoints=observed_points - with_v1, adoption=status)

    return {
        "version": 1, "candidate_executed": False, "summary": dict(totals),
        "domains": {d: dict(v) for d, v in sorted(domains.items())}, "contracts": contracts,
        "catalogs": dict(sorted(catalogs.items())), "uncataloged": uncataloged,
        "executables": inventory["executables"], "suites": inventory["case_suite_inventory"],
        "regression_suites": regressions, "state_trace_checkpoints": inventory["state_trace_checkpoints"],
        "state_trace_domain_profiles": profiles,
        "unbound_archived_runs": inventory["unbound_archived_runs"],
        "unbound_diagnostics": inventory["unbound_diagnostics"],
    }


def markdown(report):
    s = report["summary"]
    lines = [
        "# Trace coverage and contract inventory", "",
        f"{s['repeat_verified_cases']:,} distinct repeat-verified case hashes occur in "
        f"{s['repeat_verified_observations']:,} active observation rows. "
        f"{s['excluded_observations']:,} archived, draft or rejected rows are outside active coverage.",
        "", f"{s['total_contracts']} contracts span {len(report['suites'])} input suites. "
        f"{s['candidate_implemented_contracts']} recorded contracts have candidate implementations. "
        f"{s['original_only_contracts']} have original evidence only. "
        f"{s['unobserved_contracts']} have unobserved inputs and {s['excluded_only_contracts']} have excluded inputs only.",
        "", "Candidate implementation identifies an adapter for at least one fixture. This inventory executes neither game.",
        "", "| Domain | Contracts | Unique verified cases | Active observations | Candidate implemented | Original only |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for domain, row in report["domains"].items():
        lines.append(f"| {domain} | {row['total_contracts']} | {row['repeat_verified_cases']} | "
                     f"{row['repeat_verified_observations']} | {row['candidate_implemented_contracts']} | "
                     f"{row['original_only_contracts']} |")
    lines += ["", "| Executable | SHA-256 | Records | Active observations | Excluded observations |",
              "| --- | --- | ---: | ---: | ---: |"]
    for digest, row in report["executables"].items():
        lines.append(f"| {row['executable'] or 'Other pinned executable'} | {digest} | {row['files']} | "
                     f"{row['active_cases']} | {row['excluded_cases']} |")
    lines += ["", "| Catalog | Entries | Bound records | Active observations | Excluded observations |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for name, row in report["catalogs"].items():
        lines.append(f"| {name} | {row['entries']} | {row['records']} | "
                     f"{row['repeat_verified_observations']} | {row['excluded_observations']} |")
    row = report["uncataloged"]
    lines.append(f"| Outside catalogs | — | {row['records']} | "
                 f"{row['repeat_verified_observations']} | {row['excluded_observations']} |")
    lines += ["", "Catalog rows count shared bindings in each declaring catalog. Global totals count each record once.",
              "", f"State-trace adoption covers {report['state_trace_checkpoints']} active recorded checkpoints.",
              "", "| Profile | Adoption at observed checkpoints | v1 | Legacy | Absent |",
              "| --- | --- | ---: | ---: | ---: |"]
    for domain, row in report["state_trace_domain_profiles"].items():
        lines.append(f"| {domain} | {row['adoption']} | {row['v1_profile_checkpoints']} | "
                     f"{row['legacy_checkpoints']} | {row['unobserved_checkpoints']} |")
    regression_count = sum(len(rows) for rows in report["regression_suites"].values())
    lines += ["", f"The catalog also declares {regression_count} candidate-only regression suites.",
              "", "| Contract | Domain | Evidence and implementation | Adapter | Case suites | Unique verified cases | Active observations |",
              "| --- | --- | --- | --- | ---: | ---: | ---: |"]
    for algorithm, row in report["contracts"].items():
        lines.append(f"| {algorithm} | {row['domain']} | {row['status']} | {row['candidate_adapter'] or '—'} "
                     f"| {row['case_suites']} | {row['repeat_verified_cases']} | {row['repeat_verified_observations']} |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--pin-executable", action="append", default=[], metavar="SHA256")
    args = parser.parse_args(argv)
    try:
        report = coverage(args.root, additional_pins=args.pin_executable)
        print(markdown(report) if args.format == "markdown" else json.dumps(report, indent=2, sort_keys=True))
    except (OSError, ValueError) as error:
        print(f"Trace coverage failed: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
