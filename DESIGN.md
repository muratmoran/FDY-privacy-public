# FDY-privacy Design Blueprint

Note:

- the current authoritative V1 direction is `anonymity-set / Hartley unlinkability first`
- the earlier paired-score semantics in this file should now be read as a secondary extension path toward graded observational equivalence
- see [docs/semantics.md](docs/semantics.md) for the current primary semantics

## 1. Scope

`FDY-privacy` extends the existing `FDY` single-trace graded reachability model to graded privacy properties.

The recommended first target is:

- `unlinkability` under cumulative side-channel leakage
- in a `bounded explicit-state` setting
- with `5G-AKA` as the main protocol case study

The key design choice is to **leave the current FDY single-world semantics intact** and add a **pair-product privacy layer** on top of it. This avoids forcing unlinkability into a single-trace reachability shape.

## 2. Baseline Reuse From FDY

The sibling `FDY` project already gives us:

- a bounded graded transition system `T_FDY`
- single-world attacker knowledge `mu_K : M -> [0,1]`
- side-channel updates via discretized T-norm accumulation
- bounded Murphi execution with external fuzzy operations
- thresholded reachability properties for secrecy/authentication

We should preserve that layer as the execution semantics for each individual world.

## 3. Recommended Semantic Shift

Authentication and confidentiality are evaluated on one run.

Unlinkability is different. It is fundamentally about whether an attacker can distinguish:

- two users
- two session-association hypotheses
- or two challenge worlds that differ only in hidden identity structure

So the right extension is:

1. keep the existing single-world FDY semantics
2. add attacker-visible event labels
3. define a graded similarity kernel on observations
4. build a synchronized pair-product transition system
5. verify unlinkability as an invariant over the accumulated pair score

## 4. Formal Semantics

### 4.1 Observable FDY System

Start from the current bounded graded system:

`T_F = (Q, Q0, ->_F, D, T, L)`

and refine it to an observable system by adding:

- an event set `E`
- a rule-labeling function `lab : (q ->_F q') -> E`
- an attacker observation function `obs : E -> O`

`O` should contain only attacker-visible information. For this project, split it into:

- `O_pub`: public protocol observation
- `O_leak`: side-channel observation
- `O_ctl`: optional scheduler/rule class needed to avoid pairing unrelated steps

So each visible event can be represented as:

`obs(e) = (cls(e), pub(e), leak(e))`

where:

- `cls(e)` is the transition family
- `pub(e)` is the network-visible abstraction
- `leak(e)` is the attacker-visible leakage payload or leakage summary

Internal honest-local steps can be marked as `tau`.

### 4.2 Observation Similarity Kernel

Define a graded observation kernel:

`kappa : O x O -> [0,1]`

with the intended meaning:

- `1` means observationally identical
- `0` means fully distinguishing
- intermediate values represent partial distinguishability

Factor it as:

`kappa(o1,o2) = T_obs(kappa_cls, kappa_pub, kappa_leak)`

Recommended components:

- `kappa_cls = 1` iff both events belong to the same observable step class, else `0`
- `kappa_pub = 1` for identical attacker-visible message abstractions, else `0` or a bounded structural similarity if needed later
- `kappa_leak in [0,1]` computed from overlap of the two leakage observations

For leakage overlap, reuse the existing fuzzy machinery and add one new primitive:

- `LeakOverlap(F1, F2) -> [0,1]`

A good default is normalized fuzzy overlap:

`Overlap(F1,F2) = sum_x min(mu_F1(x), mu_F2(x)) / sum_x max(mu_F1(x), mu_F2(x))`

This fits the existing discretized fuzzy-number implementation.

### 4.3 Pair-Product Privacy System

Given two hidden instantiations `eta0` and `eta1`, define two single-world FDY systems:

- `T_F(P, eta0)`
- `T_F(P, eta1)`

Build a synchronized privacy product:

`T_x = (S, S0, ==> , U)`

where product states are:

`S subseteq Q x Q x G`

and each state has the form:

`s = (q0, q1, u)`

with:

- `q0` the left world state
- `q1` the right world state
- `u in G` the current unlinkability score on the discretization grid

Initial states:

- both worlds share the same public setup
- only the hidden challenge assignment differs
- `u0 = 1`

### 4.4 Product Transition Rule

If:

- `q0 ->_F^{e0} q0'`
- `q1 ->_F^{e1} q1'`

and the two steps are schedule-compatible, then:

`(q0,q1,u) ==> (q0',q1', D(T_priv(u, kappa(obs(e0), obs(e1)))))`

Recommended defaults:

- `T_priv = Product` if you want cumulative attenuation
- `T_priv = Min` if you want a conservative worst-step semantics

Use `Product` first because it matches the current FDY accumulation style and gives a direct cumulative-leakage interpretation.

### 4.5 Stuttering / Internal Steps

For `tau`-steps or honest-local steps invisible to the attacker:

- either pair them only with `tau`
- or allow weak stuttering with score unchanged

Recommended rule:

- attacker-invisible local steps do not change `u`
- attacker-visible steps must pair with attacker-visible steps of the same class

This avoids artificial privacy loss from scheduler noise.

### 4.6 Unlinkability Property

For a challenge family `C` over pairs of hidden assignments, define:

`Phi_unlink^beta(s) := u(s) >= beta`

for a chosen privacy threshold `beta`.

Interpretation:

- `u = 1` means perfect bounded indistinguishability in the current abstraction
- `u < beta` means cumulative distinguishability has crossed the attack boundary

For the initial 5G-AKA case study, the challenge relation should be:

- same public environment
- same attacker schedule class
- different hidden subscriber-association hypotheses

The first concrete instance should be:

- `same-user vs different-user` session association

because that maps cleanly to unlinkability.

### 4.7 Witness Semantics

A bounded unlinkability attack is a reachable product trace:

`s0 ==> ... ==> sn`

such that:

- `u(sn) < beta`

The witness should report:

- first threshold-crossing step
- per-step `kappa` values
- dominant leakage contributor
- public trace prefix

This is the privacy analogue of the current FDY violating trace.

## 5. How This Relates to Existing FDY Knowledge Semantics

The existing `mu_K` layer is still needed.

Why:

- each world still needs graded attacker knowledge to determine which messages or deductions are enabled
- leakage still accumulates within each world exactly as in FDY
- privacy is then evaluated one layer above, by comparing the observable consequences of two such worlds

So the stack becomes:

1. single-world FDY semantics
2. observable-event extraction
3. pair-product privacy monitor

This is the cleanest conservative extension.

## 6. Theorem Set

### 6.1 Core Semantic Theorems

1. `Reflexivity`

If two initial worlds are identical and `kappa(o,o)=1`, then every synchronized self-pair run preserves `u=1`.

Purpose:

- sanity theorem for the pair semantics

2. `Symmetry`

If `kappa` is symmetric, then the unlinkability score is symmetric:

- pairing left/right or right/left yields the same score

Purpose:

- validates that unlinkability is not direction-dependent

3. `Monotone Degradation`

If `T_priv` is monotone and `kappa <= 1`, then along any product run:

- `u_{t+1} <= u_t`

Purpose:

- formalizes cumulative leakage as irreversible privacy loss

4. `Leak-Budget Monotonicity`

If one model adds extra leakage steps or sharper leakage observations while leaving the public protocol behavior unchanged, then its unlinkability score is never higher than the baseline score.

Purpose:

- gives a clean theorem for boundary sweeps

### 6.2 Conservativity / Projection Theorems

5. `Crisp Conservativity`

If:

- all per-world FDY values are Boolean
- `kappa` is Boolean equality on observations
- `beta = 1`

then the privacy semantics collapses to bounded crisp observational equivalence on the paired model.

Purpose:

- proves the extension really generalizes the standard binary notion

6. `Alpha/Beta Projection Soundness`

Let `pi_beta(u)` be the crisp verdict `u >= beta`.
If the graded pair model is safe at threshold `beta`, then the projected crisp pair system contains no bounded distinguishing witness above that threshold.

Purpose:

- privacy analogue of the current cut-soundness theorem in FDY

7. `Stutter Invariance`

Invisible local steps do not affect the unlinkability verdict under weak synchronization.

Purpose:

- ensures the result is about attacker observations, not internal scheduling artifacts

### 6.3 Bounded Verification Theorems

8. `Termination`

With bounded sessions, bounded role instances, and finite discretization grid `G`, the privacy product state space is finite:

`S subseteq Q x Q x G`

Therefore explicit-state exploration terminates.

9. `Bounded Exhaustiveness`

If Murphi finishes exploring the product model, every bounded unlinkability violation under the chosen abstraction and thresholds is represented by a concrete reachable witness trace.

Purpose:

- this is the main executable guarantee you can honestly claim

### 6.4 Separation / Value Theorems

10. `Privacy Separation by Cumulative Leakage`

There exists a protocol `P`, challenge pair `(eta0, eta1)`, and leakage configuration `lambda` such that:

- the crisp paired model is unlinkability-safe
- the graded paired model violates `Phi_unlink^beta`

Purpose:

- this is the privacy counterpart of the existing FDY separation theorem

11. `Case-Study Separation for 5G-AKA`

Instantiate Theorem 10 on the chosen bounded 5G-AKA abstraction.

Purpose:

- this should be the headline theorem tied to the main artifact

## 7. Proof Strategy

Use a layered proof dependency graph.

### Layer A: algebra of the score

Prove:

- reflexivity
- symmetry
- monotonicity
- stutter invariance

These are mostly induction on product traces.

### Layer B: relation to crisp privacy

Prove:

- crisp conservativity
- projection soundness

These follow by collapsing `kappa` and single-world values to Boolean cases.

### Layer C: bounded verification

Prove:

- product-state finiteness
- termination
- bounded exhaustiveness

This mirrors the current FDY termination argument, just on `Q x Q x G`.

### Layer D: protocol-specific witness

Prove:

- existence of a concrete 5G-AKA bounded trace that crosses `beta`

This is an existential separation argument backed by the artifact.

## 8. Recommended 5G-AKA Modeling Shape

Do not start from the full standard.
Start from a privacy-focused bounded abstraction with only the state needed for unlinkability.

Recommended hidden dimensions:

- subscriber identity class
- session association bit or same-vs-different-user challenge
- subscriber-specific secret material that leakage may sharpen

Recommended attacker-visible dimensions:

- public message sequence
- message metadata visible on the channel
- side-channel observations attached to the concealed-identity handling path

Recommended progression:

1. toy two-user challenge model
2. bounded 5G-AKA core exchange with privacy monitor
3. leakage calibration and threshold sweeps

That order reduces the risk of confusing a modeling bug with a privacy result.

## 9. Artifact Architecture

The project should be split into four lanes.

### 9.1 Theory Lane

Suggested files:

- `docs/semantics.md`
- `docs/theorems.md`
- `docs/5gaka-model.md`

Responsibilities:

- semantic definitions
- theorem statements
- proof sketches
- case-study assumptions

### 9.2 Engine Lane

Suggested layout:

- `engine/fuzzy/`
- `engine/privacy/`
- `engine/tools/`

Responsibilities:

- reuse FDY fuzzy-number and leak-update code
- add `LeakOverlap`
- add observation comparison helpers
- add trace witness extraction for pair runs

The key new primitive here is not a new prover. It is a small privacy-monitor layer over the existing FDY core.

### 9.3 Model Lane

Suggested layout:

- `models/common/`
- `models/toy_unlink/`
- `models/5g_aka/`
- `models/regression/`

Responsibilities:

- common pair-product macros or templates
- a minimal unlinkability toy protocol
- the bounded 5G-AKA privacy abstraction
- regression copies of FDY single-world models for sanity checks

Important design rule:

- define the pair-product construction once in `models/common/`
- instantiate it per protocol
- do not hand-duplicate left/right models file by file unless unavoidable

If Murphi templating becomes painful, use a small generator script rather than maintaining two manual copies.

### 9.4 Experiment Lane

Suggested layout:

- `scripts/build_all.sh`
- `scripts/run_privacy_sweeps.py`
- `scripts/extract_pair_trace.py`
- `results/tables/`
- `results/traces/`
- `results/figures/`

Responsibilities:

- baseline vs leaky privacy runs
- threshold sweeps over `beta`
- sensitivity sweeps over leakage quality
- attack-trace extraction
- table generation for the paper

## 10. Minimal Deliverables for the First Paper Version

The first credible paper-level artifact should contain:

1. a formal observable pair-product semantics
2. the theorem ladder up through bounded exhaustiveness
3. one toy unlinkability example
4. one bounded 5G-AKA unlinkability case study
5. at least one crisp-safe / graded-fail separation result
6. sensitivity tables over leakage quality and threshold choice

## 11. Immediate Next Steps

1. Freeze the exact unlinkability challenge relation for 5G-AKA.
2. Write `docs/semantics.md` from Sections 4 and 5 of this blueprint.
3. Define the theorem dependency graph in `docs/theorems.md`.
4. Implement `LeakOverlap` in the fuzzy core.
5. Build a toy paired Murphi model before touching 5G-AKA.
6. Only then encode the bounded 5G-AKA case study.

## 12. Recommended Non-Goals for Version 1

Do not try to prove, implement, or claim:

- unbounded privacy
- computational indistinguishability
- full equivalence against arbitrary probabilistic attackers
- full 5G system coverage

The strongest honest claim for V1 is:

- a new graded symbolic pair semantics for bounded unlinkability under cumulative leakage
- with explicit witness traces and separation results on a bounded 5G-AKA abstraction
