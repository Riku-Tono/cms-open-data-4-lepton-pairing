import os

import FWCore.ParameterSet.Config as cms


process = cms.Process("UNCAUDIT101")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.threshold = "INFO"
process.options = cms.untracked.PSet(wantSummary=cms.untracked.bool(True))

FIXED_AODSIM = (
    "root://eospublic.cern.ch//eos/opendata/cms/MonteCarlo2012/"
    "Summer12_DR53X/SMHiggsToZZTo4L_M-125_8TeV-powheg15-"
    "JHUgenV3-pythia6/AODSIM/PU_S10_START53_V19-v1/10000/"
    "029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
)

with open("/analysis/fixed_events_101.txt") as handle:
    FIXED_EVENTS = tuple(line.strip() for line in handle if line.strip())

limit_text = os.environ.get("AUDIT_EVENT_LIMIT", "").strip()
if limit_text:
    event_limit = int(limit_text)
    if event_limit <= 0 or event_limit > len(FIXED_EVENTS):
        raise RuntimeError("AUDIT_EVENT_LIMIT must be in 1..101")
else:
    event_limit = len(FIXED_EVENTS)

selected_events = FIXED_EVENTS[:event_limit]
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(event_limit))
process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(FIXED_AODSIM),
    eventsToProcess=cms.untracked.VEventRange(*selected_events),
)

process.audit = cms.EDAnalyzer(
    "DetectorAwareCanary5Analyzer",
    muons=cms.InputTag("muons"),
    electrons=cms.InputTag("gsfElectrons"),
)

output_root = os.environ.get("AUDIT_OUTPUT_ROOT", "/output/uncertainty_availability_audit_101.root")
process.TFileService = cms.Service("TFileService", fileName=cms.string(output_root))
process.path = cms.Path(process.audit)
