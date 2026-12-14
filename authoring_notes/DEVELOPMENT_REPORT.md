# thermotactile-reconstruction: development report

Historical development snapshot (November 2026). For the December submission findings and current checks, see [the Bootcamp review notes](../bootcamp-fixes/README.md).

Status at the time of this snapshot: **incomplete development package**. Everything except the three owner-authored files
is implemented and validated locally. `instruction.md`, `README.md` and `solution/solve.sh`
are clearly marked placeholders and must be written by the task owner (section I).

Tooling used: harbor 0.23.0, check scripts at terminal-bench commit 2e29ca9 (28 scripts),
dockerfile-pin v1.5.0 (sha256-verified release), Docker 29.8.0 on an amd64 host (arm64 via QEMU).

## A. Files

Task folder `tasks/thermotactile-reconstruction/` (36 files, 8.4 MB, 3.0 MB zipped):

| File | Purpose |
|---|---|
| `task.toml` | Harbor schema 1.4 metadata, artifacts, separate verifier, `[agent] user = "agent"`, 2 CPU / 4 GB / 10 GB |
| `instruction.md`, `README.md`, `solution/solve.sh` | PLACEHOLDERS for the owner (pass the static checks only) |
| `environment/Dockerfile` | Agent image: digest-pinned python:3.13-slim-bookworm, hashed lock install, non-root `agent`, threads pinned |
| `environment/requirements.txt` | numpy 2.5.5 + scipy 1.18.1 with sha256 hashes (complete freeze) |
| `environment/src/thermotactile/*.py` | The existing pipeline with 4 defects (7 modules + `__init__`) |
| `environment/specs/forward_model.md` | Physics model, units, initial states, data conventions |
| `environment/specs/hardware_spec.json` | Channels, noise, T_ref, operating range, parameter bounds, typical coefficients |
| `environment/specs/outputs.md` | Full output contract, state rules, events, report, acceptance criteria |
| `environment/specs/output_schema.json` | Machine-readable output layout |
| `environment/data/{calibration.csv, evaluation.csv, devices.json}` | Agent input data (no answers) |
| `solution/solve_impl.py` | Oracle (real computation, ~400 lines) |
| `tests/Dockerfile`, `tests/requirements.txt` | Verifier image (pytest 9.1.1, pytest-json-ctrf 0.5.2, numpy, all hashed) |
| `tests/test.sh` | Writes literal 0/1 reward, CTRF report, 0 on any unexpected exit |
| `tests/conftest.py`, `tests/tt_reference.py` | Fixtures; verifier-side parsing, forward model, state rules |
| `tests/test_*.py` (6 files) | 45 test instances |
| `tests/fixtures/{ground_truth.csv, device_truth.json, calibration.csv}` | Hidden truth (verifier only) and a byte-identical copy of the calibration data |

Outside the task (`authoring_notes/`, never zipped): the three owner notes, this report, and
`tools/` (`generate_dataset.py` with the private seed, `ttmodel.py`, `sessions.py`,
`validate_simulator.py`, `proto.py`, `exp_phase1.py`, `variants.py`, `defects.py`, `score.py`,
`probe_verifier.py`, `run_static_checks.sh`, `validate_all.ps1`, `inspect_job.py`,
`normalize_eol.py`, `package_task.py`, `arm64_blas_probe.py`).

## B. Mathematical model

Per device d, recorded samples k with t_k = timestamp_ns * 1e-9:

```
alpha_k = exp(-(t_k - t_{k-1}) / tau)                     thermal lag (irregular dt)
S_k     = alpha_k S_{k-1} + (1 - alpha_k) T_k
H_k     = min(max(H_{k-1}, F_k - w), F_k + w)              play-operator hysteresis
Y_jk    = b_j + kF_j F_k + kT_j (S_k - 25) + kFT_j F_k (S_k - 25) + kH_j H_k + e_jk
e_jk ~ N(0, sigma_j^2), sigma = (0.15, 0.15, 0.25, 0.12) mV for (pz_a, pz_b, th, cap)
```

- Unknowns per device: tau in [1, 12] s, w in [0.2, 4] N, and 20 linear coefficients (22 total).
- Calibration sessions: F_0 = 0, S_0 = T_0, H_0 = 0. Field sessions: F = 0 and T constant for
  the first 2 s; S_0 - T_0 drawn from +/-[3, 10] degC; H_0 drawn from [0.5 w, w] (unknown).
- Hidden devices: tau = 3.008, 6.800, 3.786, 4.185, 3.000 s; w = 2.694, 1.622, 3.200, 1.706,
  1.600 N; interaction gains up to 1.8x nominal (TTS-142).
- Identifiability (Phase 1, 5 random devices + 5 task devices): tau and w recovered to
  < 0.1 % (task devices: < 0.06 %), calibration residual RMS = 0.99-1.01 sigma on every channel.
  Calibration excitation: force-only cycles with partial unloads, load-free temperature steps
  and ramps (0.3-12 s), loading on cold/hot plateaus, mixed changes.
- Simulator validation (`validate_simulator.py`, 12/12 PASS): constant inputs, ramp slope =
  kF + kH, dead band, hysteresis loop gap = 2 w kH, residual memory H = w after unloading,
  63.2 % at t = tau, gap-aware recurrence, interaction term; ablations change the data by
  17 sigma (no cross-sensitivity), 92 sigma (no hysteresis), 281 sigma (no lag),
  239 sigma (other device).

## C. Dataset

| Item | Value |
|---|---|
| Devices | 5 (TTS-104, -117, -131, -142, -158), hardware revisions B2/B3/C1 |
| Sessions | 20 calibration (4 per device), 15 field (3 per device; ids `run_0412` and `run_0587` shared by two devices) |
| Calibration rows | 30 220 (5 824-6 273 per device), 474 dropped samples (1.5 %) |
| Evaluation rows | 17 213 (3 289-3 697 per device; 834-1 449 per session), 381 dropped (2.2 %) |
| Sampling | 20 Hz nominal, +/-0.15 ms jitter, drop bursts of 1-6 samples, int64 epoch-ns timestamps, rows shuffled |
| Noise | white Gaussian per channel, 0.12-0.25 mV (1 sigma) |
| Ranges | force 0-24.6 N, surface temperature 10.5-59.5 degC; plateaus >= 4 degC from state thresholds |
| Agent data size | 4.1 MB (calibration 2.79 MB, evaluation 1.33 MB, devices 1.6 kB) |
| Hidden slices | loading 1 387, unloading 1 713, thermal transient 6 591, combined 2 250, cross-sensitive 2 845 samples |

Regeneration is byte-identical (verified twice).

## D. Oracle performance

Identical on linux/amd64 and linux/arm64 (Harbor artifacts, 6 trials; outputs byte-identical
within each architecture; last-digit float differences across architectures do not change any metric):

| Scope | Force NRMSE | Limit | Temperature NRMSE | Limit |
|---|---|---|---|---|
| Overall | 0.052 % | 1.0 % (19x) | 0.594 % | 2.5 % (4.2x) |
| TTS-104 / 117 / 131 / 142 / 158 | 0.054 / 0.056 / 0.041 / 0.059 / 0.049 % | 2.0 % | 0.484 / 0.768 / 0.551 / 0.573 / 0.572 % | 4.0 % |
| Worst session | 0.062 % | 2.0 % | 0.927 % | 4.0 % |
| Loading / unloading | 0.046 / 0.038 % | 2.0 % | 1.120 / 0.432 % | 4.0 % |
| Thermal transient / combined / cross-sensitive | 0.053 / 0.043 / 0.044 % | 2.0 % | 0.629 / 0.754 / 0.651 % | 4.0 % |
| Events | 130 events, 0 count mismatches, max boundary offset 1 sample | +/-10 | | |
| tau / w error | <= 0.009 % / <= 0.055 % | 5 % / 10 % | | |
| Calibration residual | 0.986-1.013 sigma | 1.2 sigma | | |

Runtime: about 25 s (amd64), about 10.3 min (arm64 under QEMU).

Valid alternative methods (all reward 1 with the real verifier): Tikhonov smoothness
0.25 / 1.0 / 2.0 degC per sample, Kalman RTS smoother, moving average of the exact inverse,
Savitzky-Golay derivative inverse (worst: T 1.93 % overall, 3.34 % loading, boundaries <= 7).

Weak variants (all reward 0, failing substantive tests): exact inverse (T 5.5 %), lag ignored
(T 18 %), H_0 = 0 (force 1.8 %, wrong contact events), absolute interaction (T 4.6 %), one-step
lagged hysteresis (force 1.26 %, loading 2.5 %), play-operator sign bug (residual 72 sigma),
no hysteresis (force 2.9 %), nominal time axis (residual 6.5 sigma), ms timestamps (T 21 %),
the shipped broken pipeline, each defect alone, all 4 bugs fixed without the 3 engineering
fixes (force 2.2 %, T 8.1 %); plus 26 targeted corruptions of the Oracle output (missing /
empty / header-only files, NaN, inf, dropped / duplicated rows, constants, wrong device,
unsorted, float-rounded timestamps, range violations, bad state words, broken state rule,
dropped / float / extra-key events, wrong counts, tau off 8 %, fabricated residual, bool count,
zeroed coefficient). Evidence: `tools/probe_verifier.py` ("all probes behaved").

## E. Verifier

45 test instances, each with a docstring; CTRF at `/logs/verifier/ctrf.json` (local copies in
`authoring_notes/harbor_jobs/<job>/<trial>/verifier/ctrf.json`). All 45 pass in every Oracle
trial (6/6); all 45 fail for Nop. Verifier wall time about 1 s of pytest (budget 600 s).

```
test_consistency.py   test_validation_lists_every_device_in_order, test_validation_sample_counts,
                      test_validation_event_totals, test_identified_dynamics[x5 devices],
                      test_calibration_fit_recomputed[x5 devices]
test_determinism.py   test_every_evaluation_sample_exactly_once, test_device_session_association,
                      test_timestamps_copied_exactly, test_estimates_sorted, test_events_sorted
test_events.py        test_events_are_the_runs_of_reported_states, test_event_boundaries_reference_real_samples,
                      test_events_match_reference[contact], test_events_match_reference[thermal]
test_physics.py       test_force_within_operating_range, test_temperature_within_operating_range,
                      test_contact_state_follows_rule, test_thermal_state_follows_rule
test_reconstruction.py test_force_nrmse_overall, test_temperature_nrmse_overall,
                      test_nrmse_per_device[x5], test_nrmse_per_session, test_nrmse_per_condition[x5]
test_schema.py        test_output_file_exists_and_is_not_empty[x3], test_estimates_header_and_field_types,
                      test_events_document_schema, test_validation_document_schema
```

Security: the verifier only parses CSV/JSON artifacts (no import or execution of agent or
Oracle code, no eval/pickle), runs in its own image, reward written last as a literal 0/1.

## F. Docker

| Item | Value |
|---|---|
| Base (both images) | `public.ecr.aws/docker/library/python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3` (multi-arch OCI index; identical digest on Docker Hub; amd64 + arm64/v8 present) |
| OS / glibc / Python | Debian 12, glibc 2.36, Python 3.13.18 |
| Agent packages | numpy 2.5.5, scipy 1.18.1 (hash-locked) |
| Verifier packages | pytest 9.1.1, pytest-json-ctrf 0.5.2, numpy 2.5.5, iniconfig 2.3.1, packaging 26.4, pluggy 1.7.0, pygments 2.21.0 (hash-locked) |
| Env | OMP/OPENBLAS/MKL/NUMEXPR threads = 2, `OPENBLAS_CORETYPE=ARMV8`, `PYTHONPATH=/app/src` |
| Builds | `docker build --no-cache --pull` of both images: success (amd64 native, arm64 via QEMU) |
| Image contents | `/app` holds only the 15 intended files; grep for true tau/w values, fixture / verifier names, seed: 0 hits |

arm64 finding: before `OPENBLAS_CORETYPE=ARMV8`, every arm64 Oracle trial scored 0 because
OpenBLAS's SVE/SME kernels return wrong matrix products under QEMU (probe: gemm error 23.2,
lstsq error 2.9; with ARMV8: 0.0 and 1e-14). The setting is a no-op on x86_64.

## G. Static checks (28 official scripts, commit 2e29ca9, dockerfile-pin installed)

All 28 pass with no FAIL and no skip: allow-internet, canary, compose-volumes, cpu-threads,
dockerfile-platform, dockerfile-references, dockerfile-sanity, gpu-types, image-digests
(dockerfile-pin verified both FROM lines), instruction-headings, instruction-suffix,
no-allow-internet-true, no-cheat-dir, nproc, pip-pinning, pytest-version, resource-sizes,
separate-verifier, task-absolute-path, task-changelog, task-fields, task-package-name,
task-slug, task-timeout, test-file-references, test-sh-sanity, trial-network-fetch,
verifier-tooling-baked. (Run against the placeholder owner files; re-run after replacing them.)

## H. Nop

`harbor run --agent nop`: reward 0 (45/45 tests failed, verifier ran normally).

## I. Outstanding work (owner)

1. Write `instruction.md` yourself (notes: `INSTRUCTION_AUTHORING_NOTES.md`).
2. Write `README.md` yourself with the exact headings and metadata block
   (notes: `README_AUTHORING_NOTES.md`; explain the canary-exempt data files, the ECR base
   image, `OPENBLAS_CORETYPE`, and how you checked the web for public copies).
3. Write `solution/solve.sh` yourself (notes: `SOLVE_WRAPPER_NOTES.md`).
4. `python authoring_notes/tools/normalize_eol.py`
5. `powershell -File authoring_notes\tools\validate_all.ps1` (28 checks, Oracle x3 amd64,
   Nop, Oracle x3 arm64) and confirm 45/45 everywhere.
6. Self-review against the 18 Sufficiency tags and 36 rubric criteria with the final texts.
7. `python authoring_notes/tools/package_task.py` (refuses while placeholders remain; verifies
   the zip by re-extraction) and submit `authoring_notes/dist/thermotactile-reconstruction.zip`.

Environment notes for this machine: the Docker Hub login stored in Docker Desktop is broken
(anonymous pulls from Hub fail); the scripts set a credential-free `DOCKER_CONFIG` and the
images come from the ECR mirror. Unresolved warnings: none from the static checks; platform-only
stages (Sufficiency, probes, Rubric, Cheat Trial, AI Detection, agent trials) were not and cannot
be run locally.

Expert time estimate: 5.0 h kept. Rationale: read code and specs (0.5-0.75 h), find the four
defects by checking calibration residuals and re-running reconstruction on calibration sessions
(1-1.5 h), implement initial-state estimation, branch-aware inversion and a regularised lag
inversion (1.5-2 h), validate and produce the report (0.5-1 h).

## J. Package

A development zip was built only to prove the packaging path:
`authoring_notes/dist/thermotactile-reconstruction-DEV-INCOMPLETE-NOT-FOR-SUBMISSION.zip`
(36 entries under one `thermotactile-reconstruction/` folder, no symlinks, LF only, extraction
verified by hash). It is not a submission. The submission zip is produced by
`package_task.py` once the three owner files are written.
