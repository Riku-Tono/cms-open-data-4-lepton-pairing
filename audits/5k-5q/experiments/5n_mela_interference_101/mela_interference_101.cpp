#include "Mela.h"
#include "TVar.hh"
#include "TLorentzVector.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <map>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

struct Lepton {
  int row_position{};
  int reco_type{};
  int reco_charge{};
  int pdg_id{};
  double pt{};
  double eta{};
  double phi{};
  double signed_mass{};
};

struct Event {
  std::string event_id;
  std::string classification;
  std::string channel;
  std::array<Lepton, 4> leptons;
};

using Pair = std::array<int, 2>;
using Pairing = std::array<Pair, 2>;

std::vector<std::string> split(const std::string& line, char delimiter) {
  std::vector<std::string> fields;
  std::stringstream stream(line);
  std::string field;
  while (std::getline(stream, field, delimiter)) fields.push_back(field);
  if (!line.empty() && line.back() == delimiter) fields.emplace_back();
  return fields;
}

std::vector<Event> readEvents(const std::string& path) {
  std::ifstream input(path);
  if (!input) throw std::runtime_error("Cannot open input CSV: " + path);
  std::string line;
  if (!std::getline(input, line)) throw std::runtime_error("Empty input CSV");
  const auto header = split(line, ',');
  std::map<std::string, std::size_t> column;
  for (std::size_t i = 0; i < header.size(); ++i) column[header[i]] = i;
  const std::vector<std::string> required{
      "event_id", "classification", "channel", "row_position", "reco_type",
      "reco_charge", "pdg_id", "reco_pt", "reco_eta", "reco_phi", "reco_mass"};
  for (const auto& name : required) {
    if (!column.count(name)) throw std::runtime_error("Missing column: " + name);
  }

  std::vector<Event> events;
  std::map<std::string, std::size_t> event_index;
  std::map<std::string, std::array<bool, 4>> occupied;
  while (std::getline(input, line)) {
    if (line.empty()) continue;
    const auto fields = split(line, ',');
    if (fields.size() != header.size()) throw std::runtime_error("Malformed CSV row");
    const std::string event_id = fields[column.at("event_id")];
    if (!event_index.count(event_id)) {
      event_index[event_id] = events.size();
      events.push_back(Event{event_id, fields[column.at("classification")],
                             fields[column.at("channel")], {}});
      occupied[event_id] = {false, false, false, false};
    }
    Event& event = events.at(event_index.at(event_id));
    const int row = std::stoi(fields[column.at("row_position")]);
    if (row < 0 || row > 3 || occupied[event_id].at(row)) {
      throw std::runtime_error("Invalid or duplicate row_position for " + event_id);
    }
    occupied[event_id].at(row) = true;
    event.leptons.at(row) = Lepton{
        row,
        std::stoi(fields[column.at("reco_type")]),
        std::stoi(fields[column.at("reco_charge")]),
        std::stoi(fields[column.at("pdg_id")]),
        std::stod(fields[column.at("reco_pt")]),
        std::stod(fields[column.at("reco_eta")]),
        std::stod(fields[column.at("reco_phi")]),
        std::stod(fields[column.at("reco_mass")])};
  }
  for (const auto& event : events) {
    for (bool present : occupied.at(event.event_id)) {
      if (!present) throw std::runtime_error("Event does not have four rows: " + event.event_id);
    }
  }
  if (events.size() != 101) throw std::runtime_error("Expected exactly 101 events");
  return events;
}

TLorentzVector makeP4(const Lepton& lepton) {
  TLorentzVector p4;
  p4.SetPtEtaPhiM(lepton.pt, lepton.eta, lepton.phi, std::abs(lepton.signed_mass));
  return p4;
}

float computeProbability(Mela& mela, const Event& event, const std::array<int, 4>& order,
                         const std::array<int, 4>& ids,
                         TVar::LeptonInterference interference) {
  SimpleParticleCollection_t daughters;
  daughters.reserve(4);
  for (int slot = 0; slot < 4; ++slot) {
    const int row = order.at(slot);
    daughters.push_back(SimpleParticle_t(ids.at(row), makeP4(event.leptons.at(row))));
  }
  mela.setCandidateDecayMode(TVar::CandidateDecay_ZZ);
  mela.setInputEvent(&daughters, nullptr, nullptr, false);
  mela.setProcess(TVar::HSMHiggs, TVar::JHUGen, TVar::ZZGG);
  mela.setMelaLeptonInterference(interference);
  float probability = 0.f;
  mela.computeP(probability, false);
  mela.resetInputEvent();
  return probability;
}

std::vector<Pairing> validPairings(const Event& event) {
  const std::array<Pairing, 3> all{{
      Pairing{{Pair{{0, 1}}, Pair{{2, 3}}}},
      Pairing{{Pair{{0, 2}}, Pair{{1, 3}}}},
      Pairing{{Pair{{0, 3}}, Pair{{1, 2}}}},
  }};
  std::vector<Pairing> valid;
  for (const auto& pairing : all) {
    bool ok = true;
    for (const auto& pair : pairing) {
      const auto& a = event.leptons.at(pair[0]);
      const auto& b = event.leptons.at(pair[1]);
      ok = ok && std::abs(a.reco_type) == std::abs(b.reco_type)
              && a.reco_charge == -b.reco_charge;
    }
    if (ok) valid.push_back(pairing);
  }
  if (valid.size() != 2) throw std::runtime_error("Expected two OSSF pairings for " + event.event_id);
  return valid;
}

std::array<int, 4> pairingOrder(const Pairing& pairing) {
  return {pairing[0][0], pairing[0][1], pairing[1][0], pairing[1][1]};
}

std::array<int, 4> controlIds(const Event& event, const Pairing& pairing) {
  std::array<int, 4> ids{};
  for (int pair_index = 0; pair_index < 2; ++pair_index) {
    const int flavor = pair_index == 0 ? 11 : 13;
    for (int row : pairing[pair_index]) ids.at(row) = -event.leptons.at(row).reco_charge * flavor;
  }
  return ids;
}

std::vector<std::array<int, 4>> structuredOrders(const Pairing& pairing) {
  std::vector<std::array<int, 4>> result;
  for (int swap_pairs = 0; swap_pairs < 2; ++swap_pairs) {
    for (int swap_first = 0; swap_first < 2; ++swap_first) {
      for (int swap_second = 0; swap_second < 2; ++swap_second) {
        auto first = pairing[0];
        auto second = pairing[1];
        if (swap_first) std::swap(first[0], first[1]);
        if (swap_second) std::swap(second[0], second[1]);
        if (swap_pairs) std::swap(first, second);
        result.push_back({first[0], first[1], second[0], second[1]});
      }
    }
  }
  return result;
}

double pairMass(const Event& event, const Pair& pair) {
  return (makeP4(event.leptons.at(pair[0])) + makeP4(event.leptons.at(pair[1]))).M();
}

double z1Distance(const Event& event, const Pairing& pairing) {
  constexpr double mz = 91.2;
  return std::min(std::abs(pairMass(event, pairing[0]) - mz),
                  std::abs(pairMass(event, pairing[1]) - mz));
}

std::string pairingString(const Pairing& pairing) {
  std::ostringstream out;
  out << pairing[0][0] << '-' << pairing[0][1] << '|'
      << pairing[1][0] << '-' << pairing[1][1];
  return out.str();
}

double relativeDifference(double value, double reference) {
  if (reference == 0.) return std::numeric_limits<double>::quiet_NaN();
  return (value - reference) / reference;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 3) {
    std::cerr << "Usage: mela_interference_101 INPUT.csv OUTPUT.csv\n";
    return 2;
  }
  try {
    const auto events = readEvents(argv[1]);
    std::ofstream output(argv[2]);
    if (!output) throw std::runtime_error("Cannot open output CSV");
    output << std::setprecision(17);
    output << "event_id,classification,channel,pairing_a,pairing_b,pairing_a_m1_gev,"
              "pairing_a_m2_gev,pairing_b_m1_gev,pairing_b_m2_gev,closest_pairing,"
              "p_full,p_4l_interf_off,p_a_control,p_b_control,symmetry_factor,"
              "p_no_interference,p_interference,relative_interference,log_full_over_no_interference,"
              "full_vs_closest_control_relative,structured_order_count,"
              "max_full_structured_order_abs_diff,structured_order_validation_pass,elapsed_seconds\n";

    Mela mela(8., 125., TVar::ERROR);
    constexpr double symmetry_factor = 0.5;
    std::size_t completed = 0;
    for (const auto& event : events) {
      const auto start = std::chrono::steady_clock::now();
      const auto pairings = validPairings(event);
      const auto canonical_order = pairingOrder(pairings[0]);
      std::array<int, 4> original_ids{};
      for (int row = 0; row < 4; ++row) original_ids[row] = event.leptons[row].pdg_id;

      const float p_full = computeProbability(mela, event, canonical_order, original_ids, TVar::InterfOn);
      const float p_off = computeProbability(mela, event, canonical_order, original_ids, TVar::InterfOff);
      const float p_a = computeProbability(mela, event, pairingOrder(pairings[0]),
                                           controlIds(event, pairings[0]), TVar::InterfOff);
      const float p_b = computeProbability(mela, event, pairingOrder(pairings[1]),
                                           controlIds(event, pairings[1]), TVar::InterfOff);
      const double p_no_interference = symmetry_factor * (static_cast<double>(p_a) + p_b);
      const double p_interference = static_cast<double>(p_full) - p_no_interference;

      double max_order_diff = 0.;
      int order_count = 0;
      for (const auto& pairing : pairings) {
        for (const auto& order : structuredOrders(pairing)) {
          const float current = computeProbability(mela, event, order, original_ids, TVar::InterfOn);
          max_order_diff = std::max(max_order_diff,
                                    std::abs(static_cast<double>(current) - p_full));
          ++order_count;
        }
      }
      const double order_tolerance = std::max(1e-12, std::abs(static_cast<double>(p_full)) * 1e-6);
      const bool order_pass = max_order_diff <= order_tolerance;
      const int closest = z1Distance(event, pairings[0]) <= z1Distance(event, pairings[1]) ? 0 : 1;
      const double closest_control = closest == 0 ? p_a : p_b;
      const auto stop = std::chrono::steady_clock::now();
      const double elapsed = std::chrono::duration<double>(stop - start).count();

      output << event.event_id << ',' << event.classification << ',' << event.channel << ','
             << pairingString(pairings[0]) << ',' << pairingString(pairings[1]) << ','
             << pairMass(event, pairings[0][0]) << ',' << pairMass(event, pairings[0][1]) << ','
             << pairMass(event, pairings[1][0]) << ',' << pairMass(event, pairings[1][1]) << ','
             << (closest == 0 ? 'A' : 'B') << ',' << p_full << ',' << p_off << ',' << p_a << ','
             << p_b << ',' << symmetry_factor << ',' << p_no_interference << ','
             << p_interference << ',' << relativeDifference(p_full, p_no_interference) << ','
             << std::log(static_cast<double>(p_full) / p_no_interference) << ','
             << relativeDifference(p_full, closest_control) << ',' << order_count << ','
             << max_order_diff << ',' << (order_pass ? 1 : 0) << ',' << elapsed << '\n';
      output.flush();
      ++completed;
      std::cerr << "completed=" << completed << "/" << events.size()
                << " event_id=" << event.event_id << " elapsed_seconds=" << elapsed << '\n';
    }
    return 0;
  } catch (const std::exception& error) {
    std::cerr << "ERROR: " << error.what() << '\n';
    return 1;
  }
}
