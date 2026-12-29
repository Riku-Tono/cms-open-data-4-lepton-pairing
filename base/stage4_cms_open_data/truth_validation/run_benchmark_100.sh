#!/usr/bin/env bash
set -euo pipefail

truth_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${CMSSW_VERSION:-}" != "CMSSW_5_3_32" ]]; then
  echo "ERROR: expected CMSSW_VERSION=CMSSW_5_3_32; run cmsenv first." >&2
  exit 2
fi
if [[ -z "${CMSSW_BASE:-}" ]]; then
  echo "ERROR: CMSSW_BASE is unset." >&2
  exit 2
fi
if ! command -v cmsRun >/dev/null 2>&1; then
  echo "ERROR: cmsRun is unavailable." >&2
  exit 2
fi
if ! command -v scram >/dev/null 2>&1; then
  echo "ERROR: scram is unavailable." >&2
  exit 2
fi

plugin_dir="$CMSSW_BASE/src/Stage4/TruthValidation/plugins"
mkdir -p "$plugin_dir"
cp "$truth_dir/cmssw/Stage4/TruthValidation/plugins/BuildFile.xml" "$plugin_dir/"
cp "$truth_dir/cmssw/Stage4/TruthValidation/plugins/TruthPairingAnalyzer.cc" "$plugin_dir/"

cd "$CMSSW_BASE/src"
scram b -j 2

cd "$truth_dir"
mkdir -p outputs

echo "Fixed benchmark: 100 input events, skipEvents=0, DeltaR<0.1"
echo "The 1,000-event job is not invoked by this script."
/usr/bin/time -v cmsRun configs/truth_benchmark_100_cfg.py \
  2>&1 | tee outputs/truth_benchmark_100.log

python_bin="$truth_dir/../.venv_wsl/bin/python"
if [[ ! -x "$python_bin" ]]; then
  echo "ERROR: postprocess Python not executable: $python_bin" >&2
  exit 3
fi
"$python_bin" truth_postprocess.py \
  --input outputs/truth_benchmark_100.root \
  --output-dir outputs/benchmark_100 \
  | tee outputs/benchmark_100/postprocess_stdout.json

sha256sum \
  outputs/truth_benchmark_100.root \
  outputs/truth_benchmark_100.log \
  outputs/benchmark_100/truth_leptons.csv \
  outputs/benchmark_100/truth_events.csv \
  outputs/benchmark_100/truth_matchings.csv \
  outputs/benchmark_100/truth_summary.json \
  > outputs/benchmark_100/artifact_sha256.txt

echo "Benchmark complete. Stop here for ETA and transfer review."

