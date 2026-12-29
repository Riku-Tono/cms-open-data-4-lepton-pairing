#!/usr/bin/env bash
set -euo pipefail

truth_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
image_id="sha256:f1ee04f449ffc57b3896642e207db04a6bec7aaf3d0aa5269ca8c9c648e7dedf"
expected_cmssw="CMSSW_5_3_32"
expected_scram_arch="slc6_amd64_gcc472"
output_root="$truth_dir/outputs"
summary_dir="$output_root/fixed_1000"
root_output="$output_root/truth_fixed_1000.root"
log_output="$output_root/truth_fixed_1000.log"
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

benchmark_summary="$output_root/benchmark_100/truth_summary.json"
benchmark_hashes="$output_root/benchmark_100/artifact_sha256.txt"
if [[ ! -s "$benchmark_summary" || ! -s "$benchmark_hashes" ]]; then
  echo "ERROR: reviewed 100-event benchmark evidence is missing." >&2
  exit 2
fi

if [[ -e "$root_output" || -e "$log_output" || -e "$summary_dir" ]]; then
  echo "ERROR: fixed-1000 outputs already exist; refusing to overwrite them." >&2
  exit 3
fi

mkdir -p "$summary_dir"

{
  echo "started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "approval_scope=fixed_1000_events"
  echo "fixed_input_events=1000"
  echo "fixed_skip_events=0"
  echo "fixed_max_delta_r=0.1"
  echo "image_id=$image_id"
  echo "expected_cmssw=$expected_cmssw"
  echo "expected_scram_arch=$expected_scram_arch"
  echo "host_uname=$(uname -a)"
  echo "docker_client_server=$(docker version --format 'Client={{.Client.Version}} Server={{.Server.Version}}')"
  echo "kernel_cmdline=$(docker run --rm --network none --entrypoint /bin/cat "$image_id" /proc/cmdline)"
  sha256sum \
    "$truth_dir/configs/truth_fixed_1000_cfg.py" \
    "$truth_dir/cmssw/Stage4/TruthValidation/plugins/BuildFile.xml" \
    "$truth_dir/cmssw/Stage4/TruthValidation/plugins/TruthPairingAnalyzer.cc" \
    "$benchmark_summary" \
    "$benchmark_hashes"
} > "$summary_dir/runtime_environment.txt"

echo "Fixed validation: 1,000 input events, skipEvents=0, DeltaR<0.1"
echo "The 100-event benchmark is not rerun and no larger configuration is invoked."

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
/usr/bin/time -v cmsRun configs/truth_fixed_1000_cfg.py \
  2>&1 | tee outputs/truth_fixed_1000.log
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

echo "Fixed 1,000-event validation complete. Stop; no additional analysis is invoked."
