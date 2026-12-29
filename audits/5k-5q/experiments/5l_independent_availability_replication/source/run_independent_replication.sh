#!/usr/bin/env bash
set -euo pipefail

mode="${1:-benchmark}"
case "$mode" in
  benchmark)
    export REPLICATION_EVENT_LIMIT=100
    export REPLICATION_OUTPUT_ROOT=/output/independent_replication_benchmark_100.root
    label=benchmark_100
    ;;
  full)
    export REPLICATION_EVENT_LIMIT=1000
    export REPLICATION_OUTPUT_ROOT=/output/independent_replication_1000.root
    label=full_1000
    ;;
  *)
    echo "usage: $0 [benchmark|full]" >&2
    exit 2
    ;;
esac

test "${CMSSW_VERSION:-}" = "CMSSW_5_3_32"
test "${SCRAM_ARCH:-}" = "slc6_amd64_gcc472"

truth_plugin="$CMSSW_BASE/src/Stage4/TruthValidation/plugins"
audit_plugin="$CMSSW_BASE/src/Stage4/DetectorAwareCanary5/plugins"
mkdir -p "$truth_plugin" "$audit_plugin"
cp /analysis/cmssw/Stage4/TruthValidation/plugins/BuildFile.xml "$truth_plugin/"
cp /analysis/cmssw/Stage4/TruthValidation/plugins/TruthPairingAnalyzer.cc "$truth_plugin/"
cp /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/BuildFile.xml "$audit_plugin/"
cp /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/DetectorAwareCanary5Analyzer.cc "$audit_plugin/"

{
  echo "started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "scope=independent_file_same_dataset_replication"
  echo "mode=$mode"
  echo "raw_event_limit=$REPLICATION_EVENT_LIMIT"
  echo "fixed_file=02A8CA7F-52D9-E211-9260-1CC1DE1D1F80.root"
  echo "comparison_file=029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
  echo "cmssw=$CMSSW_VERSION"
  echo "scram_arch=$SCRAM_ARCH"
  echo "host_uname=$(uname -a)"
  sha256sum \
    /analysis/configs/independent_replication_cfg.py \
    /analysis/cmssw/Stage4/TruthValidation/plugins/BuildFile.xml \
    /analysis/cmssw/Stage4/TruthValidation/plugins/TruthPairingAnalyzer.cc \
    /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/BuildFile.xml \
    /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/DetectorAwareCanary5Analyzer.cc \
    /analysis/run_independent_replication.sh
} > "/output/runtime_environment_${label}.txt"

cd "$CMSSW_BASE/src"
scram b -j 2 2>&1 | tee "/output/compile_${label}.log"
cd /analysis
/usr/bin/time -v cmsRun configs/independent_replication_cfg.py \
  2>&1 | tee "/output/cmsrun_${label}.log"
test -s "$REPLICATION_OUTPUT_ROOT"
echo "INDEPENDENT_REPLICATION_${label}_CMSRUN_COMPLETE" \
  | tee "/output/cmsrun_complete_${label}.txt"
