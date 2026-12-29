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

Ancestors traceLegacyMotherZero(const reco::GenParticleCollection& particles,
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

class Top10AncestryAuditAnalyzer : public edm::EDAnalyzer {
 public:
  explicit Top10AncestryAuditAnalyzer(const edm::ParameterSet& config);
  virtual ~Top10AncestryAuditAnalyzer() {}

 private:
  virtual void analyze(const edm::Event&, const edm::EventSetup&);

  edm::InputTag genParticlesTag_;
  edm::InputTag muonsTag_;
  edm::InputTag electronsTag_;
  double maxDeltaR_;

  TTree* particles_;
  TTree* relations_;
  TTree* matches_;
  TTree* events_;

  unsigned int run_;
  unsigned int lumi_;
  unsigned long long event_;

  int particleIndex_;
  int pdgId_;
  int status_;
  int statusFlagsAvailable_;
  unsigned long long statusFlags_;
  double px_;
  double py_;
  double pz_;
  double energy_;
  double mass_;
  double pt_;
  double eta_;
  double phi_;
  int nMothers_;
  int nDaughters_;
  int isMatchedGenLepton_;

  int relationParticleIndex_;
  int relativeIndex_;
  int relativePosition_;
  int relationKind_;

  int rowPosition_;
  int recoType_;
  int recoIndex_;
  int recoCharge_;
  double recoPt_;
  double recoEta_;
  double recoPhi_;
  double recoMass_;
  int genIndex_;
  int genPdgId_;
  int legacyZIndex_;
  int legacyHiggsIndex_;
  double matchDeltaR_;

  int nGenParticles_;
  int nGenTargets_;
  int nRecoTargets_;
  int nMatched_;
};

Top10AncestryAuditAnalyzer::Top10AncestryAuditAnalyzer(
    const edm::ParameterSet& config)
    : genParticlesTag_(config.getParameter<edm::InputTag>("genParticles")),
      muonsTag_(config.getParameter<edm::InputTag>("muons")),
      electronsTag_(config.getParameter<edm::InputTag>("electrons")),
      maxDeltaR_(config.getParameter<double>("maxDeltaR")) {
  edm::Service<TFileService> fs;
  particles_ = fs->make<TTree>("particles", "all genParticles for fixed canary events");
  relations_ = fs->make<TTree>("relations", "all mother and daughter references");
  matches_ = fs->make<TTree>("matches", "legacy reco-gen matches");
  events_ = fs->make<TTree>("events", "fixed canary event summary");

  particles_->Branch("run", &run_, "run/i");
  particles_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  particles_->Branch("event", &event_, "event/l");
  particles_->Branch("particle_index", &particleIndex_, "particle_index/I");
  particles_->Branch("pdg_id", &pdgId_, "pdg_id/I");
  particles_->Branch("status", &status_, "status/I");
  particles_->Branch("status_flags_available", &statusFlagsAvailable_, "status_flags_available/I");
  particles_->Branch("status_flags", &statusFlags_, "status_flags/l");
  particles_->Branch("px", &px_, "px/D");
  particles_->Branch("py", &py_, "py/D");
  particles_->Branch("pz", &pz_, "pz/D");
  particles_->Branch("energy", &energy_, "energy/D");
  particles_->Branch("mass", &mass_, "mass/D");
  particles_->Branch("pt", &pt_, "pt/D");
  particles_->Branch("eta", &eta_, "eta/D");
  particles_->Branch("phi", &phi_, "phi/D");
  particles_->Branch("n_mothers", &nMothers_, "n_mothers/I");
  particles_->Branch("n_daughters", &nDaughters_, "n_daughters/I");
  particles_->Branch("is_matched_gen_lepton", &isMatchedGenLepton_, "is_matched_gen_lepton/I");

  relations_->Branch("run", &run_, "run/i");
  relations_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  relations_->Branch("event", &event_, "event/l");
  relations_->Branch("particle_index", &relationParticleIndex_, "particle_index/I");
  relations_->Branch("relative_index", &relativeIndex_, "relative_index/I");
  relations_->Branch("relative_position", &relativePosition_, "relative_position/I");
  relations_->Branch("relation_kind", &relationKind_, "relation_kind/I");

  matches_->Branch("run", &run_, "run/i");
  matches_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  matches_->Branch("event", &event_, "event/l");
  matches_->Branch("row_position", &rowPosition_, "row_position/I");
  matches_->Branch("reco_type", &recoType_, "reco_type/I");
  matches_->Branch("reco_index", &recoIndex_, "reco_index/I");
  matches_->Branch("reco_charge", &recoCharge_, "reco_charge/I");
  matches_->Branch("reco_pt", &recoPt_, "reco_pt/D");
  matches_->Branch("reco_eta", &recoEta_, "reco_eta/D");
  matches_->Branch("reco_phi", &recoPhi_, "reco_phi/D");
  matches_->Branch("reco_mass", &recoMass_, "reco_mass/D");
  matches_->Branch("gen_index", &genIndex_, "gen_index/I");
  matches_->Branch("gen_pdg_id", &genPdgId_, "gen_pdg_id/I");
  matches_->Branch("legacy_z_index", &legacyZIndex_, "legacy_z_index/I");
  matches_->Branch("legacy_higgs_index", &legacyHiggsIndex_, "legacy_higgs_index/I");
  matches_->Branch("match_delta_r", &matchDeltaR_, "match_delta_r/D");

  events_->Branch("run", &run_, "run/i");
  events_->Branch("luminosityBlock", &lumi_, "luminosityBlock/i");
  events_->Branch("event", &event_, "event/l");
  events_->Branch("n_gen_particles", &nGenParticles_, "n_gen_particles/I");
  events_->Branch("n_gen_targets", &nGenTargets_, "n_gen_targets/I");
  events_->Branch("n_reco_targets", &nRecoTargets_, "n_reco_targets/I");
  events_->Branch("n_matched", &nMatched_, "n_matched/I");
}

void Top10AncestryAuditAnalyzer::analyze(const edm::Event& input,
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
    const Ancestors ancestry = traceLegacyMotherZero(*genParticles, particle);
    if (ancestry.zIndex < 0 || ancestry.higgsIndex < 0 || ancestry.tauBeforeZ) continue;
    GenTarget target;
    target.index = static_cast<unsigned>(i);
    target.pdgId = particle.pdgId();
    target.zIndex = ancestry.zIndex;
    target.higgsIndex = ancestry.higgsIndex;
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
  std::vector<MatchOption> accepted;
  for (std::size_t i = 0; i < options.size(); ++i) {
    const MatchOption& option = options[i];
    if (usedReco[option.recoIndex] || usedGen[option.genIndex]) continue;
    usedReco[option.recoIndex] = true;
    usedGen[option.genIndex] = true;
    accepted.push_back(option);
  }
  std::sort(accepted.begin(), accepted.end(), MatchOptionLess());

  std::vector<bool> matchedParticle(genParticles->size(), false);
  for (std::size_t i = 0; i < accepted.size(); ++i) {
    matchedParticle[genTargets[accepted[i].genIndex].index] = true;
  }

  statusFlagsAvailable_ = 0;
  statusFlags_ = 0;
  for (std::size_t i = 0; i < genParticles->size(); ++i) {
    const reco::GenParticle& particle = (*genParticles)[i];
    particleIndex_ = static_cast<int>(i);
    pdgId_ = particle.pdgId();
    status_ = particle.status();
    px_ = particle.px();
    py_ = particle.py();
    pz_ = particle.pz();
    energy_ = particle.energy();
    mass_ = particle.mass();
    pt_ = particle.pt();
    eta_ = particle.eta();
    phi_ = particle.phi();
    nMothers_ = static_cast<int>(particle.numberOfMothers());
    nDaughters_ = static_cast<int>(particle.numberOfDaughters());
    isMatchedGenLepton_ = matchedParticle[i] ? 1 : 0;
    particles_->Fill();

    relationParticleIndex_ = static_cast<int>(i);
    relationKind_ = 0;  // relative is a mother
    for (std::size_t j = 0; j < particle.numberOfMothers(); ++j) {
      relativePosition_ = static_cast<int>(j);
      relativeIndex_ = candidateIndex(*genParticles, particle.mother(j));
      relations_->Fill();
    }
    relationKind_ = 1;  // relative is a daughter
    for (std::size_t j = 0; j < particle.numberOfDaughters(); ++j) {
      relativePosition_ = static_cast<int>(j);
      relativeIndex_ = candidateIndex(*genParticles, particle.daughter(j));
      relations_->Fill();
    }
  }

  for (std::size_t i = 0; i < accepted.size(); ++i) {
    const MatchOption& option = accepted[i];
    const RecoTarget& reco = recoTargets[option.recoIndex];
    const GenTarget& gen = genTargets[option.genIndex];
    rowPosition_ = static_cast<int>(i);
    recoType_ = reco.type;
    recoIndex_ = static_cast<int>(reco.index);
    recoCharge_ = reco.charge;
    recoPt_ = reco.pt;
    recoEta_ = reco.eta;
    recoPhi_ = reco.phi;
    recoMass_ = reco.mass;
    genIndex_ = static_cast<int>(gen.index);
    genPdgId_ = gen.pdgId;
    legacyZIndex_ = gen.zIndex;
    legacyHiggsIndex_ = gen.higgsIndex;
    matchDeltaR_ = option.dr;
    matches_->Fill();
  }

  nGenParticles_ = static_cast<int>(genParticles->size());
  nGenTargets_ = static_cast<int>(genTargets.size());
  nRecoTargets_ = static_cast<int>(recoTargets.size());
  nMatched_ = static_cast<int>(accepted.size());
  events_->Fill();
}

DEFINE_FWK_MODULE(Top10AncestryAuditAnalyzer);
