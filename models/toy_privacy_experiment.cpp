#include "fuzzy_ops.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

struct Candidate {
  std::string name;
  int encoded;
};

struct Scenario {
  std::string name;
  std::vector<Candidate> candidates;
  double initial_mean;
  double initial_sigma;
  double observed_value;
  std::vector<double> noise_seq;
  double alpha;
  int k_threshold;
};

double Log2(double x) {
  return std::log(x) / std::log(2.0);
}

std::vector<double> PrivacyMap(const fdy::FuzzyNumber &belief,
                               const std::vector<Candidate> &candidates) {
  std::vector<double> raw;
  raw.reserve(candidates.size());

  double max_mu = 0.0;
  const double membership_scale = static_cast<double>(
      std::max(1, fdy::FuzzyNumber::kMembershipLevels - 1));
  for (const Candidate &candidate : candidates) {
    const double mu =
        static_cast<double>(belief.MembershipLevel(candidate.encoded)) /
        membership_scale;
    raw.push_back(mu);
    if (mu > max_mu) {
      max_mu = mu;
    }
  }

  if (max_mu <= 0.0) {
    return std::vector<double>(candidates.size(), 0.0);
  }

  std::vector<double> normalized;
  normalized.reserve(raw.size());
  for (double mu : raw) {
    normalized.push_back(mu / max_mu);
  }
  return normalized;
}

int AlphaSupportSize(const std::vector<double> &privacy_map, double alpha) {
  int support = 0;
  for (double mu : privacy_map) {
    if (mu >= alpha) {
      ++support;
    }
  }
  return support;
}

double HartleyFromSupport(int support) {
  return (support > 0) ? Log2(static_cast<double>(support)) : 0.0;
}

double NormalizedAnonymity(int support, std::size_t domain_size) {
  if (support <= 0 || domain_size <= 1) {
    return 0.0;
  }

  const double denom = Log2(static_cast<double>(domain_size));
  if (denom <= 0.0) {
    return 0.0;
  }
  return HartleyFromSupport(support) / denom;
}

void WriteTraceHeader(std::ofstream &out) {
  out << "scenario,session,noise_sigma,posterior_mean,posterior_sigma,"
         "mu_ue_a,mu_ue_b,mu_ue_c,mu_ue_d,a_eff,h_priv,a_norm,"
         "unlinkable,leak_entropy_before,leak_entropy_after,"
         "support_before_alpha05,support_after_alpha05,hartley_drop_bits\n";
}

void WriteBudgetHeader(std::ofstream &out) {
  out << "scenario,noise_sigma,max_sessions,tau_priv,final_session,final_mean,"
         "final_sigma,final_mu_true,final_mu_alt,a_eff_final,h_priv_final,"
         "a_norm_final,unlinkable_final\n";
}

void RunTraceScenario(const Scenario &scenario, std::ofstream &out) {
  using fdy::FuzzyNumber;

  FuzzyNumber belief(scenario.initial_mean, scenario.initial_sigma, 0, 255);

  for (std::size_t session = 0; session < scenario.noise_seq.size(); ++session) {
    const double noise_sigma = scenario.noise_seq[session];
    const fdy::LeakResult leak =
        fdy::LeakInformation(belief, scenario.observed_value, noise_sigma);
    belief = leak.updated_key;

    const std::vector<double> privacy_map =
        PrivacyMap(belief, scenario.candidates);
    const int a_eff = AlphaSupportSize(privacy_map, scenario.alpha);
    const double h_priv = HartleyFromSupport(a_eff);
    const double a_norm =
        NormalizedAnonymity(a_eff, scenario.candidates.size());
    const int unlinkable = (a_eff >= scenario.k_threshold) ? 1 : 0;

    out << scenario.name << ","
        << (session + 1) << ","
        << std::fixed << std::setprecision(6)
        << noise_sigma << ","
        << belief.mean() << ","
        << belief.sigma() << ",";

    for (std::size_t i = 0; i < 4; ++i) {
      if (i < privacy_map.size()) {
        out << privacy_map[i];
      } else {
        out << "";
      }
      out << ",";
    }

    out << a_eff << ","
        << h_priv << ","
        << a_norm << ","
        << unlinkable << ","
        << leak.entropy_before << ","
        << leak.entropy_after << ","
        << leak.support_before_alpha05 << ","
        << leak.support_after_alpha05 << ","
        << leak.hartley_drop_bits << "\n";
  }
}

void RunBudgetSweep(std::ofstream &out) {
  using fdy::FuzzyNumber;

  const std::vector<Candidate> candidates = {
      {"UE_A", 96},
      {"UE_B", 160},
  };
  const std::vector<double> noise_sweep = {
      120.0, 90.0, 70.0, 60.0, 50.0, 40.0, 30.0, 25.0, 20.0, 15.0, 10.0};
  const double alpha = 0.5;
  const int k_threshold = 2;
  const int max_sessions = 6;
  const double observed_value = 96.0;
  const double initial_mean = 127.5;
  const double initial_sigma = 120.0;

  for (double noise_sigma : noise_sweep) {
    FuzzyNumber belief(initial_mean, initial_sigma, 0, 255);
    int tau_priv = -1;
    int final_session = 0;

    for (int session = 1; session <= max_sessions; ++session) {
      const fdy::LeakResult leak =
          fdy::LeakInformation(belief, observed_value, noise_sigma);
      belief = leak.updated_key;

      const std::vector<double> privacy_map = PrivacyMap(belief, candidates);
      const int a_eff = AlphaSupportSize(privacy_map, alpha);
      if (tau_priv < 0 && a_eff < k_threshold) {
        tau_priv = session;
      }
      final_session = session;

      if (tau_priv >= 0) {
        break;
      }
    }

    const std::vector<double> final_privacy_map =
        PrivacyMap(belief, candidates);
    const int a_eff = AlphaSupportSize(final_privacy_map, alpha);
    const double h_priv = HartleyFromSupport(a_eff);
    const double a_norm = NormalizedAnonymity(a_eff, candidates.size());
    const int unlinkable = (a_eff >= k_threshold) ? 1 : 0;

    out << "two_id_budget"
        << ","
        << std::fixed << std::setprecision(6)
        << noise_sigma << ","
        << max_sessions << ","
        << tau_priv << ","
        << final_session << ","
        << belief.mean() << ","
        << belief.sigma() << ","
        << final_privacy_map[0] << ","
        << final_privacy_map[1] << ","
        << a_eff << ","
        << h_priv << ","
        << a_norm << ","
        << unlinkable << "\n";
  }
}

}  // namespace

int main(int argc, char **argv) {
  if (argc != 3) {
    std::cerr << "usage: toy_privacy_experiment <trace_csv> <budget_csv>\n";
    return 1;
  }

  std::ofstream trace_out(argv[1]);
  std::ofstream budget_out(argv[2]);
  if (!trace_out.is_open() || !budget_out.is_open()) {
    std::cerr << "could not open output files\n";
    return 1;
  }

  const Scenario trace_scenario = {
      "four_id_gradual",
      {
          {"UE_A", 64},
          {"UE_B", 96},
          {"UE_C", 128},
          {"UE_D", 192},
      },
      127.5,
      120.0,
      64.0,
      {140.0, 90.0, 60.0, 40.0, 25.0, 15.0},
      0.5,
      2,
  };

  WriteTraceHeader(trace_out);
  RunTraceScenario(trace_scenario, trace_out);

  WriteBudgetHeader(budget_out);
  RunBudgetSweep(budget_out);

  return 0;
}
