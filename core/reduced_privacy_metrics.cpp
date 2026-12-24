#include "reduced_privacy_metrics.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace fdy_privacy {

std::vector<double> NormalizeScores(const std::vector<double> &raw_scores) {
  double max_score = 0.0;
  for (double score : raw_scores) {
    if (score > max_score) {
      max_score = score;
    }
  }

  if (max_score <= 0.0) {
    return std::vector<double>(raw_scores.size(), 0.0);
  }

  std::vector<double> normalized;
  normalized.reserve(raw_scores.size());
  for (double score : raw_scores) {
    normalized.push_back(score / max_score);
  }
  return normalized;
}

std::vector<double> PrivacyMap(
    const fdy::FuzzyNumber &concealed_belief,
    const fdy::FuzzyNumber &response_belief,
    const std::vector<CandidateFingerprint> &candidates) {
  std::vector<double> raw_scores;
  raw_scores.reserve(candidates.size());
  const double membership_scale = static_cast<double>(
      std::max(1, fdy::FuzzyNumber::kMembershipLevels - 1));

  for (const CandidateFingerprint &candidate : candidates) {
    const double concealed_mu =
        static_cast<double>(
            concealed_belief.MembershipLevel(candidate.concealed_fp)) /
        membership_scale;
    const double response_mu =
        static_cast<double>(
            response_belief.MembershipLevel(candidate.response_fp)) /
        membership_scale;
    raw_scores.push_back(concealed_mu * response_mu);
  }

  return NormalizeScores(raw_scores);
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
  return (support > 0)
             ? (std::log(static_cast<double>(support)) / std::log(2.0))
             : -std::numeric_limits<double>::infinity();
}

double NormalizedAnonymity(int support, std::size_t domain_size) {
  if (support <= 0 || domain_size <= 1) {
    return 0.0;
  }
  const double denom = std::log(static_cast<double>(domain_size)) / std::log(2.0);
  return (denom > 0.0) ? (HartleyFromSupport(support) / denom) : 0.0;
}

int UnlinkableVerdict(const std::vector<double> &privacy_map,
                      double alpha,
                      int k_threshold) {
  return AlphaSupportSize(privacy_map, alpha) >= k_threshold ? 1 : 0;
}

double AlternateCandidateSupport(const std::vector<double> &privacy_map) {
  if (privacy_map.empty()) {
    return 0.0;
  }
  return *std::min_element(privacy_map.begin(), privacy_map.end());
}

}  // namespace fdy_privacy
