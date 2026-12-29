#!/usr/bin/env bash
set -euo pipefail

test "${CMSSW_VERSION:-}" = "CMSSW_5_3_32"
test "${SCRAM_ARCH:-}" = "slc6_amd64_gcc472"

plugin_dir="$CMSSW_BASE/src/Stage4/DetectorAwareCanary5/plugins"
mkdir -p "$plugin_dir"
cp /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/BuildFile.xml "$plugin_dir/"
cp /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/DetectorAwareCanary5Analyzer.cc "$plugin_dir/"

{
  echo "started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "approval_scope=fixed_detector_uncertainty_canary_5_only"
  echo "fixed_event_count=5"
  echo "fixed_aodsim=029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
  echo "cmssw=$CMSSW_VERSION"
  echo "scram_arch=$SCRAM_ARCH"
  echo "host_uname=$(uname -a)"
  sha256sum \
    /analysis/configs/detector_canary_5_cfg.py \
    /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/BuildFile.xml \
    /analysis/cmssw/Stage4/DetectorAwareCanary5/plugins/DetectorAwareCanary5Analyzer.cc \
    /analysis/run_detector_canary_5.sh
} > /output/runtime_environment.txt

cd "$CMSSW_BASE/src"
scram b -j 2 2>&1 | tee /output/compile.log

cd /analysis
/usr/bin/time -v cmsRun configs/detector_canary_5_cfg.py 2>&1 | tee /output/cmsrun.log

test -s /output/detector_canary_5.root
echo "DETECTOR_CANARY_5_CMSRUN_COMPLETE_STOP" | tee /output/cmsrun_complete.txt
