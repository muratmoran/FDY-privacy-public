#include "fuzzy_ops.h"
#include "reduced_privacy_metrics.h"

#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace {

using Candidate = fdy_privacy::CandidateFingerprint;

struct World {
  std::string name;
  int hidden_candidate;
};

struct BeliefPair {
  fdy::FuzzyNumber concealed;
  fdy::FuzzyNumber response;
};

struct WorldState {
  BeliefPair anchor;
  BeliefPair target;
};

struct Config {
  double alpha;
  int k_threshold;
  double prior_mean;
  double prior_sigma;
  double anchor_concealed_noise;
  double anchor_response_noise;
  double trace_concealed_noise;
  double trace_response_noise;
  int max_budget_sessions;
  std::vector<std::pair<double, double>> budget_noise_pairs;
};

struct AblationScenario {
  std::string name;
  bool apply_concealed;
  bool apply_response;
  double concealed_noise;
  double response_noise;
};

const Candidate &CandidateAt(const std::vector<Candidate> &candidates, int index) {
  return candidates.at(static_cast<std::size_t>(index));
}

std::vector<std::pair<double, double>> ParseBudgetPairs(
    const std::string &spec) {
  std::vector<std::pair<double, double>> pairs;
  std::stringstream ss(spec);
  std::string token;
  while (std::getline(ss, token, ',')) {
    const std::size_t colon = token.find(':');
    if (colon == std::string::npos) {
      throw std::invalid_argument("budget-pair token missing ':'");
    }
    const double concealed = std::stod(token.substr(0, colon));
    const double response = std::stod(token.substr(colon + 1));
    pairs.push_back({concealed, response});
  }
  if (pairs.empty()) {
    throw std::invalid_argument("budget-pair specification is empty");
  }
  return pairs;
}

std::vector<double> PrivacyMap(const BeliefPair &target,
                               const std::vector<Candidate> &candidates) {
  return fdy_privacy::PrivacyMap(target.concealed, target.response, candidates);
}

int AlphaSupportSize(const std::vector<double> &privacy_map, double alpha) {
  return fdy_privacy::AlphaSupportSize(privacy_map, alpha);
}

double HartleyFromSupport(int support) {
  return fdy_privacy::HartleyFromSupport(support);
}

double NormalizedAnonymity(int support, std::size_t domain_size) {
  return fdy_privacy::NormalizedAnonymity(support, domain_size);
}

WorldState InitialWorldState(const Config &config) {
  const fdy::FuzzyNumber prior(config.prior_mean, config.prior_sigma, 0, 255);
  return {
      {prior, prior},
      {prior, prior},
  };
}

void WriteTraceHeader(std::ofstream &out) {
  out << "world,hidden_subscriber,step,session,step_name,step_class,visible_class,"
         "anchor_concealed_mean,anchor_concealed_sigma,anchor_response_mean,"
         "anchor_response_sigma,target_concealed_mean,target_concealed_sigma,"
         "target_response_mean,target_response_sigma,mu_ue_a,mu_ue_b,"
         "a_eff,h_priv,a_norm,unlinkable\n";
}

void WriteSummaryHeader(std::ofstream &out) {
  out << "world,mode,hidden_subscriber,target_concealed_noise,"
         "target_response_noise,mu_ue_a,mu_ue_b,a_eff,h_priv,a_norm,unlinkable\n";
}

void WriteBudgetHeader(std::ofstream &out) {
  out << "world,hidden_subscriber,target_concealed_noise,target_response_noise,"
         "max_sessions,tau_priv,final_session,mu_ue_a,mu_ue_b,a_eff_final,"
         "h_priv_final,a_norm_final,unlinkable_final\n";
}

void WriteAblationBudgetHeader(std::ofstream &out) {
  out << "world,mode,hidden_subscriber,target_concealed_noise,target_response_noise,"
         "max_sessions,tau_priv,final_session,mu_ue_a,mu_ue_b,a_eff_final,"
         "h_priv_final,a_norm_final,unlinkable_final\n";
}

void WriteTraceRow(std::ofstream &out,
                   const World &world,
                   const WorldState &state,
                   const std::vector<Candidate> &candidates,
                   const Config &config,
                   int step,
                   int session,
                   const std::string &step_name,
                   const std::string &step_class,
                   const std::string &visible_class) {
  const std::vector<double> privacy_map = PrivacyMap(state.target, candidates);
  const int a_eff = AlphaSupportSize(privacy_map, config.alpha);
  const double h_priv = HartleyFromSupport(a_eff);
  const double a_norm = NormalizedAnonymity(a_eff, candidates.size());
  const int unlinkable = (a_eff >= config.k_threshold) ? 1 : 0;

  out << world.name << ","
      << CandidateAt(candidates, world.hidden_candidate).name << ","
      << step << ","
      << session << ","
      << step_name << ","
      << step_class << ","
      << visible_class << ","
      << std::fixed << std::setprecision(6)
      << state.anchor.concealed.mean() << ","
      << state.anchor.concealed.sigma() << ","
      << state.anchor.response.mean() << ","
      << state.anchor.response.sigma() << ","
      << state.target.concealed.mean() << ","
      << state.target.concealed.sigma() << ","
      << state.target.response.mean() << ","
      << state.target.response.sigma() << ","
      << privacy_map[0] << ","
      << privacy_map[1] << ","
      << a_eff << ","
      << h_priv << ","
      << a_norm << ","
      << unlinkable << "\n";
}

void ApplyAnchorLeak(WorldState &state, const Candidate &anchor_candidate,
                     const Config &config, bool concealed_site) {
  if (concealed_site) {
    state.anchor.concealed = fdy::LeakInformation(
                                 state.anchor.concealed,
                                 static_cast<double>(anchor_candidate.concealed_fp),
                                 config.anchor_concealed_noise)
                                 .updated_key;
  } else {
    state.anchor.response = fdy::LeakInformation(
                                state.anchor.response,
                                static_cast<double>(anchor_candidate.response_fp),
                                config.anchor_response_noise)
                                .updated_key;
  }
}

void ApplyTargetLeak(WorldState &state, const Candidate &target_candidate,
                     double noise_sigma, bool concealed_site) {
  if (concealed_site) {
    state.target.concealed = fdy::LeakInformation(
                                 state.target.concealed,
                                 static_cast<double>(target_candidate.concealed_fp),
                                 noise_sigma)
                                 .updated_key;
  } else {
    state.target.response = fdy::LeakInformation(
                                state.target.response,
                                static_cast<double>(target_candidate.response_fp),
                                noise_sigma)
                                .updated_key;
  }
}

void ApplyScenarioTargetLeaks(WorldState &state,
                              const Candidate &target_candidate,
                              const AblationScenario &scenario) {
  if (scenario.apply_concealed) {
    ApplyTargetLeak(state, target_candidate, scenario.concealed_noise, true);
  }
  if (scenario.apply_response) {
    ApplyTargetLeak(state, target_candidate, scenario.response_noise, false);
  }
}

void RunTraceWorld(std::ofstream &out,
                   const World &world,
                   const std::vector<Candidate> &candidates,
                   const Config &config) {
  WorldState state = InitialWorldState(config);
  const Candidate &anchor_candidate = candidates[0];
  const Candidate &hidden_candidate = CandidateAt(candidates, world.hidden_candidate);
  int step = 0;

  WriteTraceRow(out, world, state, candidates, config, ++step, 1,
                "s1_public_concealed_id", "public", "M_ConcealedId");
  ApplyAnchorLeak(state, anchor_candidate, config, true);
  WriteTraceRow(out, world, state, candidates, config, ++step, 1,
                "s1_leak_concealed_id", "leak", "Leak_ConcealedId");
  WriteTraceRow(out, world, state, candidates, config, ++step, 1,
                "s1_public_challenge", "public", "M_Challenge");
  ApplyAnchorLeak(state, anchor_candidate, config, false);
  WriteTraceRow(out, world, state, candidates, config, ++step, 1,
                "s1_leak_response", "leak", "Leak_Response");
  WriteTraceRow(out, world, state, candidates, config, ++step, 1,
                "s1_public_response", "public", "M_Response");

  WriteTraceRow(out, world, state, candidates, config, ++step, 2,
                "s2_public_concealed_id", "public", "M_ConcealedId");
  ApplyTargetLeak(state, hidden_candidate, config.trace_concealed_noise, true);
  WriteTraceRow(out, world, state, candidates, config, ++step, 2,
                "s2_leak_concealed_id", "leak", "Leak_ConcealedId");
  WriteTraceRow(out, world, state, candidates, config, ++step, 2,
                "s2_public_challenge", "public", "M_Challenge");
  ApplyTargetLeak(state, hidden_candidate, config.trace_response_noise, false);
  WriteTraceRow(out, world, state, candidates, config, ++step, 2,
                "s2_leak_response", "leak", "Leak_Response");
  WriteTraceRow(out, world, state, candidates, config, ++step, 2,
                "s2_public_response", "public", "M_Response");
}

void WriteSummaryRow(std::ofstream &out,
                     const World &world,
                     const std::vector<Candidate> &candidates,
                     const std::string &mode,
                     const BeliefPair &target,
                     double concealed_noise,
                     double response_noise,
                     const Config &config) {
  const std::vector<double> privacy_map = PrivacyMap(target, candidates);
  const int a_eff = AlphaSupportSize(privacy_map, config.alpha);
  const double h_priv = HartleyFromSupport(a_eff);
  const double a_norm = NormalizedAnonymity(a_eff, candidates.size());
  const int unlinkable = (a_eff >= config.k_threshold) ? 1 : 0;

  out << world.name << ","
      << mode << ","
      << CandidateAt(candidates, world.hidden_candidate).name << ","
      << std::fixed << std::setprecision(6)
      << concealed_noise << ","
      << response_noise << ","
      << privacy_map[0] << ","
      << privacy_map[1] << ","
      << a_eff << ","
      << h_priv << ","
      << a_norm << ","
      << unlinkable << "\n";
}

void RunSummary(std::ofstream &out,
                const std::vector<World> &worlds,
                const std::vector<Candidate> &candidates,
                const Config &config) {
  for (const World &world : worlds) {
    WorldState public_only = InitialWorldState(config);
    WriteSummaryRow(out, world, candidates, "public_only", public_only.target,
                    0.0, 0.0, config);

    WorldState leaky = InitialWorldState(config);
    ApplyTargetLeak(leaky, CandidateAt(candidates, world.hidden_candidate),
                    config.trace_concealed_noise, true);
    ApplyTargetLeak(leaky, CandidateAt(candidates, world.hidden_candidate),
                    config.trace_response_noise, false);
    WriteSummaryRow(out, world, candidates, "leaky", leaky.target,
                    config.trace_concealed_noise, config.trace_response_noise,
                    config);
  }
}

void RunBudgetSweep(std::ofstream &out,
                    const std::vector<World> &worlds,
                    const std::vector<Candidate> &candidates,
                    const Config &config) {
  for (const World &world : worlds) {
    const Candidate &hidden_candidate = CandidateAt(candidates, world.hidden_candidate);

    for (const auto &noise_pair : config.budget_noise_pairs) {
      const double concealed_noise = noise_pair.first;
      const double response_noise = noise_pair.second;
      WorldState state = InitialWorldState(config);
      int tau_priv = -1;
      int final_session = 0;

      for (int session = 1; session <= config.max_budget_sessions; ++session) {
        ApplyTargetLeak(state, hidden_candidate, concealed_noise, true);
        ApplyTargetLeak(state, hidden_candidate, response_noise, false);

        const std::vector<double> privacy_map = PrivacyMap(state.target, candidates);
        const int a_eff = AlphaSupportSize(privacy_map, config.alpha);
        final_session = session;
        if (tau_priv < 0 && a_eff < config.k_threshold) {
          tau_priv = session;
          break;
        }
      }

      const std::vector<double> final_privacy_map = PrivacyMap(state.target, candidates);
      const int a_eff_final = AlphaSupportSize(final_privacy_map, config.alpha);
      const double h_priv_final = HartleyFromSupport(a_eff_final);
      const double a_norm_final =
          NormalizedAnonymity(a_eff_final, candidates.size());
      const int unlinkable_final =
          (a_eff_final >= config.k_threshold) ? 1 : 0;

      out << world.name << ","
          << hidden_candidate.name << ","
          << std::fixed << std::setprecision(6)
          << concealed_noise << ","
          << response_noise << ","
          << config.max_budget_sessions << ","
          << tau_priv << ","
          << final_session << ","
          << final_privacy_map[0] << ","
          << final_privacy_map[1] << ","
          << a_eff_final << ","
          << h_priv_final << ","
          << a_norm_final << ","
          << unlinkable_final << "\n";
    }
  }
}

void RunAblationSummary(std::ofstream &out,
                        const std::vector<World> &worlds,
                        const std::vector<Candidate> &candidates,
                        const std::vector<AblationScenario> &scenarios,
                        const Config &config) {
  for (const World &world : worlds) {
    for (const AblationScenario &scenario : scenarios) {
      WorldState state = InitialWorldState(config);
      ApplyScenarioTargetLeaks(
          state, CandidateAt(candidates, world.hidden_candidate), scenario);
      WriteSummaryRow(out, world, candidates, scenario.name, state.target,
                      scenario.apply_concealed ? scenario.concealed_noise : 0.0,
                      scenario.apply_response ? scenario.response_noise : 0.0,
                      config);
    }
  }
}

void RunAblationBudgetSweep(std::ofstream &out,
                            const std::vector<World> &worlds,
                            const std::vector<Candidate> &candidates,
                            const std::vector<AblationScenario> &scenarios,
                            const Config &config) {
  for (const World &world : worlds) {
    const Candidate &hidden_candidate = CandidateAt(candidates, world.hidden_candidate);

    for (const AblationScenario &scenario : scenarios) {
      WorldState state = InitialWorldState(config);
      int tau_priv = -1;
      int final_session = 0;

      for (int session = 1; session <= config.max_budget_sessions; ++session) {
        ApplyScenarioTargetLeaks(state, hidden_candidate, scenario);

        const std::vector<double> privacy_map = PrivacyMap(state.target, candidates);
        const int a_eff = AlphaSupportSize(privacy_map, config.alpha);
        final_session = session;
        if (tau_priv < 0 && a_eff < config.k_threshold) {
          tau_priv = session;
          break;
        }
      }

      const std::vector<double> final_privacy_map =
          PrivacyMap(state.target, candidates);
      const int a_eff_final = AlphaSupportSize(final_privacy_map, config.alpha);
      const double h_priv_final = HartleyFromSupport(a_eff_final);
      const double a_norm_final =
          NormalizedAnonymity(a_eff_final, candidates.size());
      const int unlinkable_final =
          (a_eff_final >= config.k_threshold) ? 1 : 0;

      out << world.name << ","
          << scenario.name << ","
          << hidden_candidate.name << ","
          << std::fixed << std::setprecision(6)
          << (scenario.apply_concealed ? scenario.concealed_noise : 0.0) << ","
          << (scenario.apply_response ? scenario.response_noise : 0.0) << ","
          << config.max_budget_sessions << ","
          << tau_priv << ","
          << final_session << ","
          << final_privacy_map[0] << ","
          << final_privacy_map[1] << ","
          << a_eff_final << ","
          << h_priv_final << ","
          << a_norm_final << ","
          << unlinkable_final << "\n";
    }
  }
}

}  // namespace

int main(int argc, char **argv) {
  if (argc < 6) {
    std::cerr << "usage: reduced_5gaka_privacy_experiment <trace_csv> <summary_csv> <budget_csv> <ablation_summary_csv> <ablation_budget_csv> [--alpha value] [--trace-concealed-noise value] [--trace-response-noise value] [--max-budget-sessions value] [--budget-pairs c1:r1,c2:r2,...]\n";
    return 1;
  }

  std::ofstream trace_out(argv[1]);
  std::ofstream summary_out(argv[2]);
  std::ofstream budget_out(argv[3]);
  std::ofstream ablation_summary_out(argv[4]);
  std::ofstream ablation_budget_out(argv[5]);
  if (!trace_out.is_open() || !summary_out.is_open() || !budget_out.is_open() ||
      !ablation_summary_out.is_open() || !ablation_budget_out.is_open()) {
    std::cerr << "could not open output files\n";
    return 1;
  }

  const std::vector<Candidate> candidates = {
      {"UE_A", 96, 112},
      {"UE_B", 160, 144},
  };
  const std::vector<World> worlds = {
      {"same_user", 0},
      {"different_user", 1},
  };
  Config config = {
      0.5,
      2,
      128.0,
      120.0,
      35.0,
      35.0,
      90.0,
      25.0,
      6,
      {
          {180.0, 110.0},
          {150.0, 95.0},
          {120.0, 80.0},
          {100.0, 65.0},
          {90.0, 55.0},
          {80.0, 45.0},
          {70.0, 35.0},
          {60.0, 30.0},
          {50.0, 25.0},
      },
  };

  try {
    for (int i = 6; i < argc; ++i) {
      const std::string arg(argv[i]);
      auto require_value = [&](const std::string &flag) -> std::string {
        if (i + 1 >= argc) {
          throw std::invalid_argument("missing value for " + flag);
        }
        ++i;
        return std::string(argv[i]);
      };

      if (arg == "--alpha") {
        config.alpha = std::stod(require_value(arg));
      } else if (arg == "--trace-concealed-noise") {
        config.trace_concealed_noise = std::stod(require_value(arg));
      } else if (arg == "--trace-response-noise") {
        config.trace_response_noise = std::stod(require_value(arg));
      } else if (arg == "--max-budget-sessions") {
        config.max_budget_sessions = std::stoi(require_value(arg));
      } else if (arg == "--budget-pairs") {
        config.budget_noise_pairs = ParseBudgetPairs(require_value(arg));
      } else {
        throw std::invalid_argument("unknown argument: " + arg);
      }
    }
  } catch (const std::exception &ex) {
    std::cerr << "argument error: " << ex.what() << "\n";
    return 1;
  }

  const std::vector<AblationScenario> scenarios = {
      {"public_only", false, false, 0.0, 0.0},
      {"concealed_only", true, false, config.trace_concealed_noise, 0.0},
      {"response_only", false, true, 0.0, config.trace_response_noise},
      {"both", true, true, config.trace_concealed_noise, config.trace_response_noise},
  };

  WriteTraceHeader(trace_out);
  for (const World &world : worlds) {
    RunTraceWorld(trace_out, world, candidates, config);
  }

  WriteSummaryHeader(summary_out);
  RunSummary(summary_out, worlds, candidates, config);

  WriteBudgetHeader(budget_out);
  RunBudgetSweep(budget_out, worlds, candidates, config);

  WriteSummaryHeader(ablation_summary_out);
  RunAblationSummary(ablation_summary_out, worlds, candidates, scenarios, config);

  WriteAblationBudgetHeader(ablation_budget_out);
  RunAblationBudgetSweep(ablation_budget_out, worlds, candidates, scenarios, config);

  return 0;
}
