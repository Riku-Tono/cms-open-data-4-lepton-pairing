import FWCore.ParameterSet.Config as cms

process = cms.Process("TOP10AUDIT")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.threshold = "INFO"
process.options = cms.untracked.PSet(wantSummary=cms.untracked.bool(True))
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(10))

FIXED_AODSIM = (
    "root://eospublic.cern.ch//eos/opendata/cms/MonteCarlo2012/"
    "Summer12_DR53X/SMHiggsToZZTo4L_M-125_8TeV-powheg15-"
    "JHUgenV3-pythia6/AODSIM/PU_S10_START53_V19-v1/10000/"
    "029D759D-6CD9-E211-B3E2-1CC1DE041FD8.root"
)

FIXED_EVENTS = (
    "1:616:184556",
    "1:611:183014",
    "1:604:180935",
    "1:616:184560",
    "1:611:183078",
    "1:608:182271",
    "1:611:183149",
    "1:604:181065",
    "1:604:181013",
    "1:611:183147",
)

process.source = cms.Source(
    "PoolSource",
    fileNames=cms.untracked.vstring(FIXED_AODSIM),
    eventsToProcess=cms.untracked.VEventRange(*FIXED_EVENTS),
)

process.audit = cms.EDAnalyzer(
    "Top10AncestryAuditAnalyzer",
    genParticles=cms.InputTag("genParticles"),
    muons=cms.InputTag("muons"),
    electrons=cms.InputTag("gsfElectrons"),
    maxDeltaR=cms.double(0.1),
)

process.TFileService = cms.Service(
    "TFileService", fileName=cms.string("/output/top10_ancestry_audit.root")
)
process.path = cms.Path(process.audit)
