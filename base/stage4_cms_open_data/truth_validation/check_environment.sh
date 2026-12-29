#!/usr/bin/env bash
set -euo pipefail

truth_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
status=0

printf 'CMSSW_VERSION=%s\n' "${CMSSW_VERSION:-<unset>}"
printf 'CMSSW_BASE=%s\n' "${CMSSW_BASE:-<unset>}"
for command_name in cmsRun scram; do
  if command -v "$command_name" >/dev/null 2>&1; then
    printf '%s=%s\n' "$command_name" "$(command -v "$command_name")"
  else
    printf '%s=<missing>\n' "$command_name"
    status=1
  fi
done

python_bin="$truth_dir/../.venv_wsl/bin/python"
if [[ -x "$python_bin" ]]; then
  "$python_bin" -c 'import sys, uproot; print("postprocess_python=" + sys.version.split()[0]); print("uproot=" + uproot.__version__)'
else
  printf 'postprocess_python=<missing:%s>\n' "$python_bin"
  status=1
fi

if [[ "${CMSSW_VERSION:-}" != "CMSSW_5_3_32" ]]; then
  printf 'required_cmssw=CMSSW_5_3_32\n'
  status=1
fi

exit "$status"

