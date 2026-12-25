# Work Closure — policy history reference candidate

Research pre-release draft-0.2, approved by the author on 26 December 2026 JST (experiments 25 December).

Ten existing policy cases (P01–P10) are extracted from the author's published O1 at the [fixed source commit](https://github.com/trotro1/work-closure-reciprocal-verification/tree/96f22ed90ec8de0f1836ae93b8b1c5a20442d4e1). The original O1 checker is byte-identical, and the original input objects and separately stored expected answers are preserved. Each case has one plain JSON file and its own separate expected-answer file. Six newly constructed reference-history cases (H1–H6) exercise a candidate upstream adapter that derives the policy input for that unchanged O1 checker. They use a provisional local contract, not a group-adopted format or a mutually agreed oracle.

## Reproduce

Python 3.11 or 3.12, standard library only. The runner performs deterministic calculations on synthetic files. No network, account or external service is needed. Run from this directory; store outputs outside the immutable candidate directory.

```sh
python3 -B scripts/verify_manifest.py
out=$(mktemp -d)
python3 -B scripts/run_cases.py > "$out/receipt.json"
python3 -B scripts/assess.py "$out/receipt.json"
```

The runner reads only `fixtures/`. The assessor separately compares its receipt and input digests against `expected/`. Expected answers are never passed to the decision functions. The candidate manifest lists 59 files, excluding `MANIFEST.sha256` itself (60 files on disk including the manifest). A successful assessment gives 10/10 existing cases, 70/70 existing O1 axes, 4/4 original mutant witnesses, 6/6 new history-reference cases, 42/42 new downstream O1 axes and 6/6 new mutant witnesses. These counts describe distinct suites and their negative controls; the six new cases are not added to the original published 57-case count. The assessment exits nonzero on mismatch. A withheld dispatch can be the correct expected answer.

To assess the supplied two saved receipts:

```sh
python3 -B scripts/assess.py results/py311.stdout.json
python3 -B scripts/assess.py results/py312.stdout.json
```

### Pinned replay

Both author runs used existing local arm64 Linux Docker images (pull disabled), with a read-only filesystem, restricted temporary storage, network disabled and an unprivileged user. Only `scripts/` and `fixtures/` are mounted; `expected/` is absent from the reader environment. The assessor was run separately on a Python 3.11.4 host. The full recorded image IDs are:

| Environment | Python | Image ID |
|---|---|---|
| py311 | 3.11.18 | `sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d` |
| py312 | 3.12.15 | `sha256:34386ef0cb081344d7ec1c103ba398e6e9f64e9ab3a1509accc92a4e24a07258` |

Example for py311 (substitute the full py312 image ID for the other run):

```sh
image=sha256:460ebf263e489b10d56154d7e3f4380623a3dbbb28c1c71d49a0a9766864801d
docker run --rm --pull=never --network none --user 65534:65534 \
  --cap-drop ALL --security-opt no-new-privileges --read-only \
  --pids-limit 128 --memory 768m --cpus 1 \
  --tmpfs /tmp:rw,uid=65534,gid=65534,mode=0700,size=128m \
  --env HOME=/tmp --env PYTHONHASHSEED=0 \
  --mount "type=bind,source=$PWD/scripts,target=/candidate/scripts,readonly" \
  --mount "type=bind,source=$PWD/fixtures,target=/candidate/fixtures,readonly" \
  --entrypoint python "$image" -B /candidate/scripts/run_cases.py > "$out/receipt-pinned.json"
python3 -B scripts/assess.py "$out/receipt-pinned.json"
```

The exact image IDs and commands are in `results/*execution.json`, where `${CANDIDATE_ROOT}` denotes the local directory containing this README. A locally available matching image is needed for that exact replay; availability for other architectures or pulls has not been verified. The two raw receipts differ in the recorded Python version; their case inputs, observations and mutant results match semantically. `results/pre_run_freeze.json` pins the code, fixtures and separate oracle before both runs.

## Contents

- `scripts/o1_checker.py`: byte-identical copy of the published O1 checker. `origin.json`: fixed source, original and split-file digests.
- `fixtures/existing/P01.json` through `P10.json` and `expected/existing/`: exact original input objects and individual original expected vectors.
- `fixtures/additional/H1.json` through `H6.json` and `expected/additional/`: newly authored synthetic cases and separately fixed expected answers.
- `scripts/history_reader.py`: provisional reference-history resolver and adapter; `run_cases.py`: execution with 4 original and 6 new mutant witnesses; `assess.py`: separate comparison; `verify_manifest.py`: file integrity.
- `expected/existing_mutants.json`, `expected/additional_mutants.json`: defect witnesses and observations expected on those witnesses, separately fixed.
- `results/`: two raw receipts, execution/assessment records, summary and case tables, plus separately implemented fixture-side digest checks by the same author; no third-party verification is implied.
- `TECHNICAL_NOTE.md`: coverage, experimental contract, mapping to the current discussion and HGL, limitations.
- `LICENSES.md`, `NOTICE`, `licenses/`: existing license provenance and approved terms for newly authored material.

Only author-owned synthetic material and citations form this author-approved research pre-release. Its references to peer discussions and the existing research release are provided for comparison.
