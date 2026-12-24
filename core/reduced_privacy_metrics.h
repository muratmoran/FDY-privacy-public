#ifndef FDY_PRIVACY_REDUCED_PRIVACY_METRICS_H
#define FDY_PRIVACY_REDUCED_PRIVACY_METRICS_H

#include "fuzzy_number.h"

#include <cstddef>
#include <string>
#include <vector>

namespace fdy_privacy {

struct CandidateFingerprint {
  std::string name;
  int concealed_fp;
  int response_fp;
};

std::vector<double> NormalizeScores(const std::vector<double> &raw_scores);

std::vector<double> PrivacyMap(
    const fdy::FuzzyNumber &concealed_belief,
    const fdy::FuzzyNumber &response_belief,
    const std::vector<CandidateFingerprint> &candidates);

int AlphaSupportSize(const std::vector<double> &privacy_map, double alpha);
double HartleyFromSupport(int support);
double NormalizedAnonymity(int support, std::size_t domain_size);
int UnlinkableVerdict(const std::vector<double> &privacy_map,
                      double alpha,
                      int k_threshold);
double AlternateCandidateSupport(const std::vector<double> &privacy_map);

}  // namespace fdy_privacy

#endif  // FDY_PRIVACY_REDUCED_PRIVACY_METRICS_H
