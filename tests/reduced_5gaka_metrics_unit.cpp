#include "reduced_privacy_metrics.h"
#include "fuzzy_ops.h"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using fdy_privacy::CandidateFingerprint;

struct BeliefPair {
  fdy::FuzzyNumber concealed;
  fdy::FuzzyNumber response;
};

bool Approx(double a, double b, double tol = 1e-6) {
  return std::fabs(a - b) <= tol;
}

void Require(bool condition, const std::string &message) {
  if (!condition) {
    throw std::runtime_error(message);
  }
}

void TestNormalizeScoresZeroMax() {
  const std::vector<double> got = fdy_privacy::NormalizeScores({0.0, 0.0, 0.0});
  Require(got.size() == 3, "NormalizeScores should preserve vector length");
  Require(Approx(got[0], 0.0) && Approx(got[1], 0.0) && Approx(got[2], 0.0),
          "NormalizeScores should return all zeros when max score is zero");
}

void TestNormalizeScoresByMaximum() {
  const std::vector<double> got = fdy_privacy::NormalizeScores({2.0, 1.0, 0.5});
  Require(got.size() == 3, "NormalizeScores should preserve vector length");
  Require(Approx(got[0], 1.0), "NormalizeScores should map the max score to 1");
  Require(Approx(got[1], 0.5), "NormalizeScores should scale intermediate scores");
  Require(Approx(got[2], 0.25), "NormalizeScores should scale smaller scores");
}

void TestPrivacyMapPrefersMatchingCandidate() {
  const std::vector<CandidateFingerprint> candidates = {
      {"UE_A", 96, 112},
      {"UE_B", 160, 144},
  };

  const fdy::FuzzyNumber concealed_a(96.0, 25.0, 0, 255);
  const fdy::FuzzyNumber response_a(112.0, 25.0, 0, 255);
  const std::vector<double> map_a =
      fdy_privacy::PrivacyMap(concealed_a, response_a, candidates);
  Require(Approx(map_a[0], 1.0), "matching candidate A should normalize to 1");
  Require(map_a[1] < map_a[0],
          "non-matching candidate should receive lower support for A");

  const fdy::FuzzyNumber concealed_b(160.0, 25.0, 0, 255);
  const fdy::FuzzyNumber response_b(144.0, 25.0, 0, 255);
  const std::vector<double> map_b =
      fdy_privacy::PrivacyMap(concealed_b, response_b, candidates);
  Require(Approx(map_b[1], 1.0), "matching candidate B should normalize to 1");
  Require(map_b[0] < map_b[1],
          "non-matching candidate should receive lower support for B");
  Require(Approx(map_a[1], map_b[0]),
          "swapping the hidden candidate should mirror alternate support");
}

void TestPrivacyMapUsesConfiguredMembershipGrid() {
  const std::vector<CandidateFingerprint> candidates = {
      {"CENTER", 128, 128},
      {"OFFSET", 160, 160},
  };
  const fdy::FuzzyNumber concealed(128.0, 120.0, 0, 255);
  const fdy::FuzzyNumber response(128.0, 120.0, 0, 255);
  const std::vector<double> privacy_map =
      fdy_privacy::PrivacyMap(concealed, response, candidates);

  const int scale = std::max(1, fdy::FuzzyNumber::kMembershipLevels - 1);
  const int offset_level = concealed.MembershipLevel(160);
  const double quantized_offset =
      static_cast<double>(offset_level) / static_cast<double>(scale);
  const double expected = quantized_offset * quantized_offset;
  const double continuous =
      concealed.Membership(160) * response.Membership(160);

  Require(Approx(privacy_map[0], 1.0, 1e-12),
          "centered candidate should normalize to 1");
  Require(Approx(privacy_map[1], expected, 1e-12),
          "privacy map must multiply grid-quantized component memberships");
  if (fdy::FuzzyNumber::kMembershipLevels == 101 ||
      fdy::FuzzyNumber::kMembershipLevels == 255) {
    Require(std::fabs(privacy_map[1] - continuous) > 1e-4,
            "supported grid-path test must distinguish quantized and "
            "continuous scoring");
  }
  Require(
      offset_level ==
          static_cast<int>(
              std::floor(concealed.Membership(160) * scale + 0.5)),
      "membership level must use nearest-grid discretization");

  if (fdy::FuzzyNumber::kMembershipLevels == 101) {
    Require(offset_level == 97, "101-level canonical membership should be 97");
    Require(Approx(privacy_map[1], 0.9409, 1e-12),
            "101-level canonical score changed");
  } else if (fdy::FuzzyNumber::kMembershipLevels == 255) {
    Require(offset_level == 245, "255-level canonical membership should be 245");
    Require(Approx(privacy_map[1], 0.9303893607787216, 1e-12),
            "255-level canonical score changed");
  }
}

void TestThresholdMetricsConsistent() {
  const std::vector<double> privacy_map = {1.0, 0.781208};
  const int support_loose = fdy_privacy::AlphaSupportSize(privacy_map, 0.50);
  const int support_strict = fdy_privacy::AlphaSupportSize(privacy_map, 0.80);

  Require(support_loose == 2, "support should stay at 2 above the loose threshold");
  Require(support_strict == 1,
          "support should drop to 1 above the strict threshold");
  Require(Approx(fdy_privacy::HartleyFromSupport(support_loose), 1.0),
          "Hartley(2) should equal 1 bit");
  Require(Approx(fdy_privacy::HartleyFromSupport(support_strict), 0.0),
          "Hartley(1) should equal 0 bits");
  Require(Approx(fdy_privacy::NormalizedAnonymity(support_loose, 2), 1.0),
          "normalized anonymity should be 1 when both candidates survive");
  Require(Approx(fdy_privacy::NormalizedAnonymity(support_strict, 2), 0.0),
          "normalized anonymity should be 0 when only one candidate survives");
  Require(fdy_privacy::UnlinkableVerdict(privacy_map, 0.50, 2) == 1,
          "unlinkability should hold when both candidates survive");
  Require(fdy_privacy::UnlinkableVerdict(privacy_map, 0.80, 2) == 0,
          "unlinkability should fail when one candidate remains");
}

void TestInclusiveAlphaBoundary() {
  const double grid_score = 45.0 / 100.0;
  const std::vector<double> privacy_map = {1.0, grid_score};
  Require(fdy_privacy::AlphaSupportSize(privacy_map, 0.45) == 2,
          "alpha support must include a score exactly on the threshold");
  Require(fdy_privacy::UnlinkableVerdict(privacy_map, 0.45, 2) == 1,
          "inclusive alpha boundary should preserve the two-candidate verdict");
  Require(
      fdy_privacy::AlphaSupportSize(
          privacy_map, std::nextafter(0.45, 1.0)) == 1,
      "support should contract immediately above the exact grid boundary");
}

void TestEmptySupportHartleyConvention() {
  const std::vector<double> privacy_map = {0.0, 0.0};
  const int support = fdy_privacy::AlphaSupportSize(privacy_map, 0.50);
  const double h_priv = fdy_privacy::HartleyFromSupport(support);

  Require(support == 0, "all-zero privacy map should have empty alpha support");
  Require(std::isinf(h_priv) && h_priv < 0.0,
          "empty support should map to negative-infinity Hartley value");
  Require(Approx(fdy_privacy::NormalizedAnonymity(support, 2), 0.0),
          "normalized anonymity should stay at 0 for empty support");
  Require(fdy_privacy::UnlinkableVerdict(privacy_map, 0.50, 2) == 0,
          "empty support must be linkable under the threshold verdict");
}

void TestAlternateCandidateSupport() {
  const std::vector<double> privacy_map = {1.0, 0.350448};
  Require(Approx(fdy_privacy::AlternateCandidateSupport(privacy_map), 0.350448),
          "alternate-candidate support should pick the non-max score");
}

void TestThreeCandidateMetrics() {
  const std::vector<double> privacy_map = {1.0, 0.80, 0.60};
  const int support = fdy_privacy::AlphaSupportSize(privacy_map, 0.50);
  const int stricter_support = fdy_privacy::AlphaSupportSize(privacy_map, 0.75);

  Require(support == 3, "all three candidates should survive at alpha 0.50");
  Require(stricter_support == 2,
          "only two candidates should survive at alpha 0.75");
  Require(Approx(fdy_privacy::HartleyFromSupport(support), std::log2(3.0)),
          "Hartley should generalize correctly beyond the two-candidate case");
  Require(Approx(fdy_privacy::NormalizedAnonymity(support, 3), 1.0),
          "normalized anonymity should be 1 when the full domain survives");
  Require(fdy_privacy::NormalizedAnonymity(stricter_support, 3) < 1.0,
          "normalized anonymity should fall below 1 when support contracts");
}

void TestAlphaSupportMonotonicity() {
  const std::vector<double> privacy_map = {1.0, 0.78, 0.44};
  const std::vector<double> alphas = {0.35, 0.45, 0.50, 0.80};
  int previous = static_cast<int>(privacy_map.size());
  for (double alpha : alphas) {
    const int support = fdy_privacy::AlphaSupportSize(privacy_map, alpha);
    Require(support <= previous,
            "alpha-cut support should be non-increasing as alpha grows");
    previous = support;
  }
}

void TestLeakStepIsolation() {
  BeliefPair state{
      fdy::FuzzyNumber(128.0, 120.0, 0, 255),
      fdy::FuzzyNumber(128.0, 120.0, 0, 255),
  };

  const double response_mean_before = state.response.mean();
  const double response_sigma_before = state.response.sigma();
  state.concealed =
      fdy::LeakInformation(state.concealed, 96.0, 90.0).updated_key;
  Require(!Approx(state.concealed.mean(), 128.0) || !Approx(state.concealed.sigma(), 120.0),
          "concealed leak should update concealed belief");
  Require(Approx(state.response.mean(), response_mean_before) &&
              Approx(state.response.sigma(), response_sigma_before),
          "concealed leak should leave response belief unchanged");

  const double concealed_mean_after = state.concealed.mean();
  const double concealed_sigma_after = state.concealed.sigma();
  state.response =
      fdy::LeakInformation(state.response, 112.0, 25.0).updated_key;
  Require(!Approx(state.response.mean(), response_mean_before) ||
              !Approx(state.response.sigma(), response_sigma_before),
          "response leak should update response belief");
  Require(Approx(state.concealed.mean(), concealed_mean_after) &&
              Approx(state.concealed.sigma(), concealed_sigma_after),
          "response leak should leave concealed belief unchanged");
}

void TestPublicStepIsPrivacyNoOp() {
  const std::vector<CandidateFingerprint> candidates = {
      {"UE_A", 96, 112},
      {"UE_B", 160, 144},
  };
  const BeliefPair target{
      fdy::FuzzyNumber(128.0, 120.0, 0, 255),
      fdy::FuzzyNumber(128.0, 120.0, 0, 255),
  };

  const std::vector<double> before =
      fdy_privacy::PrivacyMap(target.concealed, target.response, candidates);
  const std::vector<double> after =
      fdy_privacy::PrivacyMap(target.concealed, target.response, candidates);

  Require(before.size() == after.size(), "privacy map size should be stable");
  for (std::size_t idx = 0; idx < before.size(); ++idx) {
    Require(Approx(before[idx], after[idx]),
            "public/no-op step should not change privacy support");
  }
}

void TestRepeatedLeakageMonotonicity() {
  const std::vector<CandidateFingerprint> candidates = {
      {"UE_A", 96, 112},
      {"UE_B", 160, 144},
  };

  fdy::FuzzyNumber concealed(128.0, 120.0, 0, 255);
  const fdy::FuzzyNumber response(128.0, 120.0, 0, 255);
  double previous_alt = 1.0;

  for (int step = 0; step < 4; ++step) {
    concealed = fdy::LeakInformation(concealed, 96.0, 90.0).updated_key;
    const std::vector<double> privacy_map =
        fdy_privacy::PrivacyMap(concealed, response, candidates);
    const double current_alt = fdy_privacy::AlternateCandidateSupport(privacy_map);
    Require(current_alt <= previous_alt + 1e-6,
            "repeated identical leakage should not increase alternate support");
    previous_alt = current_alt;
  }
}

}  // namespace

int main() {
  int passed = 0;
  const std::vector<std::pair<std::string, void (*)()>> tests = {
      {"NormalizeScoresZeroMax", &TestNormalizeScoresZeroMax},
      {"NormalizeScoresByMaximum", &TestNormalizeScoresByMaximum},
      {"PrivacyMapPrefersMatchingCandidate", &TestPrivacyMapPrefersMatchingCandidate},
      {"PrivacyMapUsesConfiguredMembershipGrid",
       &TestPrivacyMapUsesConfiguredMembershipGrid},
      {"ThresholdMetricsConsistent", &TestThresholdMetricsConsistent},
      {"InclusiveAlphaBoundary", &TestInclusiveAlphaBoundary},
      {"EmptySupportHartleyConvention", &TestEmptySupportHartleyConvention},
      {"AlternateCandidateSupport", &TestAlternateCandidateSupport},
      {"ThreeCandidateMetrics", &TestThreeCandidateMetrics},
      {"AlphaSupportMonotonicity", &TestAlphaSupportMonotonicity},
      {"LeakStepIsolation", &TestLeakStepIsolation},
      {"PublicStepIsPrivacyNoOp", &TestPublicStepIsPrivacyNoOp},
      {"RepeatedLeakageMonotonicity", &TestRepeatedLeakageMonotonicity},
  };

  for (const auto &test : tests) {
    try {
      test.second();
      ++passed;
      std::cout << "[PASS] " << test.first << "\n";
    } catch (const std::exception &ex) {
      std::cerr << "[FAIL] " << test.first << ": " << ex.what() << "\n";
      return 1;
    }
  }

  std::cout << "passed=" << passed << "\n";
  return 0;
}
