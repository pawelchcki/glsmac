#!/usr/bin/env python3
"""Record the original Supreme Leader vote at exactly three quarters."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from compare import read_json, validate_observations
from protocol import ProtocolError, load_request, probe_request, write_response
from ui import planetary_supreme_leader_success_original as success
from ui import planetary_supreme_leader_threshold_contract as contract


def fingerprint():
    digest = hashlib.sha256(success.fingerprint().encode())
    for path in (Path(__file__), contract.SOURCE, contract.CASES, contract.DOCUMENT, contract.PRIOR):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def before_threshold():
    record = read_json(contract.PRIOR)
    if record['repeat'] != 2 or record['reference']['adapter_sha256'] != success.fingerprint():
        raise ProtocolError('Original exact threshold needs the accepted 22-vote result')
    return validate_observations(record, read_json(success.contract.CASES))[contract.PRIOR_CASE]


def capture(case, args, directory, previous):
    # The retained recorder takes its population and validator from its contract.
    # Bind just this session to the new population, leaving the recorded source intact.
    failed_opening = success.prior_observation()

    def validate(result, _prior, fixture):
        contract.validate_output(result, previous, fixture)

    profile = SimpleNamespace(POPULATION=contract.POPULATION, MODALS=success.contract.MODALS,
                              SIZE=success.contract.SIZE, SUCCESS=success.contract.SUCCESS,
                              VICTORY_LINE=success.contract.VICTORY_LINE, CHRONICLE_TOPICS=success.contract.CHRONICLE_TOPICS,
                              PRIOR=success.contract.PRIOR, validate_output=validate)
    with patch.object(success, 'contract', profile):
        metadata, output = success.capture(case, args, directory, failed_opening)
    metadata['preceding_success_sha256'] = hashlib.sha256(contract.PRIOR.read_bytes()).hexdigest()
    return metadata, output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets', type=Path, required=True)
    parser.add_argument('--wine', required=True)
    parser.add_argument('--artifacts', type=Path, required=True)
    args = parser.parse_args()
    request = load_request()
    if request != probe_request(read_json(contract.CASES)):
        raise ProtocolError('Undeclared original Supreme Leader exact threshold')
    initial = fingerprint()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix='supreme-leader-threshold-', dir=args.artifacts))
    print(f'Original exact-threshold artifacts: {directory}', file=sys.stderr, flush=True)
    case, = request['cases']
    reference, result = capture(case, args, directory, before_threshold())
    if initial != fingerprint():
        raise ProtocolError('Original exact-threshold recorder changed during capture')
    write_response(dict(reference, contract=contract.ALGORITHM, adapter_sha256=initial),
                   [{'id': case['id'], 'status': 'ok', 'output': result}])


if __name__ == '__main__':
    main()
