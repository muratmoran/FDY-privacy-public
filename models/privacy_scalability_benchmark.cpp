#include "fuzzy_ops.h"
#include "reduced_privacy_metrics.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;
using Candidate = fdy_privacy::CandidateFingerprint;

struct Arguments {
  int candidate_count = 2;
  int session_horizon = 1;
  int trials = 5;
  double min_sample_ms = 50.0;
};

int ParsePositiveInt(const std::string &text, const std::string &flag) {
  const int value = std::stoi(text);
  if (value <= 0) {
    throw std::invalid_argument(flag + " must be positive");
  }
  return value;
}

double ParsePositiveDouble(const std::string &text, const std::string &flag) {
  const double value = std::stod(text);
  if (!(value > 0.0) || !std::isfinite(value)) {
    throw std::invalid_argument(flag + " must be finite and positive");
  }
  return value;
}

Arguments ParseArguments(int argc, char **argv) {
  Arguments args;
  for (int index = 1; index < argc; ++index) {
    const std::string flag(argv[index]);
    auto require_value = [&]() -> std::string {
      if (index + 1 >= argc) {
        throw std::invalid_argument("missing value for " + flag);
      }
      ++index;
      return std::string(argv[index]);
    };

    if (flag == "--candidates") {
      args.candidate_count = ParsePositiveInt(require_value(), flag);
    } else if (flag == "--sessions") {
      args.session_horizon = ParsePositiveInt(require_value(), flag);
    } else if (flag == "--trials") {
      args.trials = ParsePositiveInt(require_value(), flag);
    } else if (flag == "--min-sample-ms") {
      args.min_sample_ms = ParsePositiveDouble(require_value(), flag);
    } else {
      throw std::invalid_argument("unknown argument: " + flag);
    }
  }
  return args;
}

std::vector<Candidate> MakeCandidates(int count) {
  if (count > 65536) {
    throw std::invalid_argument(
        "candidate count exceeds the 256 x 256 fingerprint domain");
  }

  std::vector<Candidate> candidates;
  candidates.reserve(static_cast<std::size_t>(count));
  for (int index = 0; index < count; ++index) {
    candidates.push_back(
        {"candidate_" + std::to_string(index), index % 256, index / 256});
  }
  return candidates;
}

double RunWorkload(const std::vector<Candidate> &candidates,
                   int session_horizon) {
  fdy::FuzzyNumber concealed(128.0, 120.0, 0, 255);
  fdy::FuzzyNumber response(128.0, 120.0, 0, 255);
  double checksum = 0.0;

  for (int session = 0; session < session_horizon; ++session) {
    const Candidate &observed =
        candidates[static_cast<std::size_t>(session) % candidates.size()];
    const double concealed_noise = 180.0 + static_cast<double>(session % 5) * 7.0;
    const double response_noise = 140.0 + static_cast<double>(session % 7) * 5.0;

    concealed =
        fdy::LeakInformation(concealed,
                             static_cast<double>(observed.concealed_fp),
                             concealed_noise)
            .updated_key;
    response =
        fdy::LeakInformation(response,
                             static_cast<double>(observed.response_fp),
                             response_noise)
            .updated_key;

    const std::vector<double> privacy_map =
        fdy_privacy::PrivacyMap(concealed, response, candidates);
    const int support = fdy_privacy::AlphaSupportSize(privacy_map, 0.5);
    const std::size_t probe =
        static_cast<std::size_t>(session) % privacy_map.size();
    checksum += privacy_map[probe] + static_cast<double>(support);
  }
  return checksum;
}

double ElapsedSeconds(Clock::time_point start, Clock::time_point end) {
  return std::chrono::duration<double>(end - start).count();
}

std::uint64_t CalibrateIterations(const std::vector<Candidate> &candidates,
                                  const Arguments &args,
                                  double &checksum) {
  const double target_seconds = args.min_sample_ms / 1000.0;
  std::uint64_t iterations = 1;

  while (true) {
    const auto start = Clock::now();
    double local_checksum = 0.0;
    for (std::uint64_t iteration = 0; iteration < iterations; ++iteration) {
      local_checksum += RunWorkload(candidates, args.session_horizon);
    }
    const double elapsed = ElapsedSeconds(start, Clock::now());
    checksum += local_checksum;
    if (elapsed >= target_seconds || iterations >= (std::uint64_t{1} << 40)) {
      return iterations;
    }

    const double safe_elapsed = std::max(elapsed, 1.0e-9);
    const double estimated =
        std::ceil(static_cast<double>(iterations) * target_seconds /
                  safe_elapsed * 1.10);
    const std::uint64_t next =
        std::max(iterations * 2,
                 static_cast<std::uint64_t>(std::max(estimated, 1.0)));
    iterations = next;
  }
}

double Median(std::vector<double> values) {
  std::sort(values.begin(), values.end());
  const std::size_t middle = values.size() / 2;
  if (values.size() % 2 == 1) {
    return values[middle];
  }
  return 0.5 * (values[middle - 1] + values[middle]);
}

}  // namespace

int main(int argc, char **argv) {
  try {
    const Arguments args = ParseArguments(argc, argv);
    const std::vector<Candidate> candidates =
        MakeCandidates(args.candidate_count);

    double checksum = RunWorkload(candidates, args.session_horizon);
    const std::uint64_t iterations =
        CalibrateIterations(candidates, args, checksum);

    std::vector<double> seconds_per_run;
    seconds_per_run.reserve(static_cast<std::size_t>(args.trials));
    for (int trial = 0; trial < args.trials; ++trial) {
      const auto start = Clock::now();
      double local_checksum = 0.0;
      for (std::uint64_t iteration = 0; iteration < iterations; ++iteration) {
        local_checksum += RunWorkload(candidates, args.session_horizon);
      }
      const double elapsed = ElapsedSeconds(start, Clock::now());
      checksum += local_checksum;
      seconds_per_run.push_back(elapsed / static_cast<double>(iterations));
    }

    const double median_run_s = Median(seconds_per_run);
    const auto minmax =
        std::minmax_element(seconds_per_run.begin(), seconds_per_run.end());
    const double median_session_s =
        median_run_s / static_cast<double>(args.session_horizon);

    std::cout << std::setprecision(17)
              << "membership_levels="
              << fdy::FuzzyNumber::kMembershipLevels << "\n"
              << "sigma_decimals=" << FDY_SIGMA_DECIMALS << "\n"
              << "candidate_count=" << args.candidate_count << "\n"
              << "session_horizon=" << args.session_horizon << "\n"
              << "trials=" << args.trials << "\n"
              << "iterations_per_trial=" << iterations << "\n"
              << "median_run_s=" << median_run_s << "\n"
              << "min_run_s=" << *minmax.first << "\n"
              << "max_run_s=" << *minmax.second << "\n"
              << "median_session_s=" << median_session_s << "\n"
              << "checksum=" << checksum << "\n";
    return 0;
  } catch (const std::exception &error) {
    std::cerr << "benchmark error: " << error.what() << "\n";
    return 1;
  }
}
