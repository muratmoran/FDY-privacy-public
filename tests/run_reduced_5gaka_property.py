#!/usr/bin/env python3
from __future__ import annotations

import math
import random


SEED = 1729
TRIALS = 2000


def normalize_scores(raw: list[float]) -> list[float]:
    max_score = max(raw) if raw else 0.0
    if max_score <= 0.0:
        return [0.0 for _ in raw]
    return [value / max_score for value in raw]


def alpha_support_size(privacy_map: list[float], alpha: float) -> int:
    return sum(1 for value in privacy_map if value >= alpha)


def hartley_from_support(support: int) -> float:
    return math.log2(support) if support > 0 else float("-inf")


def normalized_anonymity(support: int, domain_size: int) -> float:
    if support <= 0 or domain_size <= 1:
        return 0.0
    return hartley_from_support(support) / math.log2(domain_size)


def gaussian_membership(x: float, mean: float, sigma: float) -> float:
    d = x - mean
    return math.exp(-(d * d) / (2.0 * sigma * sigma))


def quantize_membership(value: float, levels: int) -> float:
    require(levels >= 2, "membership levels must be at least 2")
    scale = levels - 1
    level = math.floor(value * scale + 0.5)
    level = min(scale, max(0, level))
    return level / scale


def privacy_map_from_beliefs(
    concealed_mean: float,
    concealed_sigma: float,
    response_mean: float,
    response_sigma: float,
    candidates: list[tuple[float, float]],
    levels: int,
) -> list[float]:
    raw = []
    for concealed_fp, response_fp in candidates:
        raw.append(
            quantize_membership(
                gaussian_membership(concealed_fp, concealed_mean, concealed_sigma),
                levels,
            )
            * quantize_membership(
                gaussian_membership(response_fp, response_mean, response_sigma),
                levels,
            )
        )
    return normalize_scores(raw)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def main() -> None:
    rng = random.Random(SEED)

    for levels in (101, 255):
        scale = levels - 1
        for _ in range(TRIALS):
            raw_mu = rng.random()
            quantized_mu = quantize_membership(raw_mu, levels)
            require(0.0 <= quantized_mu <= 1.0, "quantized membership left [0,1]")
            require(
                abs(quantized_mu * scale - round(quantized_mu * scale)) <= 1e-12,
                "quantized membership is not on the configured grid",
            )
            require(
                abs(quantized_mu - raw_mu) <= 0.5 / scale + 1e-15,
                "nearest-grid membership exceeded half-step error",
            )

    for _ in range(TRIALS):
        size = rng.randint(2, 6)
        raw = [rng.random() * 5.0 for _ in range(size)]
        norm = normalize_scores(raw)

        require(len(norm) == len(raw), "normalized vector changed length")
        if max(raw) <= 0.0:
            require(all(value == 0.0 for value in norm), "zero-max normalization failed")
        else:
            require(abs(max(norm) - 1.0) <= 1e-9, "normalized max must be 1")
            for i in range(size):
                require(norm[i] >= 0.0, "normalized values must stay non-negative")
                for j in range(size):
                    if raw[i] < raw[j] - 1e-12:
                        require(
                            norm[i] < norm[j] + 1e-12,
                            "normalization must preserve ordering",
                        )

        alphas = sorted(rng.uniform(0.0, 1.0) for _ in range(6))
        supports = [alpha_support_size(norm, alpha) for alpha in alphas]
        require(
            all(a >= b for a, b in zip(supports, supports[1:])),
            "alpha support must be monotone in alpha",
        )
        for support in supports:
            h_priv = hartley_from_support(support)
            a_norm = normalized_anonymity(support, len(norm))
            if support == 0:
                require(math.isinf(h_priv) and h_priv < 0.0, "empty support must map to -inf")
                require(a_norm == 0.0, "empty support must normalize to zero anonymity")
            else:
                require(h_priv >= 0.0, "non-empty support must have non-negative Hartley value")
                require(0.0 <= a_norm <= 1.0, "normalized anonymity must stay within [0,1]")

    # Randomized Gaussian-style privacy maps over larger candidate domains.
    for _ in range(TRIALS):
        size = rng.randint(3, 6)
        concealed_fps = sorted(rng.sample(range(32, 224), size))
        response_fps = sorted(rng.sample(range(32, 224), size))
        candidates = list(zip(concealed_fps, response_fps))

        hidden = rng.randrange(size)
        concealed_mean = float(concealed_fps[hidden])
        response_mean = float(response_fps[hidden])
        concealed_sigma = rng.uniform(20.0, 120.0)
        response_sigma = rng.uniform(20.0, 120.0)

        for levels in (101, 255):
            privacy_map = privacy_map_from_beliefs(
                concealed_mean,
                concealed_sigma,
                response_mean,
                response_sigma,
                candidates,
                levels,
            )
            require(len(privacy_map) == size, "privacy-map length mismatch")
            require(
                abs(max(privacy_map) - 1.0) <= 1e-9,
                "privacy map must normalize to max 1",
            )
            require(
                privacy_map[hidden] == max(privacy_map),
                "hidden candidate should remain a maximizer under centered beliefs",
            )

            alphas = [0.25, 0.35, 0.50, 0.65, 0.80]
            supports = [alpha_support_size(privacy_map, alpha) for alpha in alphas]
            require(
                all(a >= b for a, b in zip(supports, supports[1:])),
                "Gaussian-style privacy support must be monotone in alpha",
            )

    canonical_candidates = [(128.0, 128.0), (160.0, 160.0)]
    canonical_101 = privacy_map_from_beliefs(
        128.0, 120.0, 128.0, 120.0, canonical_candidates, 101
    )
    canonical_255 = privacy_map_from_beliefs(
        128.0, 120.0, 128.0, 120.0, canonical_candidates, 255
    )
    require(
        abs(canonical_101[1] - 0.9409) <= 1e-12,
        "101-level canonical grid witness changed",
    )
    require(
        abs(canonical_255[1] - 0.9303893607787216) <= 1e-12,
        "255-level canonical grid witness changed",
    )
    require(
        abs(canonical_101[1] - canonical_255[1]) > 0.01,
        "canonical witness must distinguish the two membership grids",
    )

    print(f"property_trials={TRIALS * 5}")
    print("property_status=pass")


if __name__ == "__main__":
    main()
