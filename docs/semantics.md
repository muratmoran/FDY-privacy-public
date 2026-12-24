# FDY-privacy Formal Semantics

## 1. Scientific Target

`FDY-privacy` extends `FDY` from single-trace graded reachability properties to bounded graded privacy properties.

The primary V1 property is:

- `unlinkability`

The preferred V1 semantics is:

- `attacker identity uncertainty`, measured through an `alpha`-cut anonymity set and its `Hartley non-specificity`

A longer-term secondary target is:

- `graded observational equivalence`

That secondary target is useful, but it is not the semantic center of V1.

## 2. Single-World Base System

Fix a bounded protocol model `P` with:

- a finite single-world state space `Q`
- a finite initial-state set `Q0`
- a finite term universe `M`
- a finite discretization grid `G = {0, delta, 2 delta, ..., 1}`

The inherited single-world `FDY` system is:

`T_F(P) = (Q, Q0, ->_F, D, T_leak, L)`

where:

- `->_F` is the single-world graded transition relation
- `D : [0,1] -> G` is the discretizer
- `T_leak` is the cumulative leakage combiner
- `L` is the space of leakage observations

Each single-world state `q in Q` contains at least:

- honest-role control state
- attacker-visible network state
- attacker buffers and derivable-term state
- graded attacker knowledge `mu_K^q : M -> [0,1]`
- explicit leakage-tracking variables

This layer is inherited from `FDY` and remains unchanged.

### 2.1 Default Implementation Realization

The semantics above is intentionally abstract.
For the current implementation lane, the default realization is:

- side-channel observations are represented by discretized fuzzy profiles
- the current `FDY` engine uses discretized Gaussian-style fuzzy objects as the default profile family
- cumulative updates use the inherited `FDY` leak combiner and discretizer

This matters because the privacy map `mu_priv` will often be derived from state that was itself produced by Gaussian-style fuzzy refinement.

## 3. Privacy Target Domain

Fix a finite hidden target domain `X_priv`.

This is the domain over which privacy is measured. Depending on the model, `X_priv` may represent:

- subscriber identities
- session-association hypotheses
- or another finite privacy-relevant hidden class

For the intended V1 `5G-AKA` abstraction, `X_priv` should be the set of candidate subscribers for the target session.

## 4. Derived Identity-Uncertainty Map

For each single-world state `q`, define a derived privacy map:

`mu_priv^q : X_priv -> [0,1]`

This map represents the attacker's current graded possibility assignment over the hidden privacy target.

It is not required to be a primitive state variable.
It may instead be computed from:

- the attacker knowledge state `mu_K^q`
- the public trace prefix encoded in `q`
- the accumulated leakage state in `q`

using a model-specific extraction function:

`Lift_priv : Q -> ([X_priv -> [0,1]])`

with:

`mu_priv^q = Lift_priv(q)`.

## 5. Alpha-Cut Anonymity Support

Fix an operational threshold `alpha in (0,1]`.

For any single-world state `q`, define the `alpha`-cut anonymity support:

`Supp_priv^alpha(q) = { x in X_priv | mu_priv^q(x) >= alpha }`

Interpretation:

- `Supp_priv^alpha(q)` is the attacker-plausible anonymity set for the hidden target at threshold `alpha`

The protocol remains privacy-safe as long as this support does not collapse below an acceptable bound.

## 6. Hartley Non-Specificity

For any single-world state `q`, define:

`H_priv^alpha(q) = log2 |Supp_priv^alpha(q)|`

This is the Hartley non-specificity of the current privacy target at threshold `alpha`.

Interpretation:

- larger values mean higher residual anonymity
- smaller values mean stronger attacker localization of the hidden target

In a two-user target domain, the natural unlinkability-safe baseline is:

- `|Supp_priv^alpha(q)| = 2`
- equivalently `H_priv^alpha(q) = 1`

## 7. Graded Anonymity

The primary property of the project is still unlinkability.
However, the same semantic objects also support a natural graded-anonymity view for single events.

### 7.1 Effective Anonymity Size

For any single-world state `q`, define:

`A_eff^alpha(q) = |Supp_priv^alpha(q)|`

Interpretation:

- this is the effective anonymity-set size at threshold `alpha`

### 7.2 Normalized Anonymity Degree

For nonempty target domain `X_priv`, define:

`A_norm^alpha(q) = H_priv^alpha(q) / log2 |X_priv|`

whenever `|X_priv| > 1`.

Interpretation:

- `A_norm = 1` means full anonymity relative to the modeled candidate set
- `A_norm = 0` means no anonymity remains

### 7.3 Formal Anonymity Predicate

For an anonymity threshold `m` with `1 <= m <= |X_priv|`, define:

`Phi_anon^(alpha,m)(q) := A_eff^alpha(q) >= m`

Interpretation:

- `Phi_anon^(alpha,m)` is the threshold form of graded anonymity
- `A_eff^alpha` and `A_norm^alpha` are the quantitative anonymity measures
- `Phi_anon^(alpha,m)` is the Boolean anonymity verdict induced by the chosen threshold

### 7.4 Relationship to Unlinkability

Graded anonymity is the single-world hiding measure.
Unlinkability is built from that same object, then lifted to the paired challenge worlds.

For the two-candidate reduced `5G-AKA` model:

- `Phi_anon^(alpha,2)(q)` iff `A_eff^alpha(q) = 2`
- equivalently `A_norm^alpha(q) = 1`
- in this two-user setting, the local unlinkability condition is exactly preservation of `2`-anonymity

## 8. Optional Secondary Diagnostics

Hartley non-specificity is the primary V1 metric.
Two secondary diagnostics strengthen the analysis pipeline without changing
the primary semantics.

### 8.1 Diagnostic Linkage Degree

For two privacy maps over the same target domain, define the optional linkage diagnostic:

`degLink(mu0, mu1) = sup_{x in X_priv} T_link(mu0(x), mu1(x))`

where `T_link` is a fixed conjunction operator, with Product T-norm as the default inherited choice.

Interpretation:

- high `degLink` means the attacker has strong overlapping support for the same hidden candidate across two analyzed sessions or worlds
- low `degLink` means the two induced privacy maps do not strongly align

This is a `diagnostic`, not the primary V1 verdict.
Its main uses are:

- witness ranking
- leakage-step attribution
- future refinement toward graded observational-equivalence style reasoning

### 8.2 Entropy Diagnostic

Hartley support size is the primary threshold metric.
Optionally, the implementation may also compute a normalized discrete entropy over `mu_priv`.

Interpretation:

- Hartley captures candidate-set width
- normalized entropy captures how sharply the mass concentrates within that support

For V1:

- Hartley drives the unlinkability verdict
- entropy is a supporting analysis metric only

## 9. Primary Unlinkability Invariant

There are two equivalent V1 forms.

### 9.1 Cardinality Form

Fix a minimum anonymity-set size `k`.

Define:

`Phi_unlink^(alpha,k)(q) := |Supp_priv^alpha(q)| >= k`

### 9.2 Hartley Form

Fix a minimum Hartley bound `h_min`.

Define:

`Phi_unlink^(alpha,h_min)(q) := H_priv^alpha(q) >= h_min`

The two forms are equivalent when:

- `h_min = log2 k`

for the chosen target domain.

### 9.3 Relation to Equivalence-Based Privacy Definitions

Equivalence-based privacy notions such as untraceability and unlinkability are
the nearest crisp semantic reference point for the `5G-AKA` privacy literature,
including the formal Tamarin analysis by Basin et al.

Our V1 semantics does not try to replace that notion directly.
Instead, it should be read as a graded quantitative layer:

- equivalence-based privacy asks whether two worlds are distinguishable at all
- `FDY-privacy` asks how far cumulative leakage has collapsed the candidate-identity support in each world

So, in the current project:

- observational equivalence remains the long-term relational target
- `Phi_unlink` is the bounded graded verdict actually verified in V1
- the two-user no-leakage binary endpoint should be read as a quantitative companion to crisp untraceability, not as a proof of full equivalence

## 10. Leakage-Induced Linkability Boundary

The system becomes operationally linkable when the privacy invariant fails.

That is, a state `q` is linkable if either:

- `|Supp_priv^alpha(q)| < k`

or equivalently:

- `H_priv^alpha(q) < h_min`

This gives a precise threshold at which cumulative leakage turns `unlinkable` into `linkable`.

## 11. Leakage Tolerance Threshold

The same semantics supports a protocol-robustness meta-property:

- how much cumulative leakage or how many observed sessions can occur before privacy fails

For a run `q0 ->_F q1 ->_F ...`, define the first failure index:

`tau_priv = min { t | not Phi_unlink(q_t) }`

when such a state exists.

Interpretation:

- `tau_priv` is the privacy budget or leakage-tolerance threshold for the chosen abstraction and threshold parameters

This is not a separate security property.
It is a derived robustness metric that is especially useful in experiments.

## 12. Observable Paired Execution

Although the primary verdict is defined through anonymity support, we still use paired execution to compare two challenge worlds under the same public environment.

Let the single-world transition relation be event-labeled:

`q -[e]->_F q'`

where each event has a visible step class:

`cls(e) in E_cls`

and possibly a public observation summary.

For two hidden assignments `eta0` and `eta1`, define the paired product:

`T_pair(P, eta0, eta1) = (S, S0, ==> )`

where:

- `S subseteq Q x Q`
- `S0 subseteq S`

and paired states have the form:

`s = (q0, q1)`

with:

- `q0` a left-world state for `eta0`
- `q1` a right-world state for `eta1`

## 13. Synchronization Discipline

Define a compatibility predicate:

`Sync((q0 -[e0]->_F q0'), (q1 -[e1]->_F q1'))`

For V1, use the conservative rule:

- attacker-visible steps pair only with the same visible step class
- silent `tau`-steps pair only with `tau`
- weak stuttering is allowed only on silent steps

This ensures that privacy comparison is not polluted by irrelevant scheduling mismatches.

## 14. Paired Transition Rule

If:

- `q0 -[e0]->_F q0'`
- `q1 -[e1]->_F q1'`
- `Sync((q0 -[e0]->_F q0'), (q1 -[e1]->_F q1'))`

then:

`(q0, q1) ==> (q0', q1')`

The paired system does not need a primary accumulated similarity score in V1.
Its main role is:

- to align challenge worlds
- to enforce comparable attacker schedules
- to host the paired privacy invariant

## 15. Paired Privacy Invariant

Lift the single-world unlinkability invariant to paired states by requiring safety in both worlds.

### 15.1 Cardinality Form

`Phi_pair^(alpha,k)(q0,q1) := Phi_unlink^(alpha,k)(q0) and Phi_unlink^(alpha,k)(q1)`

equivalently:

`|Supp_priv^alpha(q0)| >= k and |Supp_priv^alpha(q1)| >= k`

### 15.2 Hartley Form

`Phi_pair^(alpha,h_min)(q0,q1) := H_priv^alpha(q0) >= h_min and H_priv^alpha(q1) >= h_min`

This is the primary bounded unlinkability verdict for V1.

### 15.3 Murphi Realization in the Reduced Two-User Model

The current paired Murphi model instantiates the semantics above with:

- `X_priv = {UE_A, UE_B}`
- `alpha = 0.5`
- `k = 2`

For each world `w in {same, diff}`, the Murphi state stores:

- `w_mu_ue_a`, the concrete value of `mu_priv^q(UE_A)`
- `w_mu_ue_b`, the concrete value of `mu_priv^q(UE_B)`
- `w_a_eff`, the concrete value of `A_eff^alpha(q)`
- `w_unlinkable`, the Boolean verdict `Phi_unlink^(alpha,2)(q)`

The external procedure `UpdatePrivacyScores` implements the verdict update:

- `w_a_eff := 1_{w_mu_ue_a >= 0.5} + 1_{w_mu_ue_b >= 0.5}`
- `w_unlinkable := (w_a_eff >= 2)`

Because `|X_priv| = 2`, the Murphi model does not need to store `H_priv^alpha` or `A_norm^alpha` explicitly:

- `w_a_eff = 2` iff `H_priv^alpha(q) = 1` and `A_norm^alpha(q) = 1`
- `w_a_eff = 1` iff `H_priv^alpha(q) = 0` and `A_norm^alpha(q) = 0`

The paired Murphi invariants:

- `same-user world preserves unlinkability`
- `different-user world preserves unlinkability`

therefore encode the paired verdict:

- `Phi_pair^(alpha,2)(q_same, q_diff)`

## 16. Distinguishing Witness

A bounded privacy attack witness is a reachable paired trace:

`s0 ==> s1 ==> ... ==> sn`

such that:

- `s0 in S0`
- `Phi_pair` holds on all earlier states
- `Phi_pair` fails first at `sn` or at some first boundary-crossing index `t*`

The canonical witness report should include:

- the paired public trace prefix
- the first boundary-crossing step
- the anonymity support before and after the crossing
- the Hartley value before and after the crossing
- the leakage event responsible for the collapse
- the optional `degLink` value before and after the crossing
- the optional entropy value before and after the crossing

## 17. Relationship to Existing FDY Machinery

This V1 semantics is intentionally close to the existing `FDY` apparatus.

The inherited pieces are:

- `alpha`-cut reasoning
- discretized leakage accumulation
- Hartley-style support collapse
- bounded explicit-state exploration

What changes is the property layer:

- from secrecy/authentication reachability over terms
- to privacy/unlinkability over the anonymity support of hidden identities

## 18. Leakage-Profile Abstraction

To make the implementation structure more concrete, each modeled leakage event should be associated with a leakage profile:

`lambda = (site, target_class, family, params, visibility)`

where:

- `site` identifies the protocol operation
- `target_class` identifies which hidden variable class is affected
- `family` identifies the fuzzy profile family, with discretized Gaussian as the default V1 choice
- `params` stores the profile parameters, such as mean and spread
- `visibility` records whether the event is attacker-visible for trace analysis

This profile object is not a new semantic primitive for the main proofs.
It is the recommended bridge between theory and implementation.

## 19. Optional Secondary Metric

The repo may later add a secondary paired-run similarity metric:

- a fuzzy similarity between attacker views in the two worlds

That metric is useful for a longer-term move toward graded observational equivalence.
It should be treated as a secondary extension, not the primary V1 unlinkability definition.

If introduced later, it can augment paired states with a score `u`, but the current V1 theory does not depend on it.

## 20. Finite-State Assumptions

All verification claims rely on:

- bounded sessions
- bounded role instances
- finite hidden target domain `X_priv`
- finite discretization grid `G`
- finite observation vocabulary
- finite synchronization discipline

Under these assumptions:

- the single-world state space is finite
- the paired state space is finite
- explicit-state exploration terminates

## 21. Intended Implementation Mapping

The theory maps to the artifact in four layers.

### 21.1 `models/`

- toy identity-hiding protocol
- reduced `5G-AKA` privacy model

### 21.2 `core/`

- reused fuzzy operations from `FDY`
- privacy-target extraction
- paired-run logic
- leakage-profile utilities
- optional diagnostic-linkage computation

### 21.3 `scripts/`

- build and execution scripts
- leakage-threshold sweeps
- trace extraction
- unlinkability analysis over extracted traces
- result-table generation

### 21.4 `results/`

- raw traces
- tables
- figures
- leakage-profile ablations

## 22. Analyzer Pipeline

The execution pipeline should include the following conceptual stages:

1. protocol and challenge instantiation
2. leakage-profile instantiation
3. bounded paired execution
4. trace extraction
5. unlinkability analysis
6. witness ranking and table generation

This is not a separate semantics layer.
It is the recommended artifact pipeline that connects the formal model to the reported results.

## 23. Claim Boundary

The strongest honest V1 claim is:

- bounded symbolic unlinkability under cumulative leakage
- measured by `alpha`-cut anonymity support / Hartley non-specificity
- with explicit witness traces in a finite paired execution model

This semantics does not claim:

- unbounded privacy
- computational indistinguishability
- full observational equivalence
- full deployment-level assurance for `5G`
