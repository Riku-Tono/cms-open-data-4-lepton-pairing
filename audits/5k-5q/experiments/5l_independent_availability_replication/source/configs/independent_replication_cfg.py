import os

import FWCore.ParameterSet.Config as cms


process = cms.Process("INDEPREPL")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.threshold = "INFO"
process.options = cms.untracked.PSet(wantSummary=cms.untracked.bool(True))

FIXED_INDEPENDENT_AODSIM = (
    "root://eospublic.cern.ch//eos/opendata/cms/MonteCarlo2012/"
    "Summer12_DR53X/SMHiggsToZZTo4L_M-125_8TeV-powheg15-"
    "JHUgenV3-pythia6/AODSIM/PU_S10_START53_V19-v1/10000/"
    "02A8CA7F-52D9-E211-9260-1CC1DE1D1F80.root"
)

event_limit = int(os.environ.get("REPLICATION_EVENT_LIMIT", "1000"))
if event_limit not in (100, 1000):
    raise RuntimeError("REPLICATION_EVENT_LIMIT must be exactly 100 or 1000")
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(event_limit))
process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(FIXED_INDEPENDENT_AODSIM),
    skipEvents=cms.untracked.uint32(0),
)

process.truth = cms.EDAnalyzer(
    "TruthPairingAnalyzer",
    genParticles=cms.InputTag("genParticles"),
    muons=cms.InputTag("muons"),
    electrons=cms.InputTag("gsfElectrons"),
    maxDeltaR=cms.double(0.1),
)
process.audit = cms.EDAnalyzer(
    "DetectorAwareCanary5Analyzer",
    muons=cms.InputTag("muons"),
    electrons=cms.InputTag("gsfElectrons"),
)

output_root = os.environ.get("REPLICATION_OUTPUT_ROOT", "/output/independent_replication_1000.root")
process.TFileService = cms.Service("TFileService", fileName=cms.string(output_root))
process.path = cms.Path(process.truth * process.audit)
