# FDY-privacy Theorem Set

## 1. Core Direction

The primary theorem lane for V1 is built around:

- `alpha`-cut anonymity support
- `Hartley non-specificity`
- bounded paired execution

The longer-term lane toward graded observational equivalence is secondary and should not drive the initial theorem set.

## 2. Global Assumptions

Unless stated otherwise, assume:

- the protocol model is bounded
- the single-world state space `Q` is finite
- the paired state space is drawn from `Q x Q`
- the hidden target domain `X_priv` is finite
- the discretization grid `G` is finite
- `D : [0,1] -> G` is monotone, with `D(0)=0` and `D(1)=1`
- the single-world leakage semantics is the inherited `FDY` semantics
- the paired synchronization discipline is finite and attacker-visible
- the privacy map `mu_priv^q` is well-defined for every reachable single-world state

## 3. Definitions to Freeze

The following definitions should be fixed before any proof polishing.

### Definition D1: Graded Privacy Map

For each reachable state `q`, the attacker induces:

- `mu_priv^q : X_priv -> [0,1]`

### Definition D2: Alpha-Cut Anonymity Support

For threshold `alpha`:

- `Supp_priv^alpha(q) = { x in X_priv | mu_priv^q(x) >= alpha }`

### Definition D3: Hartley Privacy Measure

- `H_priv^alpha(q) = log2 |Supp_priv^alpha(q)|`

### Definition D4: Graded Anonymity Measure and Predicate

- `A_eff^alpha(q) := |Supp_priv^alpha(q)|`
- `A_norm^alpha(q) := H_priv^alpha(q) / log2 |X_priv|` when `|X_priv| > 1`
- `Phi_anon^(alpha,m)(q) := A_eff^alpha(q) >= m` for an anonymity threshold `m`

### Definition D5: Graded Unlinkability Invariant

For threshold `k`:

- `Phi_unlink^(alpha,k)(q) := |Supp_priv^alpha(q)| >= k`

For threshold `h_min`:

- `Phi_unlink^(alpha,h_min)(q) := H_priv^alpha(q) >= h_min`

In the reduced two-user case, `Phi_unlink^(alpha,2)(q)` is exactly `Phi_anon^(alpha,2)(q)`.

### Definition D6: Leakage Tolerance Threshold

Along a run `q0 -> q1 -> ...`, define:

- `tau_priv := min { t | not Phi_unlink(q_t) }`

when such an index exists.

### Definition D7: Paired Privacy Invariant

For paired states `(q0,q1)`:

- `Phi_pair(q0,q1) := Phi_unlink(q0) and Phi_unlink(q1)`

### Definition D8: Optional Diagnostic Linkage Degree

For two privacy maps over the same target domain:

- `degLink(mu0, mu1) := sup_x T_link(mu0(x), mu1(x))`

This is a secondary analysis metric.
It is not the primary V1 privacy verdict.

## 4. Primary Theorem Set

### Theorem T1: Crisp Compatibility at Binary Endpoints

Assume:

- all relevant graded values are Boolean
- `mu_priv^q(x) in {0,1}` for all reachable states and candidates
- `alpha = 1`

Then the graded unlinkability invariant reduces to the corresponding binary anonymity-set property.

Meaning:

- the graded semantics is compatible with the classical crisp endpoint

Proof idea:

- direct collapse of the `alpha`-cut support to Boolean candidate membership

### Theorem T2: Monotonicity of Privacy Support Under Cumulative Leakage

Assume:

- along the run, the privacy-relevant `FDY` state components evolve coordinatewise non-increasingly under the inherited leakage semantics
- `Lift_priv` is coordinatewise monotone in those components

Then along any single-world run, the attacker-plausible anonymity support is non-increasing:

- `Supp_priv^alpha(q_{t+1}) subseteq Supp_priv^alpha(q_t)`

Consequently:

- `H_priv^alpha(q_{t+1}) <= H_priv^alpha(q_t)`

Meaning:

- cumulative leakage can only preserve or reduce anonymity

Proof idea:

- use the inherited pointwise monotonicity on privacy-relevant state components and then lift it through `Lift_priv`

### Corollary T2b: Monotonicity of Graded Anonymity

Under the assumptions of `T2`:

- `A_eff^alpha(q_{t+1}) <= A_eff^alpha(q_t)`
- `A_norm^alpha(q_{t+1}) <= A_norm^alpha(q_t)`

Meaning:

- cumulative leakage can only preserve or decrease graded anonymity

### Proposition T2a: Leakage-Quality Monotonicity

Assume two leakage profiles `lambda` and `lambda'` affect the same privacy-relevant target class, and `lambda'` is pointwise sharper than `lambda` in the sense that for the same pre-update state and every candidate `x`,

- `mu_priv^(q,lambda')(x) <= mu_priv^(q,lambda)(x)`

Then the post-update anonymity support under `lambda'` is no larger than the post-update support under `lambda`.

Meaning:

- higher-quality leakage can only preserve or worsen privacy

Proof idea:

- compare the two updates through pointwise support contraction before applying the same `alpha`-cut

### Proposition T2c: Existence of a Privacy Budget

If a run eventually violates `Phi_unlink`, then `tau_priv` is well-defined and identifies the earliest privacy-budget crossing point.

Meaning:

- the model supports a formally defined leakage-tolerance threshold

### Theorem T3: Termination of Paired Discretized Execution

Under the finite-state assumptions of the single-world model -- finite bounded control, finite attacker-visible message and storage bounds, finite event and leakage vocabulary, finite hidden target domain, finitely many stored graded coordinates, and finite discretization grid -- visited-set exhaustive exploration of the paired execution model terminates in finite time.

Meaning:

- the privacy checker is boundedly exhaustive

Proof idea:

- the paired state space is a finite subset of `Q x Q`

### Lemma T3a: Support Inclusion from the `alpha`-Cut Knowledge Preorder

Fix `alpha` and use the knowledge preorder and admissible privacy-lift conditions already defined in Section 4.2.

Assume:

- `Lift_priv` is admissible for `alpha`
- `q^gr <=_alpha q^crisp`

Then:

- `Supp_priv^alpha(q^gr) subseteq Supp_priv,crisp^alpha(q^crisp)`

Meaning:

- the support-inclusion premise used by privacy soundness can be derived from an inherited `FDY` projection relation plus a monotone privacy lift

### Proposition T3b: Reduced 5G-AKA Lift Monotonicity

For the implemented reduced `5G-AKA` extractor, define candidate raw scores by

- `s_q(x) = C_q(c_x) * R_q(r_x)`

and normalize by the maximum score over `X_priv`.

If:

- the hidden subscriber remains a maximizing candidate
- the hidden candidate's raw score does not decrease
- every non-hidden candidate's raw score does not increase

then the normalized privacy lift is pointwise monotone on the non-hidden candidates, while the hidden candidate remains at score `1`.

Meaning:

- the actual reduced extractor used by the prototype and Murphi model respects the intended privacy-refinement direction on the case-study preorder

### Theorem T4: Bounded Projection / Privacy Soundness

Let the graded system be projected through the inherited single-world `FDY` cut mechanism together with the chosen privacy threshold. Assume there is a simulation relation `R` between projected crisp paired states and graded paired states such that:

- every crisp initial paired state has an `R`-related graded initial paired state
- every crisp paired step from an `R`-related pair has a matching graded paired step over the same synchronization class, and the successors are again `R`-related
- for every `R`-related pair, the graded privacy support in each world is contained in the projected crisp privacy support for that world

The third premise can be discharged by `Lemma T3a`.

For the reduced `5G-AKA` encoding used in this paper, it is discharged concretely by the case-study corollary below.

If the graded paired model is safe under `Phi_pair`, then the corresponding projected crisp paired model has no reachable violating witness at that threshold.

Meaning:

- the graded safety result soundly implies safety of the thresholded crisp abstraction

Proof idea:

- use `R` to lift every reachable projected crisp paired state to a reachable graded paired state, then use support inclusion to transfer any crisp violation to a graded violation by contradiction

### Proposition T5: Reduct Preservation for Privacy Invariants

Suppose the encoded privacy invariant depends only on a reduct-preserving subset of state attributes in the same sense used by `FDY`.

Then pruning the redundant attributes preserves the truth of the encoded privacy invariant class.

Meaning:

- reduct-based state reduction remains usable if the privacy encoding respects the same dependency conditions

Proof idea:

- adapt the existing conditional reduct-preservation argument from `FDY`

### Theorem T6: Separation by Cumulative Leakage

There exists:

- a bounded protocol model `P`
- a privacy target domain `X_priv`
- a challenge pair of hidden assignments
- thresholds `alpha` and `k` or `h_min`
- a leakage configuration `lambda`

such that:

- the crisp bounded abstraction remains unlinkable
- the graded bounded model becomes linkable under cumulative leakage

Meaning:

- cumulative leakage creates a privacy break invisible to the binary abstraction

Proof idea:

- existential witness theorem backed by an executed counterexample

Recommended presentation:

- state and prove this theorem after the case-study witness tables

## 5. Recommended Case-Study Theorem

### Theorem T7: Reduced 5G-AKA Separation

Instantiate Theorem `T6` on the reduced `5G-AKA` privacy model fixed in the repo.

Target statement:

- the reduced crisp `5G-AKA` abstraction preserves unlinkability
- the graded leaky abstraction collapses the subscriber anonymity support below the chosen threshold

This should be the headline case-study theorem for the paper.

### Corollary T7a: Reduced 5G-AKA Discharges the Soundness Support Premise

In the reduced `5G-AKA` public-only projected model, the designated target leakage sites are absent and the aligned public schedule does not distinguish `UE_A` from `UE_B`.

Therefore:

- `Supp_priv,crisp^alpha(q^crisp) = {UE_A, UE_B}`

for every aligned projected crisp state, and hence

- `Supp_priv^alpha(q^gr) subseteq Supp_priv,crisp^alpha(q^crisp)`

for every related graded state.

Meaning:

- premise `(iii)` of privacy soundness holds for the actual reduced case study, not only in abstract form

### Proposition T8: Graded Anonymity Characterization in the Two-User Case

For the reduced two-user `5G-AKA` model:

- `A_eff^alpha(q) = 2` iff `A_norm^alpha(q) = 1`
- `A_eff^alpha(q) = 1` iff `A_norm^alpha(q) = 0`

This gives a simple interpretation layer for the case-study tables.

## 6. Optional Secondary Theorems

These are useful later, but not required for the first paper version.

### Optional O1: Diagnostic Linkage Monotonicity

If `degLink` is used as a secondary metric, then under additional matched leakage observations it is monotonically non-decreasing.

This is the linkage-side complement to Theorem `T2`.

### Optional O2: Support-to-Linkage Consistency

If the anonymity support collapses to a singleton candidate in both compared sessions or worlds, then the diagnostic linkage degree for that candidate is maximal under the chosen conjunction operator.

This is useful for interpreting witnesses but is not needed for the core unlinkability claim.

### Optional O3: Refinement Toward Graded Observational Equivalence

If a paired-view similarity score is introduced later, formalize its relation to the primary anonymity-support property and to bounded observational-equivalence style reasoning.

These belong to the long-term lane, not the V1 core.

## 7. Proof Dependency Order

Recommended order:

1. D1-D8 Definitions
2. T1 Crisp Compatibility
3. T2 Support/Hartley Monotonicity
4. T2b Graded-Anonymity Monotonicity
5. T2a Leakage-Quality Monotonicity
6. T2c Existence of a Privacy Budget
7. T3 Termination
8. T4 Projection / Privacy Soundness
9. T5 Reduct Preservation
10. T6 Separation by Cumulative Leakage
11. T7 Reduced 5G-AKA Separation
12. T8 Two-User Graded-Anonymity Characterization

## 8. Artifact Obligations

### Pure Theory

These should be provable from the semantics alone:

- T1
- T2
- T2b
- T2a
- T2c
- T3

### Theory Plus Construction

These require a precise encoding of projection and reduction:

- T4
- T5

### Theory Plus Executed Evidence

These require a concrete counterexample trace:

- T6
- T7

### Analysis-Theorem Reporting

These are especially useful for result tables:

- T2b
- T2c
- T8

### Secondary Analysis Evidence

These require extracted metrics beyond the binary verdict:

- O1
- O2

## 9. Claim Boundary

The strongest safe V1 theorem claim is:

- bounded graded unlinkability under cumulative leakage
- expressed through anonymity-support or Hartley thresholds
- with boundedly exhaustive paired-state exploration

The theorem set should not claim:

- full observational equivalence
- computational indistinguishability
- unbounded unlinkability
