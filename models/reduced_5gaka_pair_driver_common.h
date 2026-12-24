#ifndef FDY_PRIVACY_REDUCED_5GAKA_PAIR_DRIVER_COMMON_H
#define FDY_PRIVACY_REDUCED_5GAKA_PAIR_DRIVER_COMMON_H

#include "fuzzy_ops.h"
#include "reduced_privacy_metrics.h"

#include <vector>

extern "C" void LeakInformation(const mu_1_Real4_2& mu_cur_mean,
                                const mu_1_Real4_2& mu_cur_sigma,
                                const mu_1_Real4_2& mu_observed,
                                const mu_1_Real4_2& mu_noise,
                                mu_1_Real4_2& mu_out_mean,
                                mu_1_Real4_2& mu_out_sigma,
                                mu_0_boolean& mu_one_bit_leak) {
  const fdy::FuzzyNumber current_key(static_cast<double>(mu_cur_mean),
                                     static_cast<double>(mu_cur_sigma),
                                     0,
                                     255);

  const fdy::LeakResult result =
      fdy::LeakInformation(current_key,
                           static_cast<double>(mu_observed),
                           static_cast<double>(mu_noise));

  mu_out_mean = result.updated_key.mean();
  mu_out_sigma = result.updated_key.sigma();
  mu_one_bit_leak = result.one_bit_leak ? 1 : 0;
}

extern "C" void UpdatePrivacyScores(const mu_1_Real4_2& mu_concealed_mean,
                                    const mu_1_Real4_2& mu_concealed_sigma,
                                    const mu_1_Real4_2& mu_response_mean,
                                    const mu_1_Real4_2& mu_response_sigma,
                                    const mu_1_Real4_2& mu_uea_concealed,
                                    const mu_1_Real4_2& mu_uea_response,
                                    const mu_1_Real4_2& mu_ueb_concealed,
                                    const mu_1_Real4_2& mu_ueb_response,
                                    mu_1_Real4_2& mu_out_ue_a,
                                    mu_1_Real4_2& mu_out_ue_b,
                                    mu_1_SupportSize& mu_out_a_eff,
                                    mu_0_boolean& mu_out_unlinkable) {
  // Reduced two-user Murphi verdict:
  //   alpha = 0.5
  //   A_eff = 1[mu(UE_A) >= alpha] + 1[mu(UE_B) >= alpha]
  //   Phi_unlink^(alpha,2) = (A_eff >= 2)
  // Hartley and normalized anonymity are recovered from A_eff outside Murphi
  // because |X_priv| = 2 in the current model.
  const double alpha = 0.5;
  const fdy::FuzzyNumber concealed(
      static_cast<double>(mu_concealed_mean),
      static_cast<double>(mu_concealed_sigma),
      0,
      255);
  const fdy::FuzzyNumber response(
      static_cast<double>(mu_response_mean),
      static_cast<double>(mu_response_sigma),
      0,
      255);
  const std::vector<fdy_privacy::CandidateFingerprint> candidates = {
      {"UE_A",
       static_cast<int>(static_cast<double>(mu_uea_concealed)),
       static_cast<int>(static_cast<double>(mu_uea_response))},
      {"UE_B",
       static_cast<int>(static_cast<double>(mu_ueb_concealed)),
       static_cast<int>(static_cast<double>(mu_ueb_response))},
  };
  const std::vector<double> privacy_map =
      fdy_privacy::PrivacyMap(concealed, response, candidates);

  if (privacy_map.size() != 2) {
    mu_out_ue_a = 0.0;
    mu_out_ue_b = 0.0;
    mu_out_a_eff = 0;
    mu_out_unlinkable = 0;
    return;
  }

  const double norm_a = privacy_map[0];
  const double norm_b = privacy_map[1];

  mu_out_ue_a = norm_a;
  mu_out_ue_b = norm_b;

  const int support = fdy_privacy::AlphaSupportSize(privacy_map, alpha);
  mu_out_a_eff = support;
  mu_out_unlinkable = (support >= 2) ? 1 : 0;
}

#endif
