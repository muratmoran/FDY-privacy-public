# core

This directory contains reusable implementation components:

- `reduced_privacy_metrics.*` provides the privacy-map lift and threshold
  metrics shared by the standalone and paired reduced 5G-AKA models.

For membership-grid size \(L\), each Gaussian component is first projected with
nearest-grid discretisation,
`D_L(u) = floor((L-1)u + 0.5)/(L-1)`. Component values are multiplied and the
resulting candidate scores are max-normalised. The product and final ratio are
derived doubles; they are not projected to the grid again.
