param(
  [string]$DockerExe = 'docker',
  [string]$Image = 'mela-one-event@sha256:27475505ae6ffac03dab4857dd0db1f1637e4cbcc3d20525f2d6bbe6387673f9',
  [string]$PythonExe = 'python'
)

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
& $DockerExe run --rm --entrypoint bash -v "${here}:/analysis" $Image -lc @'
set -euo pipefail
source /opt/rh/gcc-toolset-12/enable
g++ -std=c++17 -O2 \
  -I${MELADIR}/interface $(root-config --cflags) \
  /analysis/mela_interference_101.cpp \
  -L${MELA_LIB_PATH} -lJHUGenMELAMELA -lmcfm_710 -ljhugenmela -lcollier -lMG_SMEFTsim_v1 \
  $(root-config --libs) -lMinuit -lRooFitCore -lRooFit -lgfortran \
  -Wl,-rpath,${MELA_LIB_PATH} \
  -o /analysis/mela_interference_101
/analysis/mela_interference_101 /analysis/input_101x4.csv /analysis/results_101.csv \
  > /analysis/mela_stdout_run1.log 2> /analysis/execution_progress.log
/analysis/mela_interference_101 /analysis/input_101x4.csv /analysis/results_101_run2.csv \
  > /analysis/mela_stdout_run2.log 2> /analysis/execution_progress_run2.log
'@
if ($LASTEXITCODE -ne 0) { throw "Docker MELA execution failed with exit code $LASTEXITCODE" }

& $PythonExe "$here\aggregate_results.py" --results "$here\results_101.csv" --input "$here\input_101x4.csv" --output-dir $here
if ($LASTEXITCODE -ne 0) { throw "Aggregation failed with exit code $LASTEXITCODE" }
& $PythonExe "$here\compare_runs.py" --run1 "$here\results_101.csv" --run2 "$here\results_101_run2.csv" --output "$here\reproducibility.txt"
if ($LASTEXITCODE -ne 0) { throw "Reproducibility comparison failed with exit code $LASTEXITCODE" }
