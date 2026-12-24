# Reduced 5G-AKA Privacy Model

## 1. Purpose

This document fixes the V1 case-study target for `FDY-privacy`.

The aim is not full standards coverage.
The aim is a bounded privacy model that is small enough to verify and strong enough to support a journal-quality unlinkability result.

The primary case-study property is:

- `subscriber unlinkability`

measured through:

- `alpha`-cut anonymity support
- `Hartley non-specificity`

## 2. Principal Set

Use the smallest nontrivial principal universe:

- `UE_A`
- `UE_B`
- `SN`
- `HN`
- attacker `I`

This is enough for the initial unlinkability question:

- can the attacker distinguish whether the target session belongs to `UE_A` or `UE_B`?

## 3. Session Pattern

Use exactly two bounded sessions.

### Session 1

- fixed to subscriber `UE_A`

### Session 2

- hidden target session
- this is the session whose identity uncertainty we measure

This is the cleanest setup for a V1 same-environment comparison.

## 4. Hidden Assignment Challenge

Use the following paired-world challenge.

### World `eta0`: Same-User World

- session 1 is run by `UE_A`
- session 2 is also run by `UE_A`

### World `eta1`: Different-User World

- session 1 is run by `UE_A`
- session 2 is run by `UE_B`

The public environment is otherwise identical:

- same `SN`
- same `HN`
- same number of sessions
- same attacker control
- same synchronization discipline

Only the hidden identity of session 2 changes.

## 5. Privacy Target Domain

For V1, choose:

- `X_priv = { UE_A, UE_B }`

This means the attacker is trying to localize the identity of session 2.

The corresponding anonymity-support property is:

- session 2 should remain compatible with both candidates at the chosen `alpha` threshold

The corresponding graded-anonymity measures are:

- `A_eff^alpha in {1,2}`
- `A_norm^alpha in {0,1}`

## 6. Safe and Failing Thresholds

In the two-user bounded model, the natural V1 thresholds are:

- safe unlinkability: `|Supp_priv^alpha| >= 2`
- equivalently `H_priv^alpha >= 1`
- equivalently `A_eff^alpha = 2`
- equivalently `A_norm^alpha = 1`

The system becomes linkable when:

- `|Supp_priv^alpha| = 1`
- equivalently `H_priv^alpha = 0`
- equivalently `A_eff^alpha = 1`
- equivalently `A_norm^alpha = 0`

This gives a sharp and interpretable privacy boundary.

## 7. What to Model

Keep only the protocol core that can affect identity linkability.

Include:

- user identity-concealment path
- serving-network and home-network interaction needed for that path
- challenge / response path
- attacker-visible success or reject behavior if genuinely observable
- the secret-dependent operations that may emit leakage

Abstract away:

- management-plane detail unrelated to privacy
- large message substructures with no effect on attacker-visible observations
- standard detail that only increases state explosion

### 7.1 Boundary Against Four-Party Security Models

This reduced privacy model should be read relative to prior four-party symbolic
analyses of `5G-AKA`, especially the analysis by Cremers and Dehnel, which
focuses on secrecy, agreement, channel assumptions, and session confusion
between `UE`, `SEAF`, `AUSF`, and `ARPF`.

For V1, our model intentionally abstracts away those control-plane issues and therefore assumes or factors out:

- correct session binding on the `SEAF <-> AUSF` and `AUSF <-> ARPF` paths
- no internal channel-confusion attack as the cause of the verdict change
- no separate `SNID`-agreement failure being used as the privacy signal
- no visible failure-code asymmetry being used as the privacy signal

This matters because the desired witness in `FDY-privacy` is:

- cumulative leakage collapses identity support

not:

- an omitted control-plane binding bug creates an unrelated failure that is then misread as a privacy break

## 8. Attacker-Visible Observations

The paired-world synchronization should use only attacker-visible observations such as:

- message direction
- message class
- visible metadata
- visible accept / reject outcomes
- designated leakage events

The concealed subscriber identity itself must never appear in the public observation.

## 9. Leakage Model

Do not attach leakage everywhere.
Attach it only to operations that can plausibly drive subscriber linkability in the abstraction.

Recommended V1 leakage points:

- concealed-identity generation or processing
- authentication-response generation
- subscriber-specific keyed operations whose repeated leakage can collapse the candidate set

Each leakage point should contribute to the inherited `FDY` attacker state and ultimately sharpen:

- `mu_priv^q(UE_A)`
- `mu_priv^q(UE_B)`

for session 2.

### 9.1 Leakage-Profile Specification

For implementation planning, each leakage point should be specified by a leakage profile object with fields such as:

- `site`
- `target_class`
- `family`
- `mean`
- `spread`
- `visibility`

For V1:

- the default profile family should remain the Gaussian-style discretized profile inherited from `FDY`
- the same site should be instantiated across challenge worlds unless the experiment intentionally varies leakage quality

## 10. Intended Separation Result

The target case-study outcome is:

- the crisp bounded model keeps session 2 compatible with both `UE_A` and `UE_B`
- the graded leaky model collapses the anonymity support to a singleton after cumulative leakage

This is the exact form of the desired separation theorem.

## 11. Leakage Tolerance Threshold

The reduced case study should also report a privacy budget:

- the first leak step, observation count, or session index at which the anonymity threshold fails

This is the concrete `5G-AKA` instance of `tau_priv`.

It is useful because it translates the theorem story into an engineering-style robustness statement.

## 12. Minimal Message Abstraction

Do not encode the full `5G-AKA` message syntax in V1.

Use a reduced message vocabulary such as:

- `M_ConcealedId`
- `M_Challenge`
- `M_Response`

with only the visible metadata needed for synchronization and attack interpretation.

## 13. Reject / Accept Modeling

This part is delicate because a badly modeled reject path can create a trivial privacy break unrelated to side-channel leakage.

Recommended rule:

- include visible reject behavior only if it is necessary for the chosen abstraction
- keep visible control-flow behavior aligned across worlds unless the difference is the intended privacy signal

The case study should fail because of cumulative leakage, not because of an avoidable modeling asymmetry.

This rule is especially important in light of the formal analysis by Basin et
al., which shows that different failure outcomes can already induce
traceability in `5G-AKA`. Our reduced leakage case study should therefore not
use visible failure asymmetry as its witness unless that is the explicit
experiment.

## 14. Murphi-State Design Targets

The reduced Murphi model should track:

- per-session role states
- bounded network state
- attacker buffers and injected messages
- per-world leakage state
- enough state to derive `mu_priv`
- enough state to report `A_eff`, `A_norm`, and `tau_priv`
- paired scheduling state
- optional witness-trace metadata
- optional diagnostic fields for `degLink` or entropy extraction

Avoid tracking subscriber-local fields that never influence:

- public observations
- leakage behavior
- or privacy-target extraction

### Verdict Encoding in the Current Murphi Model

In the current paired Murphi encoding, the formal privacy objects are represented explicitly as follows:

- `same_mu_ue_a` and `same_mu_ue_b` encode `mu_priv(UE_A)` and `mu_priv(UE_B)` in the same-user world
- `diff_mu_ue_a` and `diff_mu_ue_b` encode `mu_priv(UE_A)` and `mu_priv(UE_B)` in the different-user world
- `same_a_eff` and `diff_a_eff` encode `A_eff^alpha`
- `same_unlinkable` and `diff_unlinkable` encode `Phi_unlink^(alpha,2)`

The current reduced model fixes:

- `X_priv = {UE_A, UE_B}`
- `alpha = 0.5`
- `k = 2`

so the Murphi verdict update is:

- `A_eff^alpha = 1_{mu(UE_A) >= 0.5} + 1_{mu(UE_B) >= 0.5}`
- `Phi_unlink^(alpha,2) = (A_eff^alpha >= 2)`

The implemented reduced extractor underneath that verdict is:

- `s_q(x) = C_q(c_x) * R_q(r_x)`
- `mu_priv^q(x) = s_q(x) / max_y s_q(y)` when the maximum is positive, and `0` otherwise

where `C_q` and `R_q` are the target-session concealed and response belief objects and `(c_x,r_x)` is the fingerprint pair of candidate `x`.

For the public-only projected crisp model used in the soundness argument:

- the designated target leakage sites are absent
- the aligned public schedule carries no feature that distinguishes `UE_A` from `UE_B`
- therefore `Supp_priv,crisp^alpha(q^crisp) = {UE_A, UE_B}` at every aligned projected crisp state

This is the concrete reduced-model reason that the support-inclusion premise of the paper's privacy-soundness theorem holds for the case study.

Because the target domain has only two candidates, the model does not store `H_priv^alpha` or `A_norm^alpha` explicitly:

- `A_eff^alpha = 2` iff `H_priv^alpha = 1` and `A_norm^alpha = 1`
- `A_eff^alpha = 1` iff `H_priv^alpha = 0` and `A_norm^alpha = 0`

The paired Murphi invariants therefore directly implement the paired unlinkability verdict:

- same-user invariant checks `Phi_unlink` in the left world
- different-user invariant checks `Phi_unlink` in the right world
- taken together they implement `Phi_pair`

## 15. Validation Ladder

The intended progression is:

1. minimal toy identity-hiding protocol
2. reduced `5G-AKA` privacy model
3. leakage-threshold study on subscriber identity linkability

This progression should not be skipped.

### 14.1 Analysis Pipeline

The reduced `5G-AKA` case study should be analyzed through the following stages:

1. execute the paired bounded model
2. extract the relevant public and leakage trace
3. compute `mu_priv` for the target session
4. compute support size and Hartley value
5. compute `A_eff` and `A_norm`
6. compute the first privacy-budget crossing `tau_priv`
7. optionally compute diagnostic linkage degree and entropy
8. report the first threshold-crossing witness

## 16. V1 Success Criteria

The reduced `5G-AKA` case study is successful if it yields:

- a public-only paired schedule in which session 2 remains compatible with both `UE_A` and `UE_B`
- a graded leaky run in which the same public schedule collapses the session-2 anonymity support to a singleton
- a trace where concealed-identity leakage alone is insufficient to break one-session unlinkability at the default calibration, while response leakage is the dominant threshold-crossing site
- an ablation study in which repeated concealed-only leakage eventually collapses unlinkability even though the first concealed-only observation does not
- a `tau_priv` sweep that shows monotone degradation as leakage quality increases

## 17. Current Executable Artifact

The current repository includes a reduced executable prototype at:

- `models/reduced_5gaka_privacy_experiment.cpp`

and a paired Murphi encoding at:

- `models/reduced_5gaka_pair_template.m`
- generated per-mode verifier stubs emitted by `scripts/run_reduced_5gaka_pair_murphi.py`

The standalone prototype keeps:

- the two-world challenge shape
- session 1 fixed to `UE_A`
- session 2 hidden as `UE_A` or `UE_B`
- the reduced public message classes `M_ConcealedId`, `M_Challenge`, `M_Response`
- two designated leakage sites: concealed-identity handling and response generation

It emits five artifact tables through:

- `scripts/run_reduced_5gaka_experiments.py`

The paired Murphi encoding is materialized and checked through:

- `scripts/run_reduced_5gaka_pair_murphi.py`

Current output families are:

- `results/tables/reduced_5gaka_trace_*.csv`
- `results/tables/reduced_5gaka_summary_*.csv`
- `results/tables/reduced_5gaka_budget_*.csv`
- `results/tables/reduced_5gaka_ablation_summary_*.csv`
- `results/tables/reduced_5gaka_ablation_budget_*.csv`
- `results/tables/reduced_5gaka_response_boundary_*.csv`
- `results/tables/reduced_5gaka_alpha_sensitivity_*.csv`
- `results/tables/reduced_5gaka_pair_murphi_summary.csv`
- `results/figures/reduced_5gaka_response_boundary_*.png`
- `results/figures/reduced_5gaka_alpha_sensitivity_*.png`
- `results/logs/run_reduced_5gaka_pair_safe.log`
- `results/logs/run_reduced_5gaka_pair_concealed_only.log`
- `results/logs/run_reduced_5gaka_pair_response_only.log`
- `results/logs/run_reduced_5gaka_pair_leaky.log`
- `results/logs/trace_reduced_5gaka_pair_response_only.log`
- `results/logs/trace_reduced_5gaka_pair_leaky.log`

The current executable artifact now realizes the intended V1 empirical story in two forms:

- public-only execution preserves unlinkability in both worlds
- the reduced leaky execution collapses `A_eff` from `2` to `1`
- the first concealed-identity leak narrows support without yet breaking unlinkability
- at the default one-session calibration, response-only leakage already produces the first threshold-crossing witness
- concealed-only leakage remains unlinkable after one target session but fails by `tau_priv = 3` under repetition
- a dense response-noise sweep shows the response-only one-session threshold between response noise `26` and `27`, while the combined-mode threshold appears later between `34` and `35`
- an `alpha` sweep shows response-only remains one-session safe at `alpha <= 0.40` and fails from `alpha >= 0.45`, while the combined mode already fails from `alpha >= 0.40`
- stronger leakage reduces `tau_priv`
- the paired Murphi safe model passes after exploring `9` states and firing `8` rules
- the paired Murphi concealed-only model also passes in the bounded two-session schedule
- the paired Murphi response-only and leaky models fail after exploring `8` states and firing `7` rules
- the Murphi error trace shows the first invariant failure exactly after target response processing, not earlier in the public schedule

- one precise privacy-target extraction `mu_priv`
- one crisp-safe unlinkability result
- one graded-failing unlinkability result under cumulative leakage
- at least one extracted witness trace
- one leakage-threshold table over `alpha`, support size, or Hartley bound
- one explicit privacy-budget result `tau_priv`
- one witness summary that also reports the dominant leakage site and optional diagnostic linkage value

## 17. Non-Goals

This case study is not intended to provide:

- full `5G-AKA` standards completeness
- deployment-level assurance
- computational unlinkability guarantees
- unbounded privacy proofs
