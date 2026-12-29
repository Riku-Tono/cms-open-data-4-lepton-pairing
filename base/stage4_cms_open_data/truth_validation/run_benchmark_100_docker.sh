#!/usr/bin/env bash
set -euo pipefail

truth_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
image_id="sha256:f1ee04f449ffc57b3896642e207db04a6bec7aaf3d0aa5269ca8c9c648e7dedf"
expected_cmssw="CMSSW_5_3_32"
expected_scram_arch="slc6_amd64_gcc472"
output_root="$truth_dir/outputs"
summary_dir="$output_root/benchmark_100"
root_output="$output_root/truth_benchmark_100.root"
log_output="$output_root/truth_benchmark_100.log"
python_bin="$truth_dir/../.venv_wsl/bin/python"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker is unavailable in this WSL session." >&2
  exit 2
fi

actual_image_id="$(docker image inspect "$image_id" --format '{{.Id}}' 2>/dev/null || true)"
if [[ "$actual_image_id" != "$image_id" ]]; then
  echo "ERROR: fixed Docker image is missing or has the wrong ID." >&2
  echo "expected=$image_id" >&2
  echo "actual=${actual_image_id:-<missing>}" >&2
  exit 2
fi

if [[ ! -x "$python_bin" ]]; then
  echo "ERROR: postprocess Python is unavailable: $python_bin" >&2
  exit 2
fi

if [[ -e "$root_output" || -e "$log_output" || -e "$summary_dir" ]]; then
  echo "ERROR: benchmark outputs already exist; refusing to overwrite them." >&2
  echo "Inspect or archive the existing outputs before a deliberate rerun." >&2
  exit 3
fi

mkdir -p "$summary_dir"

{
  echo "started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "fixed_input_events=100"
  echo "fixed_skip_events=0"
  echo "fixed_max_delta_r=0.1"
  echo "image_id=$image_id"
  echo "expected_cmssw=$expected_cmssw"
  echo "expected_scram_arch=$expected_scram_arch"
  echo "host_uname=$(uname -a)"
  echo "docker_client_server=$(docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}')"
  echo "kernel_cmdline=$(docker run --rm --network none --entrypoint /bin/cat "$image_id" /proc/cmdline)"
  sha256sum \
    "$truth_dir/configs/truth_benchmark_100_cfg.py" \
    "$truth_dir/cmssw/Stage4/TruthValidation/plugins/BuildFile.xml" \
    "$truth_dir/cmssw/Stage4/TruthValidation/plugins/TruthPairingAnalyzer.cc"
} > "$summary_dir/runtime_environment.txt"

echo "Fixed Docker benchmark: 100 input events, skipEvents=0, DeltaR<0.1"
echo "The 1,000-event configuration is not invoked by this script."

docker run --rm --init \
  --mount "type=bind,src=$truth_dir,dst=/analysis" \
  "$image_id" /bin/bash -c '
set -euo pipefail

if [[ "${CMSSW_VERSION:-}" != "CMSSW_5_3_32" ]]; then
  echo "ERROR: unexpected CMSSW_VERSION=${CMSSW_VERSION:-<unset>}" >&2
  exit 10
fi
if [[ "${SCRAM_ARCH:-}" != "slc6_amd64_gcc472" ]]; then
  echo "ERROR: unexpected SCRAM_ARCH=${SCRAM_ARCH:-<unset>}" >&2
  exit 10
fi

plugin_dir="$CMSSW_BASE/src/Stage4/TruthValidation/plugins"
mkdir -p "$plugin_dir"
cp /analysis/cmssw/Stage4/TruthValidation/plugins/BuildFile.xml "$plugin_dir/"
cp /analysis/cmssw/Stage4/TruthValidation/plugins/TruthPairingAnalyzer.cc "$plugin_dir/"

cd "$CMSSW_BASE/src"
scram b -j 2

cd /analysis
/usr/bin/time -v cmsRun configs/truth_benchmark_100_cfg.py \
  2>&1 | tee outputs/truth_benchmark_100.log
'

if [[ ! -s "$root_output" ]]; then
  echo "ERROR: CMSSW completed without a non-empty ROOT output." >&2
  exit 4
fi

"$python_bin" "$truth_dir/truth_postprocess.py" \
  --input "$root_output" \
  --output-dir "$summary_dir" \
  | tee "$summary_dir/postprocess_stdout.json"

sha256sum \
  "$root_output" \
  "$log_output" \
  "$summary_dir/runtime_environment.txt" \
  "$summary_dir/truth_leptons.csv" \
  "$summary_dir/truth_events.csv" \
  "$summary_dir/truth_matchings.csv" \
  "$summary_dir/truth_summary.json" \
  > "$summary_dir/artifact_sha256.txt"

echo "Benchmark complete. Stop here for ETA and transfer review."
