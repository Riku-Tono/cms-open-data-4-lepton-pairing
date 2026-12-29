#include <algorithm>
#include <cmath>
#include <cstddef>
#include <vector>

#include "CommonTools/UtilAlgos/interface/TFileService.h"
#include "DataFormats/Candidate/interface/Candidate.h"
#include "DataFormats/EgammaCandidates/interface/GsfElectron.h"
#include "DataFormats/EgammaCandidates/interface/GsfElectronFwd.h"
#include "DataFormats/HepMCCandidate/interface/GenParticle.h"
#include "DataFormats/MuonReco/interface/Muon.h"
#include "DataFormats/MuonReco/interface/MuonFwd.h"
#include "FWCore/Framework/interface/EDAnalyzer.h"
#include "FWCore/Framework/interface/Event.h"
#include "FWCore/Framework/interface/EventSetup.h"
#include "FWCore/Framework/interface/Frameworkfwd.h"
#include "FWCore/Framework/interface/MakerMacros.h"
#include "FWCore/ParameterSet/interface/ParameterSet.h"
#include "FWCore/ServiceRegistry/interface/Service.h"
#include "TTree.h"

namespace {

double deltaPhi(double a, double b) {
  double d = a - b;
  while (d > M_PI) d -= 2.0 * M_PI;
  while (d <= -M_PI) d += 2.0 * M_PI;
  return d;
}

double deltaR(double eta1, double phi1, double eta2, double phi2) {
  const double de = eta1 - eta2;
  const double dp = deltaPhi(phi1, phi2);
  return std::sqrt(de * de + dp * dp);
}

int candidateIndex(const reco::GenParticleCollection& particles,
                   const reco::Candidate* candidate) {
  if (candidate == 0) return -1;
  for (std::size_t i = 0; i < particles.size(); ++i) {
    if (&particles[i] == candidate) return static_cast<int>(i);
  }
  return -1;
}

struct Ancestors {
  Ancestors() : zIndex(-1), higgsIndex(-1), tauBeforeZ(false) {}
  int zIndex;
  int higgsIndex;
  bool tauBeforeZ;
};

Ancestors traceAncestors(const reco::GenParticleCollection& particles,
                         const reco::GenParticle& particle) {
  Ancestors result;
  const reco::Candidate* current = &particle;
  bool sawZ = false;
  for (unsigned depth = 0; depth < 64; ++depth) {
    if (current == 0 || current->numberOfMothers() == 0) break;
    current = current->mother(0);
    if (current == 0) break;
    const int id = std::abs(current->pdgId());
    if (!sawZ && id == 15) result.tauBeforeZ = true;
    if (!sawZ && id == 23) {
      result.zIndex = candidateIndex(particles, current);
      sawZ = true;
    }
    if (sawZ && id == 25) {
      result.higgsIndex = candidateIndex(particles, current);
      break;
    }
  }
  return result;
}

struct GenTarget {
  unsigned index;
  int pdgId;
  int zIndex;
  int higgsIndex;
  double pt;
  double eta;
  double phi;
};

struct RecoTarget {
  int type;
  unsigned index;
  int charge;
  double pt;
  double eta;
  double phi;
  double mass;
};

struct MatchOption {
  unsigned recoIndex;
  unsigned genIndex;
  double dr;
};

struct MatchOptionLess {
  bool operator()(const MatchOption& a, const MatchOption& b) const {
    if (a.dr != b.dr) return a.dr < b.dr;
    if (a.recoIndex != b.recoIndex) return a.recoIndex < b.recoIndex;
    return a.genIndex < b.genIndex;
  }
};

}  // namespace

class TruthPairingAnalyzer : public edm::EDAnalyzer {
 public:
  explicit TruthPairingAnalyzer(const edm::ParameterSet& config);
  virtual ~TruthPairingAnalyzer() {}

 private:
  virtual void analyze(const edm::Event&, const edm::EventSetup&);

  edm::InputTag genParticlesTag_;
  edm::InputTag muonsTag_;
  edm::InputTag electronsTag_;
  double maxDeltaR_;

  TTree* leptons_;
  TTree* events_;

  unsigned int run_;
  unsigned int lumi_;
  unsigned long long event_;
  int recoType_;
  int recoIndex_;
  int recoCharge_;
  double recoPt_;
  double recoEta_;
  double recoPhi_;
  double recoMass_;
  int genIndex_;
  int genPdgId_;
  int zIndex_;
  int higgsIndex_;
  double matchDeltaR_;

  int nGenTargetLeptons_;
  int nRecoBaselineLeptons_;
  int nMatchedLeptons_;
  int nUniqueZ_;
};

TruthPairingAnalyzer::TruthPairingAnalyzer(const edm::ParameterSet& config)
    : genParticlesTag_(config.getParameter<edm::InputTag>("genParticles")),
      muonsTag_(config.getParameter<edm::InputTag>("muons")),
      electronsTag_(config.getParameter<edm::InputTag>("electrons")),
      maxDeltaR_(config.getParameter<double>("maxDeltaR")) {
  edm::Service<TFileService> fs;
  leptons_ = fs->make<TTree>("truthLeptons", "one-to-one reco/gen matches");
  events_ = fs->make<TTree>("eventSummary", "truth matching denominators");

  leptons_->Branch("run", &run_, "run/i");
  leptons_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  leptons_->Branch("event", &event_, "event/l");
  leptons_->Branch("reco_type", &recoType_, "reco_type/I");
  leptons_->Branch("reco_index", &recoIndex_, "reco_index/I");
  leptons_->Branch("reco_charge", &recoCharge_, "reco_charge/I");
  leptons_->Branch("reco_pt", &recoPt_, "reco_pt/D");
  leptons_->Branch("reco_eta", &recoEta_, "reco_eta/D");
  leptons_->Branch("reco_phi", &recoPhi_, "reco_phi/D");
  leptons_->Branch("reco_mass", &recoMass_, "reco_mass/D");
  leptons_->Branch("gen_index", &genIndex_, "gen_index/I");
  leptons_->Branch("gen_pdg_id", &genPdgId_, "gen_pdg_id/I");
  leptons_->Branch("z_index", &zIndex_, "z_index/I");
  leptons_->Branch("higgs_index", &higgsIndex_, "higgs_index/I");
  leptons_->Branch("match_delta_r", &matchDeltaR_, "match_delta_r/D");

  events_->Branch("run", &run_, "run/i");
  events_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  events_->Branch("event", &event_, "event/l");
  events_->Branch("n_gen_target_leptons", &nGenTargetLeptons_,
                  "n_gen_target_leptons/I");
  events_->Branch("n_reco_baseline_leptons", &nRecoBaselineLeptons_,
                  "n_reco_baseline_leptons/I");
  events_->Branch("n_matched_leptons", &nMatchedLeptons_,
                  "n_matched_leptons/I");
  events_->Branch("n_unique_z", &nUniqueZ_, "n_unique_z/I");
}

void TruthPairingAnalyzer::analyze(const edm::Event& input,
                                   const edm::EventSetup&) {
  run_ = input.id().run();
  lumi_ = input.luminosityBlock();
  event_ = input.id().event();

  edm::Handle<reco::GenParticleCollection> genParticles;
  edm::Handle<reco::MuonCollection> muons;
  edm::Handle<reco::GsfElectronCollection> electrons;
  input.getByLabel(genParticlesTag_, genParticles);
  input.getByLabel(muonsTag_, muons);
  input.getByLabel(electronsTag_, electrons);

  std::vector<GenTarget> genTargets;
  for (std::size_t i = 0; i < genParticles->size(); ++i) {
    const reco::GenParticle& particle = (*genParticles)[i];
    const int absId = std::abs(particle.pdgId());
    if ((absId != 11 && absId != 13) || particle.status() != 1) continue;
    const Ancestors ancestry = traceAncestors(*genParticles, particle);
    if (ancestry.zIndex < 0 || ancestry.higgsIndex < 0 || ancestry.tauBeforeZ)
      continue;
    GenTarget target;
    target.index = static_cast<unsigned>(i);
    target.pdgId = particle.pdgId();
    target.zIndex = ancestry.zIndex;
    target.higgsIndex = ancestry.higgsIndex;
    target.pt = particle.pt();
    target.eta = particle.eta();
    target.phi = particle.phi();
    genTargets.push_back(target);
  }

  std::vector<RecoTarget> recoTargets;
  for (std::size_t i = 0; i < muons->size(); ++i) {
    const reco::Muon& muon = (*muons)[i];
    if (muon.pt() <= 5.0 || std::abs(muon.eta()) >= 2.4) continue;
    RecoTarget target;
    target.type = 13;
    target.index = static_cast<unsigned>(i);
    target.charge = muon.charge();
    target.pt = muon.pt();
    target.eta = muon.eta();
    target.phi = muon.phi();
    target.mass = muon.mass();
    recoTargets.push_back(target);
  }
  for (std::size_t i = 0; i < electrons->size(); ++i) {
    const reco::GsfElectron& electron = (*electrons)[i];
    if (electron.pt() <= 7.0 || std::abs(electron.eta()) >= 2.5) continue;
    RecoTarget target;
    target.type = 11;
    target.index = static_cast<unsigned>(i);
    target.charge = electron.charge();
    target.pt = electron.pt();
    target.eta = electron.eta();
    target.phi = electron.phi();
    target.mass = electron.mass();
    recoTargets.push_back(target);
  }

  std::vector<MatchOption> options;
  for (std::size_t r = 0; r < recoTargets.size(); ++r) {
    for (std::size_t g = 0; g < genTargets.size(); ++g) {
      if (recoTargets[r].type != std::abs(genTargets[g].pdgId)) continue;
      const double dr = deltaR(recoTargets[r].eta, recoTargets[r].phi,
                               genTargets[g].eta, genTargets[g].phi);
      if (dr >= maxDeltaR_) continue;
      MatchOption option;
      option.recoIndex = static_cast<unsigned>(r);
      option.genIndex = static_cast<unsigned>(g);
      option.dr = dr;
      options.push_back(option);
    }
  }
  std::sort(options.begin(), options.end(), MatchOptionLess());

  std::vector<bool> usedReco(recoTargets.size(), false);
  std::vector<bool> usedGen(genTargets.size(), false);
  std::vector<int> uniqueZ;
  nMatchedLeptons_ = 0;
  for (std::size_t i = 0; i < options.size(); ++i) {
    const MatchOption& option = options[i];
    if (usedReco[option.recoIndex] || usedGen[option.genIndex]) continue;
    usedReco[option.recoIndex] = true;
    usedGen[option.genIndex] = true;
    const RecoTarget& reco = recoTargets[option.recoIndex];
    const GenTarget& gen = genTargets[option.genIndex];

    recoType_ = reco.type;
    recoIndex_ = static_cast<int>(reco.index);
    recoCharge_ = reco.charge;
    recoPt_ = reco.pt;
    recoEta_ = reco.eta;
    recoPhi_ = reco.phi;
    recoMass_ = reco.mass;
    genIndex_ = static_cast<int>(gen.index);
    genPdgId_ = gen.pdgId;
    zIndex_ = gen.zIndex;
    higgsIndex_ = gen.higgsIndex;
    matchDeltaR_ = option.dr;
    leptons_->Fill();
    ++nMatchedLeptons_;
    if (std::find(uniqueZ.begin(), uniqueZ.end(), gen.zIndex) == uniqueZ.end())
      uniqueZ.push_back(gen.zIndex);
  }

  nGenTargetLeptons_ = static_cast<int>(genTargets.size());
  nRecoBaselineLeptons_ = static_cast<int>(recoTargets.size());
  nUniqueZ_ = static_cast<int>(uniqueZ.size());
  events_->Fill();
}

DEFINE_FWK_MODULE(TruthPairingAnalyzer);

