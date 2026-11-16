# Missed-Meteor Analysis and Parameter Tuning

[[日本語|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]]

Reviewed against source tag `1.6.13`. Terminology follows [[Technical Terminology|Technical Terminology]].

## Purpose and Scope

Version 1.6.11 introduced detector-only reproduction of a missed candidate decision, budget-constrained parameter search, sequence comparison, and explicit export of analysis results and a reusable session configuration. The workflow supports investigating a visually confirmed meteor that failed the default detector's geometric tests. It preserves the existing candidate rule and does not identify astronomical objects or fit universal camera/lens thresholds.

Startup estimation with `--auto-params` and retrospective tuning with `--tune-params` are separate operations. Analysis rejects `--auto-params`; reproduce the original settings before evaluating changes. Python 3.12 and 3.13 remain supported. Run the commands below from the source root after `uv sync --locked`, replacing the illustrative input paths with your own.

## 1. Reproduce a Decision

```bash
uv run detect-meteors \
  --analyze-image rawfiles/session/frame002.ORF \
  --reference-image rawfiles/session/frame001.ORF \
  --analysis-progress previous_run/progress.json \
  --verbose
```

`--reference-image` explicitly supplies the preceding frame. Alternatively, replace it with `--analysis-sequence rawfiles/session` to select the predecessor by filename order within that sequence. The two options are mutually exclusive. No predecessor is inferred from the target's parent directory or the normal pipeline target. The first frame in a sequence has no predecessor.

`--analysis-progress` is optional and reads recorded detection parameters and ROI; it does not update that progress file. Use `--config` as well when the original loader settings must be restored. Only the built-in Hough detector is supported. Active hooks in a configuration are rejected; explicitly remove them with `--hooks ""` for detector-only reproduction. A progress file alone cannot reproduce loader configuration or hook effects.

Parameter precedence, from lowest to highest, is:

1. Built-in defaults.
2. Pipeline configuration from `--config`.
3. Recorded `params`.
4. Recorded `processing_params`.
5. Explicit detection-parameter flags.

Recorded ROI takes precedence over configured ROI; `--roi` or `--no-roi` overrides both. These ROI flags cannot be combined. The report records effective values, their sources, and defaults used to fill missing settings. Analysis recognizes both `--option value` and `--option=value` for detection-parameter overrides. Normal detection and startup auto-estimation still require separate option/value tokens for reliable override detection.

The summary includes image dimensions, metadata, ROI, parameters, Hough segment-length score, contour geometry, and rejection reasons. `--verbose` adds contour measurements and segment endpoints; `--locale ja` selects Japanese labels. Analysis does not copy candidates or update normal progress. Reports and images are saved only with `--analysis-output`; `--save-diagnostic` can separately request an error diagnostic.

| Exit status | Meaning |
| --- | --- |
| `0` | The pair was measured, whether accepted or rejected. |
| `1` | Configuration, input, processing, or export error. |
| `2` | Invalid option combination or missing reference (`reference_missing`); a missing reference yields no candidate decision. |

Normal-run options such as explicit `--target`, `--progress-file`, `--debug-image`, and display-only modes are rejected in analysis. See the [command reference](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/COMMAND_OPTIONS.md) for the complete compatibility rules.

## 2. Interpret Measurements and Rejection Reasons

`HoughDetector.analyze(context)` produces `HoughAnalysis`: the processed binary mask, Hough segments, their total length, and all external-contour measurements. `HoughAnalysis.evaluate()` applies `CandidateThresholds` without changing those measurements. The normal `detect(context)` method uses the same stages and retains the existing `DetectionResult` contract.

For image-wide Hough segment-length score $S$ and contour $c$ with area $A_c$ and aspect ratio $R_c$, the candidate rule remains

$$
S\ge S_{\min}\quad\land\quad\exists c:\ A_c>A_{\min}\ \land\ R_c>R_{\min}.
$$

The aspect ratio is the longer side divided by `max(shorter_side, 1)` of a nondegenerate minimum-area enclosing rectangle. The score is computed over the entire processed ROI mask; segments are not assigned to the qualifying contour. A high score therefore does not bypass an aspect-ratio rejection.

| Rejection identifier | Interpretation |
| --- | --- |
| `no_contours` | No external contours remain after preprocessing. |
| `min_area` | No contour exceeds the area threshold. |
| `invalid_geometry` | Area-eligible contours all have a zero-length rectangle side. |
| `min_aspect_ratio` | No nondegenerate area-eligible contour exceeds the aspect-ratio threshold. |
| `min_line_score` | The image-wide Hough segment-length score is below its threshold. |

The contour reasons describe successive tests; they are not an exhaustive list of every failed test for every contour. A score rejection can accompany a contour reason. `DetectionResult.aspect_ratio` retains the maximum ratio among area-eligible contours with valid geometry, or zero if none exist.

## 3. Generate and Compare Parameter Proposals

```bash
uv run detect-meteors \
  --analyze-image rawfiles/session/frame002.ORF \
  --reference-image rawfiles/session/frame001.ORF \
  --analysis-progress previous_run/progress.json \
  --tune-params \
  --tuning-config config_examples/parameter_tuning.yaml \
  --comparison-sequence rawfiles/session \
  --known-meteor rawfiles/session/frame002.ORF
```

The tuning configuration specifies search limits separately from pipeline configuration. Decision-threshold proposals derive from measured contour areas, aspect ratios, and score, preserving strict `>` boundaries. These changes reuse measurements. Optional finite integer lists under `measurement_grid` vary `diff_threshold`, `hough_threshold`, `hough_min_line_length`, and `hough_max_line_gap`; changed measurement settings require remeasurement of the same loaded image/ROI snapshot. Original values are included in the grid. ROI remains fixed.

| Tuning setting | Default | Interpretation |
| --- | --- | --- |
| `max_gate_relaxation` | `0.5` | Each decision threshold remains at least its baseline value multiplied by `1 - max_gate_relaxation`. |
| `max_measurements` | `8` | Maximum target measurement runs, including baseline. |
| `max_evaluations` | `256` | Maximum target candidate decisions, including baseline. |
| `max_proposals` | `5` | Maximum returned proposals. |
| `max_comparison_pairs` | `100` | Maximum complete pairs in the comparison. |
| `max_comparison_measurements` | `600` | Maximum measurement runs across comparison pairs. |
| `measurement_grid` | `{}` | No measurement-parameter grid by default. |

These are computational budgets and search bounds. They are not calibrated recommendations for a camera or observing site. Work counts, omitted proposals, incomplete coverage, and stop reasons are reported. No Hough segments, an already accepted target, or no feasible adjustment within the bounds can legitimately yield no proposal. Proposals are never applied automatically.

An optional `--analysis-region X0,Y0,X1,Y1` associates evidence with a rectangle in loaded-image coordinates, including the start and excluding the end. With the default RAW loader these are binned-image coordinates. A contour must overlap actual foreground pixels in the rectangle. A rectangle wholly outside ROI yields `target_outside_roi`; partial overlap uses only evidence inside the unchanged ROI. This association does not identify the meteor.

Initial proposal order uses the sum of `abs(after - before) / max(abs(before), 1)` across changed parameters. Sequence comparison evaluates only returned proposals on shared complete adjacent pairs. After comparison, fewer rejected known-positive frames takes precedence, followed by smaller change cost and fewer added candidates. This is a bounded search, without a global-optimality claim.

Repeat `--known-meteor` for additional user-labeled positive frames. Comparison lists added/lost candidates and known-positive frames accepted, rejected, or unchecked. An unprocessed frame remains unchecked. Added candidates are not a false-positive rate; accepting a labeled frame does not prove that its meteor was the feature responsible for acceptance. Without comparison, candidate growth is unverified; without positive labels, positive-frame retention is unverified.

## 4. Export Results and a Selected Session

After reviewing proposals, rerun the full command from section 3 with these additional options, choosing an index from the current returned order:

```bash
  --analysis-output analysis/review-001 \
  --analysis-proposal 1
```

This snippet extends the full command; it is not a standalone command. The destination must not already exist, even as an empty directory or symbolic link. Existing output is never replaced. Comparison can change proposal order; an index is one-based and refers to the current run. `baseline` selects the current effective settings. Omitting `--analysis-proposal` saves evidence without a session configuration.

The analysis bundle includes:

- `report.json`, format `detect_meteors.analysis`, schema version `1`: exact settings, sources, ROI, metadata, measurements, decisions, search budgets and counters, comparison coverage, runtime versions, and input fingerprints.
- Lossless mask PNGs and debug PNGs for baseline/proposals, including rejected results. Identical measurement settings share masks.
- `session.yaml` only when a baseline or proposal was explicitly selected.

Primary inputs and configuration/progress sources have SHA-256 hashes and file identity/change stamps. Comparison inputs have stamps with `sha256: null`; they are not fully content-hashed. PNG/configuration assets have sizes and hashes. Changed or missing sources invalidate export. A missing-reference report can be saved with exit status `2`, but cannot produce a selected reusable session.

Start normal detection separately:

```bash
uv run detect-meteors --config analysis/review-001/session.yaml
```

The saved `PipelineConfig` retains exact thresholds, the actual registered loader and serializable settings, built-in Hough, and fixed ROI. Active hooks or custom output handlers prevent equivalent detector-only session export. Unavailable or non-round-trippable loader settings also cause an explicit error.

Starting in v1.6.12, new `session.yaml` files include a top-level `schema_version: 1`. Earlier session files without that key still load with `--config`. The analysis report has its own format version.

Exported sessions use one worker, sequential processing, and dedicated absolute candidate/debug/progress paths under `analysis/review-001/run`. Overwrite is disabled. `roi_polygon` stores at least three integer vertices in loaded-image coordinates or `null` for the full image; `enable_roi_selection: false` disables interactive selection for replay. Existing configurations retain the default `enable_roi_selection: true`. Explicit `--roi`/`--no-roi` flags override saved ROI during normal runs. Review absolute paths when moving a session; plugin-specific relative paths retain their working-directory semantics.

## 5. Reliability, Compatibility, and Validation

Version 1.6.11 fixed parallel candidate-save and `OutputResult` normalization failures: the original exception reaches the caller, including with `hook_error_mode: warn`, and the failed candidate is not recorded as processed. Bash and native Zsh completion include analysis/tuning/export options and the installed command.

In v1.6.12, an incompatible detector result also stops normal detection, leaving the failed pair unrecorded. See [[Resume Capability|System Architecture & Philosophy#resume-capability]] for recovery.

The v1.6.11 validation record reports 681 passing tests with no expected failures, 44 unchanged real-pair comparisons during refactoring, and controlled tuning/export/session replay on the repository's 12-frame aircraft/meteor sample. These are regression and workflow checks, not a general precision/recall benchmark. The originally reported `P8136507.ORF` pair was not reproduced because `P8136506.ORF` was unavailable.

Runtime and development dependencies were also updated. Package comparisons and upstream security-fix scope are recorded in the [v1.6.11 changelog](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/CHANGELOG.md); installation and completion setup are in the [installation guide](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL.md).

## References

- [[Image Processing Overview|Technical Processing Overview]]
- [[Hook System Architecture|Technical Processing Overview Hook System Architecture]]
- [Release notes](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/RELEASE_NOTES_1.6.md)
- [Design and validation record](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/parameter_analysis_1.6.11.md)
- [Command reference](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/COMMAND_OPTIONS.md)
- [Hough measurements and decisions](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/detectors/hough_analysis.py)
- [Reproduction API](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/analysis.py), [tuning](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/tuning.py), [export](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/analysis_reports.py)

---

Last reviewed: 2026-11-16 · Software version: 1.6.13
