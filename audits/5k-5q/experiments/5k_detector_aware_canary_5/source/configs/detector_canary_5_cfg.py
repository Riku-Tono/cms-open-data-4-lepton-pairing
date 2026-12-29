import FWCore.ParameterSet.Config as cms

process = cms.Process("DETCANARY5")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.threshold = "INFO"
process.options = cms.untracked.PSet(wantSummary=cms.untracked.bool(True))
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(5))

FIXED_AODSIM = (
    "root://eospublic.cern.ch//eos/opendata/cms/MonteCarlo2012/"
    "Summer12_DR53X/SMHiggsToZZTo4L_M-125_8TeV-powheg15-"
    "JHUgenV3-pythia6/AODSIM/PU_S10_START53_V19-v1/10000/"
    "029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
)

# Three 4mu roles (fragile, mass-correction stress, straddling) and the two
# closest 4e selection boundaries. No other EventID is authorized by this cfg.
FIXED_EVENTS = (
    "1:608:182137",
    "1:604:180905",
    "1:608:182396",
    "1:604:181079",
    "1:604:181002",
)

process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(FIXED_AODSIM),
    eventsToProcess=cms.untracked.VEventRange(*FIXED_EVENTS),
)

process.audit = cms.EDAnalyzer(
    "DetectorAwareCanary5Analyzer",
    muons=cms.InputTag("muons"),
    electrons=cms.InputTag("gsfElectrons"),
)

process.TFileService = cms.Service(
    "TFileService", fileName=cms.string("/output/detector_canary_5.root")
)
process.path = cms.Path(process.audit)
