# FDY-privacy Artifact Architecture

## 1. Purpose

This document sharpens the artifact pipeline for `FDY-privacy` and makes the
analysis flow explicit for the public implementation artefact.

## 2. Inputs

The artifact should treat the following as explicit inputs.

### 2.1 Protocol / Challenge Specification

This fixes:

- the protocol model
- the bounded role and session structure
- the hidden-assignment challenge pair

### 2.2 Leakage-Profile Specification

Each designated leakage point should have a profile describing:

- site
- target class
- profile family
- profile parameters
- whether the event is visible in witness extraction

For V1, the default profile family remains the Gaussian-style discretized profile inherited from `FDY`.

### 2.3 Threshold Configuration

This fixes:

- `alpha`
- `k`
- `h_min`
- optional diagnostic settings such as entropy or `degLink`
- whether `A_eff`, `A_norm`, and `tau_priv` are reported explicitly

## 3. Pipeline

The recommended execution pipeline is:

1. instantiate the bounded protocol challenge
2. instantiate the leakage profiles
3. generate or run the paired model
4. extract the relevant trace
5. compute `mu_priv` for the target session
6. compute support size, Hartley value, and graded-anonymity values
7. compute `tau_priv` when a threshold crossing occurs
8. optionally compute entropy and `degLink`
9. emit witness summaries and threshold tables

## 4. Core Components

### 4.1 `models/`

Responsibilities:

- toy identity-hiding model
- reduced `5G-AKA` privacy model
- challenge-world instantiations

### 4.2 `core/`

Responsibilities:

- fuzzy operations inherited from `FDY`
- privacy-target extraction `Lift_priv`
- paired-run support logic
- optional `degLink` computation

### 4.3 `scripts/`

Responsibilities:

- build and run automation
- threshold sweeps
- trace extraction
- unlinkability analysis
- witness table generation

### 4.4 `results/`

Responsibilities:

- raw traces
- threshold tables
- witness summaries
- leakage-profile ablations

## 5. Output Types

Each executed experiment should ideally produce:

- a verdict
- the first threshold-crossing step if any
- support and Hartley values before and after crossing
- `A_eff` and `A_norm`
- `tau_priv` when applicable
- the dominant leakage site
- optional entropy and `degLink` diagnostics

## 6. Why This Improves the Current Plan

Compared with the earlier repo plan, this architecture makes three things more explicit:

- leakage profiles are first-class experiment inputs
- trace extraction and unlinkability analysis are distinct pipeline stages
- secondary diagnostics can be added without changing the primary V1 property
