"""Pre-registered Stage 4 constants. No data access occurs on import."""

MZ_GEV = 91.2
PAIRING_SCORE_SIGMA_GEV = 10.0
SOFTMAX_TEMPERATURE = 1.0
INTEGRATED_LUMINOSITY_PB = 11.58 * 1000.0
ZZ_SCALE_FACTOR = 1.386

QUICK_STRATA = 4
QUICK_EVENTS_PER_STRATUM = 25_000
QUICK_EVENTS_PER_FILE = QUICK_STRATA * QUICK_EVENTS_PER_STRATUM
QUICK_SAMPLES = (
    "SMHiggsToZZTo4L",
    "ZZTo2e2mu",
    "Run2012B_DoubleMuParked",
    "Run2012B_DoubleElectron",
)

EOS_BASE_XROOTD = (
    "root://eospublic.cern.ch//eos/opendata/cms/derived-data/"
    "AOD2NanoAODOutreachTool/ForHiggsTo4Leptons/"
)

STAGE4_BINNING = {
    "mz1": (40.0, 120.0, 4.0),
    "mz2": (12.0, 120.0, 4.0),
    "score_gap": (0.0, 25.0, 1.0),
    "entropy": (0.0, 0.6931471805599453, 0.05),
    "delta_r": (0.0, 5.0, 0.1),
}


def deterministic_strata(total_entries: int) -> tuple[tuple[int, int], ...]:
    """Return four fixed 25k-entry windows spanning the full entry range."""
    if total_entries < QUICK_EVENTS_PER_FILE:
        raise ValueError(
            f"Need at least {QUICK_EVENTS_PER_FILE} entries, got {total_entries}"
        )
    starts = tuple((k * total_entries) // QUICK_STRATA for k in range(QUICK_STRATA))
    return tuple((start, start + QUICK_EVENTS_PER_STRATUM) for start in starts)
