# Reduced 5G-AKA Reduction Justification

## 1. Goal of the Reduction

The purpose of the reduced `5G-AKA` model is not standards completeness.
Its purpose is to preserve the parts of the case study that matter for the V1 privacy claim:

- a paired hidden-assignment challenge
- a fixed public environment
- a target-session anonymity verdict over `X_priv = {UE_A, UE_B}`
- cumulative leakage at designated secret-dependent sites

The reduction is therefore justified relative to the property:

- bounded graded unlinkability of session 2 under cumulative leakage

not relative to full protocol conformance.

## 2. Property-Preserving View

The reduction keeps exactly the state components and transitions that can influence one of the following:

- the public step schedule used to align the two worlds
- the designated leakage events
- the derived privacy map `mu_priv`
- the threshold quantities `A_eff`, `A_norm`, `H_priv`, and `tau_priv`

Any omitted field is treated as irrelevant only if it cannot affect those four objects in the chosen bounded abstraction.

## 3. Why the Two-Session Shape Is Enough

The V1 challenge is:

- session 1 fixed to `UE_A`
- session 2 hidden as either `UE_A` or `UE_B`

This is the minimal nontrivial unlinkability shape because it gives:

- one anchor session in a fixed environment
- one target session whose identity support can collapse
- two worlds that differ only in the hidden assignment of session 2

Additional sessions may matter later for larger attacks, but they are not required to witness the first graded unlinkability break.

## 4. Why the Public Schedule Is Shared

The worlds are synchronized through the same public step classes:

- concealed identity
- challenge
- result

This is deliberate.
If the worlds had different public schedules, a privacy break could be explained by trivial control-flow divergence rather than cumulative leakage.

The reduction therefore enforces:

- same public schedule
- same visible message classes
- same session count
- same roles

Only the hidden subscriber of session 2 changes.

## 5. Why the Leakage Sites Are Limited

The executable reduction keeps only two target-session leakage sites:

- concealed-identity handling
- response generation

These sites were selected because they satisfy the V1 criterion:

- they are secret-dependent operations whose repeated refinement can change `mu_priv`

By contrast, omitted sites are excluded because in the current reduction they do not independently affect:

- the visible schedule
- or the privacy-map extraction function

This is also why the reduction is stronger than an arbitrary toy model: the privacy signal is tied to explicit designated operations, not to an opaque direct jump in the verdict.

## 6. Why Session-1 Leakage Is Omitted

Session 1 is kept as a public anchor but does not contribute target leakage in the paired Murphi model.

That omission is justified because the V1 privacy target is:

- the hidden identity of session 2

Under the current extraction function, session-1 local leakage does not alter the candidate ranking for session 2.
Keeping session 1 as a public schedule anchor while omitting its target-irrelevant leakage reduces state growth without weakening the intended session-2 property claim.

## 7. Abstraction Map

The full protocol behavior is abstracted to the following reduced message classes:

- `M_ConcealedId`
- `M_Challenge`
- `M_Response`

The abstraction map intentionally forgets:

- large message substructure
- management-plane detail
- fields that never affect the public alignment or privacy extraction

The map retains:

- which public phase is occurring
- which leakage site is executing
- the fuzzy target beliefs needed to score `UE_A` and `UE_B`

## 8. Reliability Checks Already Met

The current reduced model satisfies the following sanity checks:

- public-only execution preserves unlinkability in both worlds
- the leaky execution violates unlinkability in both worlds
- concealed-identity leakage alone narrows support but does not yet cross the threshold
- the added response leakage causes the first threshold-crossing witness
- the same qualitative result survives a finer discretization setting
- the paired Murphi safe model passes its unlinkability invariants
- the paired Murphi leaky model fails at the same response-processing boundary as the standalone prototype

These checks do not prove abstraction soundness, but they do rule out the most obvious modeling pathologies.

## 9. What the Current Reduction Still Does Not Justify

The current reduction does not yet justify claims about:

- full standards-faithful `5G-AKA`
- unbounded executions
- arbitrary leakage placement
- computational indistinguishability

The correct claim boundary is therefore:

- this is a bounded reduced witness model for graded unlinkability under cumulative leakage

## 10. Role of the Paired Murphi Encoding

The paired Murphi encoding strengthens the case study in two ways.

First, it moves the reduction from a standalone executable prototype into the existing FDY verifier pipeline.

Second, it makes the unlinkability claim verifier-visible through explicit invariant failure rather than only through post-processed CSV analysis.

In the current artifact, the paired safe model explores `9` states and fires `8` rules with no error, while the paired leaky model explores `8` states, fires `7` rules, and fails the invariant `same-user world preserves unlinkability` immediately after the target response-processing step. This matches the standalone witness shape and strengthens the claim that the reduction is capturing the intended privacy boundary rather than an artifact of offline post-processing.

That is why the paired Murphi model is an important intermediate step even before the final proof layer is complete.
