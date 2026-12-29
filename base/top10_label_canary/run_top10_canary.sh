#!/usr/bin/env bash
set -euo pipefail

image_expected="sha256:f1ee04f449ffc57b3896642e207db04a6bec7aaf3d0aa5269ca8c9c648e7dedf"
test "${CMSSW_VERSION:-}" = "CMSSW_5_3_32"
test "${SCRAM_ARCH:-}" = "slc6_amd64_gcc472"

plugin_dir="$CMSSW_BASE/src/Stage4/Top10AncestryAudit/plugins"
mkdir -p "$plugin_dir"
cp /analysis/cmssw/Top10AncestryAudit/plugins/BuildFile.xml "$plugin_dir/"
cp /analysis/cmssw/Top10AncestryAudit/plugins/Top10AncestryAuditAnalyzer.cc "$plugin_dir/"

{
  echo "started_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "approval_scope=high_confidence_failure_top10_only"
  echo "fixed_event_count=10"
  echo "fixed_aodsim=029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
  echo "image_expected=$image_expected"
  echo "cmssw=$CMSSW_VERSION"
  echo "scram_arch=$SCRAM_ARCH"
  echo "host_uname=$(uname -a)"
  sha256sum \
    /analysis/configs/top10_canary_cfg.py \
    /analysis/cmssw/Top10AncestryAudit/plugins/BuildFile.xml \
    /analysis/cmssw/Top10AncestryAudit/plugins/Top10AncestryAuditAnalyzer.cc \
    /analysis/postprocess_canary.py \
    /analysis/run_top10_canary.sh
} > /output/runtime_environment.txt

header=/cvmfs/cms.cern.ch/slc6_amd64_gcc472/cms/cmssw/CMSSW_5_3_32/src/DataFormats/HepMCCandidate/interface/GenParticle.h
{
  echo "header=$header"
  echo "status_method=inherited Candidate::status()"
  if grep -q "statusFlags" "$header"; then
    echo "status_flags_api=present"
  else
    echo "status_flags_api=absent"
  fi
  sha256sum "$header"
} > /output/status_flags_api_audit.txt

cd "$CMSSW_BASE/src"
scram b -j 2 2>&1 | tee /output/compile.log

cd /analysis
/usr/bin/time -v cmsRun configs/top10_canary_cfg.py 2>&1 | tee /output/cmsrun.log

test -s /output/top10_ancestry_audit.root
echo "TOP10_CANARY_CMSRUN_COMPLETE_STOP" | tee /output/cmsrun_complete.txt
