#!/usr/bin/env bash
set -euo pipefail

mode="${1:-full}"
case "$mode" in
  benchmark)
    export AUDIT_EVENT_LIMIT=10
    export AUDIT_OUTPUT_ROOT=/output/benchmark_10.root
    label=benchmark_10
    ;;
  full)
    unset AUDIT_EVENT_LIMIT || true
    export AUDIT_OUTPUT_ROOT=/output/uncertainty_availability_audit_101.root
    label=full_101
    ;;
  *)
    echo "usage: $0 [benchmark|full]" >&2
    exit 2
    ;;
esac

test "${CMSSW_VERSION:-}" = "CMSSW_5_3_32"
test "${SCRAM_ARCH:-}" = "slc6_amd64_gcc472"
test "$(wc -l < /analysis/fixed_events_101.txt)" -eq 101

plugin_dir="$CMSSW_BASE/src/Stage4/DetectorAwareCanary5/plugins"
mkdir -p "$plugin_dir"
cp /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/BuildFile.xml "$plugin_dir/"
cp /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/DetectorAwareCanary5Analyzer.cc "$plugin_dir/"

{
  echo "started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "scope=fixed_uncertainty_availability_audit_101"
  echo "mode=$mode"
  echo "fixed_event_manifest_count=101"
  echo "fixed_aodsim=029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
  echo "cmssw=$CMSSW_VERSION"
  echo "scram_arch=$SCRAM_ARCH"
  echo "host_uname=$(uname -a)"
  sha256sum \
    /analysis/fixed_events_101.txt \
    /analysis/configs/uncertainty_availability_audit_101_cfg.py \
    /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/BuildFile.xml \
    /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/DetectorAwareCanary5Analyzer.cc \
    /analysis/run_uncertainty_availability_audit_101.sh
} > "/output/runtime_environment_${label}.txt"

cd "$CMSSW_BASE/src"
scram b -j 2 2>&1 | tee "/output/compile_${label}.log"

cd /analysis
/usr/bin/time -v cmsRun configs/uncertainty_availability_audit_101_cfg.py \
  2>&1 | tee "/output/cmsrun_${label}.log"

test -s "$AUDIT_OUTPUT_ROOT"
echo "UNCERTAINTY_AVAILABILITY_AUDIT_${label}_CMSRUN_COMPLETE" \
  | tee "/output/cmsrun_complete_${label}.txt"
