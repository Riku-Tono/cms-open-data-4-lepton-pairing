import FWCore.ParameterSet.Config as cms

process = cms.Process("ANCESTRY42")
process.load("FWCore.MessageService.MessageLogger_cfi")
process.MessageLogger.cerr.threshold = "INFO"
process.options = cms.untracked.PSet(wantSummary=cms.untracked.bool(True))
process.maxEvents = cms.untracked.PSet(input=cms.untracked.int32(42))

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
    "1:616:184537",
    "1:616:184538",
    "1:608:182204",
    "1:604:181146",
    "1:608:182217",
    "1:611:183271",
    "1:611:183048",
    "1:611:183092",
    "1:608:182153",
    "1:611:183295",
    "1:608:182250",
    "1:611:183049",
    "1:608:182182",
    "1:608:182260",
    "1:608:182327",
    "1:608:182294",
    "1:608:182227",
    "1:608:182249",
    "1:604:181104",
    "1:604:181083",
    "1:616:184594",
    "1:616:184600",
    "1:611:183258",
    "1:604:181115",
    "1:611:183298",
    "1:608:182112",
    "1:611:183128",
    "1:608:182388",
    "1:616:184534",
    "1:611:183194",
    "1:611:183263",
    "1:604:181002",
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
    "TFileService", fileName=cms.string("/output/ancestry_audit_42.root")
)
process.path = cms.Path(process.audit)
