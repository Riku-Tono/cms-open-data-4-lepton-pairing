import FWCore.ParameterSet.Config as cms

process = cms.Process("TRUTH100")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.threshold = "INFO"
process.options = cms.untracked.PSet(wantSummary=cms.untracked.bool(True))
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(100))

process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(
        "root://eospublic.cern.ch//eos/opendata/cms/MonteCarlo2012/"
        "Summer12_DR53X/SMHiggsToZZTo4L_M-125_8TeV-powheg15-"
        "JHUgenV3-pythia6/AODSIM/PU_S10_START53_V19-v1/10000/"
        "029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
    ),
    skipEvents=cms.untracked.uint32(0),
)

process.truth = cms.EDAnalyzer(
    "TruthPairingAnalyzer",
    genParticles=cms.InputTag("genParticles"),
    muons=cms.InputTag("muons"),
    electrons=cms.InputTag("gsfElectrons"),
    maxDeltaR=cms.double(0.1),
)
process.TFileService = cms.Service(
    "TFileService", fileName=cms.string("outputs/truth_benchmark_100.root")
)
process.path = cms.Path(process.truth)

