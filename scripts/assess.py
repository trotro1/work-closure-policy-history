"""Assess saved receipts against separately frozen expected answers and input digests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def indexed(rows, key):
    result = {row[key]: row for row in rows}
    require(len(result) == len(rows), f'duplicate {key}')
    return result


def compare(receipt, root):
    expected_counts = {'existing': 10, 'additional': 6}
    compared = {}
    for suite, number in expected_counts.items():
        inputs = {p.stem: json.loads(p.read_text()) for p in (root / 'fixtures' / suite).glob('*.json')}
        expected = {p.stem: json.loads(p.read_text()) for p in (root / 'expected' / suite).glob('*.json')}
        actual = indexed(receipt[suite], 'id')
        required_ids = {f'P{i:02d}' for i in range(1, 11)} if suite == 'existing' else {f'H{i}' for i in range(1, 7)}
        require(len(actual) == number and set(actual) == set(inputs) == set(expected) == required_ids,
                f'{suite}: case set mismatch')
        for ident, answer in expected.items():
            value = inputs[ident]['record'] if suite == 'existing' else inputs[ident]
            require(actual[ident]['input_sha256'] == sha256(canonical(value)).hexdigest(), f'{ident}: input digest mismatch')
            require(canonical(actual[ident]['observed']) == canonical(answer), f'{ident}: oracle mismatch')
        compared[suite] = expected

    original_controls = indexed(json.loads((root / 'expected/existing_mutants.json').read_text()), 'defect')
    original_observed = indexed(receipt['existing_mutants'], 'defect')
    require(len(original_controls) == 4 and set(original_controls) == set(original_observed), 'O1 mutant set mismatch')
    for defect, control in original_controls.items():
        row = original_observed[defect]
        require(row['id'] == control['target'] and row['axis'] == control['axis'], f'{defect}: witness or axis mismatch')
        baseline = compared['existing'][row['id']][row['axis']]
        require(row['observed'] == control['observed'] and baseline == control['expected'] and row['observed'] != baseline,
                f'{defect}: expected witness difference missing')

    new_controls = indexed(json.loads((root / 'expected/additional_mutants.json').read_text()), 'defect')
    new_observed = indexed(receipt['additional_mutants'], 'defect')
    require(len(new_controls) == 6 and set(new_controls) == set(new_observed), 'history mutant set mismatch')
    for defect, control in new_controls.items():
        row = new_observed[defect]
        require(canonical(row) == canonical(control), f'{defect}: unexpected mutant observation')
        baseline = compared['additional'][row['id']]
        require(row['observed_history_status'] != baseline['history_resolution']['status']
                and row['observed_dispatch'] != baseline['o1']['dispatch'], f'{defect}: expected status/dispatch change missing')

    return {'status': 'PASS', 'existing_cases_matched': 10, 'existing_o1_axes_matched': 70,
            'existing_reader_mutants_detected': 4, 'additional_cases_matched': 6,
            'additional_o1_axes_matched': 42, 'additional_history_mutants_detected': 6,
            'scope': 'Synthetic local oracle; existing O1 and additional history-reference cases counted separately.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('receipt', type=Path)
    args = parser.parse_args()
    try:
        result = compare(json.loads(args.receipt.read_text()), ROOT)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(json.dumps({'status': 'FAIL', 'error': str(error)}, indent=2))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
