"""Run extracted O1 cases, candidate history-reference cases and defect controls.
Reads only fixtures. Expected answers are consumed by assess.py separately.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from o1_checker import judge, CHECKER_VERSION
from history_reader import canonical, evaluate

ROOT = Path(__file__).resolve().parent.parent
O1_CONTROLS = [
    ('ignore_action_digest', 'P09', 'sufficiency'),
    ('ignore_current_policy', 'P02', 'sufficiency'),
    ('count_duplicate_approvals', 'P05', 'sufficiency'),
    ('ignore_eligible_actors', 'P10', 'sufficiency'),
]
HISTORY_CONTROLS = [
    ('always_unresolved', 'H1'),
    ('ignore_reachability', 'H2'),
    ('ignore_digest', 'H3'),
    ('ignore_dispatch_boundary', 'H4'),
    ('assume_pending_applies', 'H5'),
    ('ignore_completeness', 'H6'),
]


def load_cases(directory):
    cases = {}
    for path in sorted(directory.glob('*.json')):
        case = json.loads(path.read_text())
        if path.stem != case['id'] or case['id'] in cases:
            raise ValueError(f'case identity mismatch: {path.name}')
        cases[case['id']] = case
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures', type=Path, default=ROOT / 'fixtures')
    args = parser.parse_args()
    existing = load_cases(args.fixtures / 'existing')
    additional = load_cases(args.fixtures / 'additional')
    if set(existing) != {f'P{i:02d}' for i in range(1, 11)} or set(additional) != {f'H{i}' for i in range(1, 7)}:
        raise ValueError('unexpected case set')
    result = {'checker_version': CHECKER_VERSION, 'python': sys.version.split()[0],
              'existing': [], 'additional': [], 'existing_mutants': [], 'additional_mutants': []}
    for ident, case in existing.items():
        result['existing'].append({'id': ident, 'input_sha256': sha256(canonical(case['record'])).hexdigest(),
                                   'observed': judge(case['record'])})
    for ident, case in additional.items():
        result['additional'].append({'id': ident, 'input_sha256': sha256(canonical(case)).hexdigest(),
                                     'observed': evaluate(case)})
    for defect, ident, axis in O1_CONTROLS:
        result['existing_mutants'].append({'defect': defect, 'id': ident, 'axis': axis,
                                           'observed': judge(existing[ident]['record'], defect)[axis]})
    for defect, ident in HISTORY_CONTROLS:
        observed = evaluate(additional[ident], defect)
        result['additional_mutants'].append({'defect': defect, 'id': ident,
                                            'observed_history_status': observed['history_resolution']['status'],
                                            'observed_dispatch': observed['o1']['dispatch']})
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
