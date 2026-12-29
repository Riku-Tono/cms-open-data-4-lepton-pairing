#include <cmath>
#include <cstddef>

#include "CommonTools/UtilAlgos/interface/TFileService.h"
#include "DataFormats/EgammaCandidates/interface/GsfElectron.h"
#include "DataFormats/EgammaCandidates/interface/GsfElectronFwd.h"
#include "DataFormats/GsfTrackReco/interface/GsfTrack.h"
#include "DataFormats/MuonReco/interface/Muon.h"
#include "DataFormats/MuonReco/interface/MuonFwd.h"
#include "DataFormats/TrackReco/interface/TrackBase.h"
#include "FWCore/Framework/interface/EDAnalyzer.h"
#include "FWCore/Framework/interface/Event.h"
#include "FWCore/Framework/interface/EventSetup.h"
#include "FWCore/Framework/interface/Frameworkfwd.h"
#include "FWCore/Framework/interface/MakerMacros.h"
#include "FWCore/ParameterSet/interface/ParameterSet.h"
#include "FWCore/ServiceRegistry/interface/Service.h"
#include "TTree.h"

class DetectorAwareCanary5Analyzer : public edm::EDAnalyzer {
 public:
  explicit DetectorAwareCanary5Analyzer(const edm::ParameterSet&);
  virtual ~DetectorAwareCanary5Analyzer() {}

 private:
  virtual void analyze(const edm::Event&, const edm::EventSetup&);
  void resetObject();
  void fillTrack(const reco::TrackBase*);
  void fillObject();

  edm::InputTag muonsTag_;
  edm::InputTag electronsTag_;
  TTree* objects_;
  TTree* events_;

  unsigned int run_;
  unsigned int lumi_;
  unsigned long long event_;
  int objectType_;
  int recoIndex_;
  int charge_;
  double candidatePt_;
  double candidateEta_;
  double candidatePhi_;
  double candidateMass_;
  double candidateP_;

  int trackAvailable_;
  int trackSource_;
  double trackPt_;
  double trackEta_;
  double trackPhi_;
  double trackP_;
  double trackQoverp_;
  double trackLambda_;
  double trackPtError_;
  double trackEtaError_;
  double trackPhiError_;
  double trackCovariance_[25];

  int muonBestTrackType_;
  int muonInnerTrackAvailable_;
  int muonOuterTrackAvailable_;
  int muonGlobalTrackAvailable_;

  int electronCandidateP4Kind_;
  double electronCandidateP4Error_;
  double electronCorrectedEcalEnergy_;
  double electronCorrectedEcalEnergyError_;
  double electronTrackMomentumError_;
  int electronEcalEnergyCorrected_;
  int electronEcalDrivenSeed_;
  int electronTrackerDrivenSeed_;
  int electronPassingCutBasedPreselection_;
  int electronPassingPflowPreselection_;
  double electronFromSuperClusterP4Error_;
  double electronCombinedP4Error_;
  double electronPflowP4Error_;

  int nBaselineMuons_;
  int nBaselineElectrons_;
};

DetectorAwareCanary5Analyzer::DetectorAwareCanary5Analyzer(
    const edm::ParameterSet& config)
    : muonsTag_(config.getParameter<edm::InputTag>("muons")),
      electronsTag_(config.getParameter<edm::InputTag>("electrons")) {
  edm::Service<TFileService> fs;
  objects_ = fs->make<TTree>("objects", "baseline reco leptons and uncertainty content");
  events_ = fs->make<TTree>("events", "fixed event processing audit");

  objects_->Branch("run", &run_, "run/i");
  objects_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  objects_->Branch("event", &event_, "event/l");
  objects_->Branch("object_type", &objectType_, "object_type/I");
  objects_->Branch("reco_index", &recoIndex_, "reco_index/I");
  objects_->Branch("charge", &charge_, "charge/I");
  objects_->Branch("candidate_pt", &candidatePt_, "candidate_pt/D");
  objects_->Branch("candidate_eta", &candidateEta_, "candidate_eta/D");
  objects_->Branch("candidate_phi", &candidatePhi_, "candidate_phi/D");
  objects_->Branch("candidate_mass", &candidateMass_, "candidate_mass/D");
  objects_->Branch("candidate_p", &candidateP_, "candidate_p/D");
  objects_->Branch("track_available", &trackAvailable_, "track_available/I");
  objects_->Branch("track_source", &trackSource_, "track_source/I");
  objects_->Branch("track_pt", &trackPt_, "track_pt/D");
  objects_->Branch("track_eta", &trackEta_, "track_eta/D");
  objects_->Branch("track_phi", &trackPhi_, "track_phi/D");
  objects_->Branch("track_p", &trackP_, "track_p/D");
  objects_->Branch("track_qoverp", &trackQoverp_, "track_qoverp/D");
  objects_->Branch("track_lambda", &trackLambda_, "track_lambda/D");
  objects_->Branch("track_pt_error", &trackPtError_, "track_pt_error/D");
  objects_->Branch("track_eta_error", &trackEtaError_, "track_eta_error/D");
  objects_->Branch("track_phi_error", &trackPhiError_, "track_phi_error/D");
  objects_->Branch("track_covariance", trackCovariance_, "track_covariance[25]/D");
  objects_->Branch("muon_best_track_type", &muonBestTrackType_, "muon_best_track_type/I");
  objects_->Branch("muon_inner_track_available", &muonInnerTrackAvailable_, "muon_inner_track_available/I");
  objects_->Branch("muon_outer_track_available", &muonOuterTrackAvailable_, "muon_outer_track_available/I");
  objects_->Branch("muon_global_track_available", &muonGlobalTrackAvailable_, "muon_global_track_available/I");
  objects_->Branch("electron_candidate_p4_kind", &electronCandidateP4Kind_, "electron_candidate_p4_kind/I");
  objects_->Branch("electron_candidate_p4_error", &electronCandidateP4Error_, "electron_candidate_p4_error/D");
  objects_->Branch("electron_corrected_ecal_energy", &electronCorrectedEcalEnergy_, "electron_corrected_ecal_energy/D");
  objects_->Branch("electron_corrected_ecal_energy_error", &electronCorrectedEcalEnergyError_, "electron_corrected_ecal_energy_error/D");
  objects_->Branch("electron_track_momentum_error", &electronTrackMomentumError_, "electron_track_momentum_error/D");
  objects_->Branch("electron_ecal_energy_corrected", &electronEcalEnergyCorrected_, "electron_ecal_energy_corrected/I");
  objects_->Branch("electron_ecal_driven_seed", &electronEcalDrivenSeed_, "electron_ecal_driven_seed/I");
  objects_->Branch("electron_tracker_driven_seed", &electronTrackerDrivenSeed_, "electron_tracker_driven_seed/I");
  objects_->Branch("electron_passing_cutbased_preselection", &electronPassingCutBasedPreselection_, "electron_passing_cutbased_preselection/I");
  objects_->Branch("electron_passing_pflow_preselection", &electronPassingPflowPreselection_, "electron_passing_pflow_preselection/I");
  objects_->Branch("electron_from_supercluster_p4_error", &electronFromSuperClusterP4Error_, "electron_from_supercluster_p4_error/D");
  objects_->Branch("electron_combined_p4_error", &electronCombinedP4Error_, "electron_combined_p4_error/D");
  objects_->Branch("electron_pflow_p4_error", &electronPflowP4Error_, "electron_pflow_p4_error/D");

  events_->Branch("run", &run_, "run/i");
  events_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  events_->Branch("event", &event_, "event/l");
  events_->Branch("n_baseline_muons", &nBaselineMuons_, "n_baseline_muons/I");
  events_->Branch("n_baseline_electrons", &nBaselineElectrons_, "n_baseline_electrons/I");
}

void DetectorAwareCanary5Analyzer::resetObject() {
  objectType_ = 0;
  recoIndex_ = -1;
  charge_ = 0;
  candidatePt_ = candidateEta_ = candidatePhi_ = candidateMass_ = candidateP_ = -999.0;
  trackAvailable_ = 0;
  trackSource_ = -1;
  trackPt_ = trackEta_ = trackPhi_ = trackP_ = trackQoverp_ = trackLambda_ = -999.0;
  trackPtError_ = trackEtaError_ = trackPhiError_ = -999.0;
  for (int i = 0; i < 25; ++i) trackCovariance_[i] = -999.0;
  muonBestTrackType_ = -1;
  muonInnerTrackAvailable_ = muonOuterTrackAvailable_ = muonGlobalTrackAvailable_ = 0;
  electronCandidateP4Kind_ = -1;
  electronCandidateP4Error_ = -999.0;
  electronCorrectedEcalEnergy_ = -999.0;
  electronCorrectedEcalEnergyError_ = -999.0;
  electronTrackMomentumError_ = -999.0;
  electronEcalEnergyCorrected_ = 0;
  electronEcalDrivenSeed_ = 0;
  electronTrackerDrivenSeed_ = 0;
  electronPassingCutBasedPreselection_ = 0;
  electronPassingPflowPreselection_ = 0;
  electronFromSuperClusterP4Error_ = -999.0;
  electronCombinedP4Error_ = -999.0;
  electronPflowP4Error_ = -999.0;
}

void DetectorAwareCanary5Analyzer::fillTrack(const reco::TrackBase* track) {
  if (track == 0) return;
  trackAvailable_ = 1;
  trackPt_ = track->pt();
  trackEta_ = track->eta();
  trackPhi_ = track->phi();
  trackP_ = track->p();
  trackQoverp_ = track->qoverp();
  trackLambda_ = track->lambda();
  trackPtError_ = track->ptError();
  trackEtaError_ = track->etaError();
  trackPhiError_ = track->phiError();
  for (int i = 0; i < 5; ++i) {
    for (int j = 0; j < 5; ++j) {
      trackCovariance_[5 * i + j] = track->covariance(i, j);
    }
  }
}

void DetectorAwareCanary5Analyzer::fillObject() { objects_->Fill(); }

void DetectorAwareCanary5Analyzer::analyze(const edm::Event& input,
                                            const edm::EventSetup&) {
  run_ = input.id().run();
  lumi_ = input.luminosityBlock();
  event_ = input.id().event();

  edm::Handle<reco::MuonCollection> muons;
  edm::Handle<reco::GsfElectronCollection> electrons;
  input.getByLabel(muonsTag_, muons);
  input.getByLabel(electronsTag_, electrons);
  nBaselineMuons_ = 0;
  nBaselineElectrons_ = 0;

  for (std::size_t i = 0; i < muons->size(); ++i) {
    const reco::Muon& muon = (*muons)[i];
    if (muon.pt() <= 5.0 || std::abs(muon.eta()) >= 2.4) continue;
    ++nBaselineMuons_;
    resetObject();
    objectType_ = 13;
    recoIndex_ = static_cast<int>(i);
    charge_ = muon.charge();
    candidatePt_ = muon.pt();
    candidateEta_ = muon.eta();
    candidatePhi_ = muon.phi();
    candidateMass_ = muon.mass();
    candidateP_ = muon.p();
    muonBestTrackType_ = static_cast<int>(muon.muonBestTrackType());
    muonInnerTrackAvailable_ = muon.innerTrack().isNonnull() ? 1 : 0;
    muonOuterTrackAvailable_ = muon.outerTrack().isNonnull() ? 1 : 0;
    muonGlobalTrackAvailable_ = muon.globalTrack().isNonnull() ? 1 : 0;
    trackSource_ = muonBestTrackType_;
    const reco::TrackRef best = muon.muonBestTrack();
    fillTrack(best.isNonnull() ? best.get() : 0);
    fillObject();
  }

  for (std::size_t i = 0; i < electrons->size(); ++i) {
    const reco::GsfElectron& electron = (*electrons)[i];
    if (electron.pt() <= 7.0 || std::abs(electron.eta()) >= 2.5) continue;
    ++nBaselineElectrons_;
    resetObject();
    objectType_ = 11;
    recoIndex_ = static_cast<int>(i);
    charge_ = electron.charge();
    candidatePt_ = electron.pt();
    candidateEta_ = electron.eta();
    candidatePhi_ = electron.phi();
    candidateMass_ = electron.mass();
    candidateP_ = electron.p();
    trackSource_ = 100;  // GSF track
    const reco::GsfTrackRef gsf = electron.gsfTrack();
    fillTrack(gsf.isNonnull() ? gsf.get() : 0);
    electronCandidateP4Kind_ = static_cast<int>(electron.candidateP4Kind());
    if (electron.candidateP4Kind() != reco::GsfElectron::P4_UNKNOWN) {
      electronCandidateP4Error_ = electron.p4Error(electron.candidateP4Kind());
    }
    electronCorrectedEcalEnergy_ = electron.correctedEcalEnergy();
    electronCorrectedEcalEnergyError_ = electron.correctedEcalEnergyError();
    electronTrackMomentumError_ = electron.trackMomentumError();
    electronEcalEnergyCorrected_ = electron.isEcalEnergyCorrected() ? 1 : 0;
    electronEcalDrivenSeed_ = electron.ecalDrivenSeed() ? 1 : 0;
    electronTrackerDrivenSeed_ = electron.trackerDrivenSeed() ? 1 : 0;
    electronPassingCutBasedPreselection_ = electron.passingCutBasedPreselection() ? 1 : 0;
    electronPassingPflowPreselection_ = electron.passingPflowPreselection() ? 1 : 0;
    electronFromSuperClusterP4Error_ = electron.p4Error(reco::GsfElectron::P4_FROM_SUPER_CLUSTER);
    electronCombinedP4Error_ = electron.p4Error(reco::GsfElectron::P4_COMBINATION);
    electronPflowP4Error_ = electron.p4Error(reco::GsfElectron::P4_PFLOW_COMBINATION);
    fillObject();
  }
  events_->Fill();
}

DEFINE_FWK_MODULE(DetectorAwareCanary5Analyzer);
