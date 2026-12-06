"""Shared registry of clean-room domain candidate adapters.

Imported by both replay_diff.py (for live dispatch) and trace_coverage_report.py
/ contract_registry.py (for coverage and unimplemented-contract reporting) so
every implemented contract is tracked from one source of truth.
"""

import importlib

import glsmac


DOMAIN_ADAPTER_MODULES = (
    "candidate_combat",
    "candidate_economy",
    "candidate_world_unit",
    "candidate_diplomacy_ai",
    "candidate_tactical_combat",
    "candidate_base_lifecycle",
    "candidate_planet_diplomacy",
    "candidate_map_tech_score",
    "candidate_chained_scenarios",
    "candidate_smax_ai",
)

DOMAIN_ADAPTERS = {}
for _module_name in DOMAIN_ADAPTER_MODULES:
    _module = importlib.import_module(_module_name)
    for _algorithm in _module.ALGORITHMS:
        if _algorithm in DOMAIN_ADAPTERS or _algorithm in glsmac.ALGORITHMS:
            raise RuntimeError(f"duplicate candidate adapter route for {_algorithm}")
        DOMAIN_ADAPTERS[_algorithm] = f"{_module_name}.py"
