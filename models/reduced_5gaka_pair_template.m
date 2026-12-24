--------------------------------------------------------------------------------
--
-- Reduced paired 5G-AKA privacy model.
-- Two worlds are encoded in one Murphi state:
--   same_user:       session 2 belongs to UE_A
--   different_user:  session 2 belongs to UE_B
--
-- The public schedule is shared across both worlds.
-- Only the designated target leakage sites may refine the hidden-identity
-- beliefs.
--
-- Verdict realization in the current reduced two-user model:
--   X_priv = {UE_A, UE_B}
--   alpha  = 0.50  (implemented in the external C++ helper)
--   same_mu_ue_a / same_mu_ue_b   = mu_priv(UE_A), mu_priv(UE_B) in same-user world
--   diff_mu_ue_a / diff_mu_ue_b   = mu_priv(UE_A), mu_priv(UE_B) in different-user world
--   same_a_eff / diff_a_eff       = A_eff^alpha
--   same_unlinkable / diff_unlinkable = Phi_unlink^(alpha,2)
-- For |X_priv| = 2 we recover the other semantics from A_eff:
--   A_eff = 2  <=>  H_priv = 1 and A_norm = 1
--   A_eff = 1  <=>  H_priv = 0 and A_norm = 0
--
--------------------------------------------------------------------------------

const
  ENABLE_TARGET_CONCEALED_LEAKS: __ENABLE_TARGET_CONCEALED_LEAKS__;
  ENABLE_TARGET_RESPONSE_LEAKS: __ENABLE_TARGET_RESPONSE_LEAKS__;

  UEA_CONCEALED: 96;
  UEA_RESPONSE: 112;
  UEB_CONCEALED: 160;
  UEB_RESPONSE: 144;

  PRIOR_MEAN: 128;
  PRIOR_SIGMA: 120;

  TARGET_CONCEALED_NOISE: 90;
  TARGET_RESPONSE_NOISE: 25;

type
  Real4_2: real(4,2);

  SupportSize: 0..2;
  StepCount: 0..8;

  StepPhase: enum {
    PHASE_S1_PUBLIC_CONCEALED,
    PHASE_S1_PUBLIC_CHALLENGE,
    PHASE_S1_PUBLIC_RESULT,
    PHASE_S2_PUBLIC_CONCEALED,
    PHASE_S2_TARGET_CONCEALED,
    PHASE_S2_PUBLIC_CHALLENGE,
    PHASE_S2_TARGET_RESPONSE,
    PHASE_S2_PUBLIC_RESULT,
    PHASE_DONE
  };

  VisibleClass: enum {
    OBS_NONE,
    OBS_CONCEALED_ID,
    OBS_CHALLENGE,
    OBS_RESPONSE,
    OBS_LEAK_CONCEALED,
    OBS_LEAK_RESPONSE
  };

  FuzzyNumber: record
    mean: Real4_2;
    sigma: Real4_2;
  end;

var
  sched: StepPhase;
  visible_class: VisibleClass;
  step_count: StepCount;

  same_concealed: FuzzyNumber;
  same_response: FuzzyNumber;
  diff_concealed: FuzzyNumber;
  diff_response: FuzzyNumber;

  same_mu_ue_a: Real4_2;
  same_mu_ue_b: Real4_2;
  diff_mu_ue_a: Real4_2;
  diff_mu_ue_b: Real4_2;

  same_a_eff: SupportSize;
  diff_a_eff: SupportSize;

  same_unlinkable: boolean;
  diff_unlinkable: boolean;

  same_leak_flag: boolean;
  diff_leak_flag: boolean;

Extern Procedure LeakInformation(
  cur_mean: Real4_2; cur_sigma: Real4_2;
  observed: Real4_2; noise: Real4_2;
  Var out_mean: Real4_2; Var out_sigma: Real4_2;
  Var one_bit_leak: boolean
);

Extern Procedure UpdatePrivacyScores(
  concealed_mean: Real4_2; concealed_sigma: Real4_2;
  response_mean: Real4_2; response_sigma: Real4_2;
  uea_concealed: Real4_2; uea_response: Real4_2;
  ueb_concealed: Real4_2; ueb_response: Real4_2;
  Var mu_ue_a: Real4_2; Var mu_ue_b: Real4_2;
  Var a_eff: SupportSize; Var unlinkable: boolean
);

-- RecomputeMetrics refreshes the derived privacy map and the verdict fields
-- after each public or leakage step.
Procedure RecomputeMetrics();
begin
  UpdatePrivacyScores(
    same_concealed.mean, same_concealed.sigma,
    same_response.mean, same_response.sigma,
    UEA_CONCEALED, UEA_RESPONSE,
    UEB_CONCEALED, UEB_RESPONSE,
    same_mu_ue_a, same_mu_ue_b,
    same_a_eff, same_unlinkable
  );

  UpdatePrivacyScores(
    diff_concealed.mean, diff_concealed.sigma,
    diff_response.mean, diff_response.sigma,
    UEA_CONCEALED, UEA_RESPONSE,
    UEB_CONCEALED, UEB_RESPONSE,
    diff_mu_ue_a, diff_mu_ue_b,
    diff_a_eff, diff_unlinkable
  );
end;

rule "session1 public concealed-id"
  sched = PHASE_S1_PUBLIC_CONCEALED
==>
begin
  visible_class := OBS_CONCEALED_ID;
  step_count := step_count + 1;
  sched := PHASE_S1_PUBLIC_CHALLENGE;
  RecomputeMetrics();
end;

rule "session1 public challenge"
  sched = PHASE_S1_PUBLIC_CHALLENGE
==>
begin
  visible_class := OBS_CHALLENGE;
  step_count := step_count + 1;
  sched := PHASE_S1_PUBLIC_RESULT;
  RecomputeMetrics();
end;

rule "session1 public response"
  sched = PHASE_S1_PUBLIC_RESULT
==>
begin
  visible_class := OBS_RESPONSE;
  step_count := step_count + 1;
  sched := PHASE_S2_PUBLIC_CONCEALED;
  RecomputeMetrics();
end;

rule "session2 public concealed-id"
  sched = PHASE_S2_PUBLIC_CONCEALED
==>
begin
  visible_class := OBS_CONCEALED_ID;
  step_count := step_count + 1;
  sched := PHASE_S2_TARGET_CONCEALED;
  RecomputeMetrics();
end;

rule "session2 concealed-id processing"
  sched = PHASE_S2_TARGET_CONCEALED
==>
begin
  visible_class := OBS_LEAK_CONCEALED;

  if ENABLE_TARGET_CONCEALED_LEAKS then
    LeakInformation(
      same_concealed.mean, same_concealed.sigma,
      UEA_CONCEALED, TARGET_CONCEALED_NOISE,
      same_concealed.mean, same_concealed.sigma,
      same_leak_flag
    );

    LeakInformation(
      diff_concealed.mean, diff_concealed.sigma,
      UEB_CONCEALED, TARGET_CONCEALED_NOISE,
      diff_concealed.mean, diff_concealed.sigma,
      diff_leak_flag
    );
  endif;

  step_count := step_count + 1;
  sched := PHASE_S2_PUBLIC_CHALLENGE;
  RecomputeMetrics();
end;

rule "session2 public challenge"
  sched = PHASE_S2_PUBLIC_CHALLENGE
==>
begin
  visible_class := OBS_CHALLENGE;
  step_count := step_count + 1;
  sched := PHASE_S2_TARGET_RESPONSE;
  RecomputeMetrics();
end;

rule "session2 response processing"
  sched = PHASE_S2_TARGET_RESPONSE
==>
begin
  visible_class := OBS_LEAK_RESPONSE;

  if ENABLE_TARGET_RESPONSE_LEAKS then
    LeakInformation(
      same_response.mean, same_response.sigma,
      UEA_RESPONSE, TARGET_RESPONSE_NOISE,
      same_response.mean, same_response.sigma,
      same_leak_flag
    );

    LeakInformation(
      diff_response.mean, diff_response.sigma,
      UEB_RESPONSE, TARGET_RESPONSE_NOISE,
      diff_response.mean, diff_response.sigma,
      diff_leak_flag
    );
  endif;

  step_count := step_count + 1;
  sched := PHASE_S2_PUBLIC_RESULT;
  RecomputeMetrics();
end;

rule "session2 public response"
  sched = PHASE_S2_PUBLIC_RESULT
==>
begin
  visible_class := OBS_RESPONSE;
  step_count := step_count + 1;
  sched := PHASE_DONE;
  RecomputeMetrics();
end;

startstate
  sched := PHASE_S1_PUBLIC_CONCEALED;
  visible_class := OBS_NONE;
  step_count := 0;

  same_concealed.mean := PRIOR_MEAN;
  same_concealed.sigma := PRIOR_SIGMA;
  same_response.mean := PRIOR_MEAN;
  same_response.sigma := PRIOR_SIGMA;

  diff_concealed.mean := PRIOR_MEAN;
  diff_concealed.sigma := PRIOR_SIGMA;
  diff_response.mean := PRIOR_MEAN;
  diff_response.sigma := PRIOR_SIGMA;

  same_mu_ue_a := 0;
  same_mu_ue_b := 0;
  diff_mu_ue_a := 0;
  diff_mu_ue_b := 0;

  same_a_eff := 0;
  diff_a_eff := 0;

  same_unlinkable := false;
  diff_unlinkable := false;

  same_leak_flag := false;
  diff_leak_flag := false;

  RecomputeMetrics();
end;

-- Together, the next two invariants implement the paired verdict:
--   Phi_pair(q_same, q_diff) := Phi_unlink(q_same) and Phi_unlink(q_diff)
invariant "same-user world preserves unlinkability"
  same_unlinkable;

invariant "different-user world preserves unlinkability"
  diff_unlinkable;

invariant "support size remains within candidate domain"
  same_a_eff <= 2 & diff_a_eff <= 2;

invariant "schedule only reaches done after all steps"
  sched = PHASE_DONE -> step_count = 8;
