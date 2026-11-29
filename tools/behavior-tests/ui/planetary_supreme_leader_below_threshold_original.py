#!/usr/bin/env python3
"""Record the original Supreme Leader victory with 20 of 27 weighted votes."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import planetary_supreme_leader_below_threshold_contract as contract
from ui import planetary_supreme_leader_success_original as success
from ui import planetary_supreme_leader_threshold_original as threshold


def fingerprint():
    digest = hashlib.sha256(threshold.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def preceding_threshold():
    record = read_json(contract.PRIOR)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != threshold.fingerprint():
        raise ProtocolError('Original near-threshold vote needs the accepted exact three-quarters result')
    return validate_observations(record, read_json(threshold.contract.CASES))[contract.PRIOR_CASE]


def capture(case, args, directory, prior):
    failed_opening = success.prior_observation()

    def validate(output, _opening, fixture):
        contract.validate_output(output, prior, fixture)

    baseline = success.contract
    profile = SimpleNamespace(POPULATION=contract.POPULATION, MODALS=baseline.MODALS, SIZE=baseline.SIZE,
                              SUCCESS=baseline.SUCCESS, VICTORY_LINE=baseline.VICTORY_LINE,
                              CHRONICLE_TOPICS=baseline.CHRONICLE_TOPICS, PRIOR=baseline.PRIOR,
                              validate_output=validate)
    # Bind only the population parameter and comparator for this session.
    with patch.object(success, 'contract', profile):
        metadata, output = success.capture(case, args, directory, failed_opening)
    metadata['preceding_threshold_sha256'] = hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest()
    return metadata, output

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Supreme Leader 20-vote route')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='supreme-leader-below-threshold-', dir=args.artifacts))
    print(f'Original near-threshold artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    reference, result = capture(case, args, directory, preceding_threshold())
    if initial != fingerprint():
        raise ProtocolError('Original near-threshold recorder changed during capture')
    write_response(dict(reference, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
