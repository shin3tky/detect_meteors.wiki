# Automated Meteor Detection via Temporal Differencing and Metadata-Informed Parameter Estimation

[[日本語|System Architecture & Philosophy (日本語)]]

Reviewed against v1.6.13 (source tag: `1.6.13`). Version numbers attached to features describe their introduction, not the current API contract.

Terminology and notation follow the [[Technical Terminology|Technical Terminology]] page. Code identifiers and existing page URLs retain their spelling.

Figures are schematic illustrations. The numbered notes specify the operations, exact values and applicable conditions.

## Abstract

This technical walkthrough describes a computer vision pipeline that extracts meteor candidates from sequential RAW photographs. Temporal differencing highlights changes; morphological opening suppresses small structures; probabilistic Hough detection and contour geometry identify elongated features. EXIF metadata and NPF-inspired heuristics provide starting parameters for an optical setup. Plugins and hooks extend loading, detection, output, and analysis. Candidates still require review: these operations do not establish that an object is a meteor, and the repository does not provide a benchmark demonstrating accuracy across camera systems.

## 1. Introduction

### 1.1 Background and Motivation

A night of meteor photography can produce hundreds or thousands of files. Candidate extraction reduces the number that need manual inspection. Automatic parameter estimation reduces initial tuning, but observing conditions, sensor noise, foreground motion, satellites, and aircraft can still require adjustment.

### 1.2 Challenges

1. Isolate transient trails from persistent sources; stars may move between exposures on a fixed tripod.
2. Reject small sensor artifacts without removing narrow or faint trails.
3. Account for star trailing during exposure.
4. Support different sensor sizes, resolutions, focal lengths, and projections.
5. Allow alternative input, detection, and output workflows.

### 1.3 Document Structure

Part I explains the detection pipeline and parameter estimates. Part II describes plugins, contracts, and hooks. Part III covers execution, progress tracking, tooling, and release history.

# Part I: Meteor Detection System

## 2. Theoretical Foundation

### 2.1 Temporal Differencing

For adjacent frames,

$$
D(x,y)=|I_t(x,y)-I_{t-1}(x,y)|.
$$

Identical pixels cancel. An event present in only one exposure remains in the difference, but so do star displacement, brightness changes, and camera motion. No image registration is performed. Absolute differencing also loses the sign of a change, so a trail in the previous frame can affect the current pair.

### 2.2 Preprocessing: Binning and SNR Enhancement

The default RAW loader averages each 2×2 block of sensor mosaic samples:

$$
P_b(i,j)=\left\lfloor\frac{1}{4}\sum_{k=0}^{1}\sum_{l=0}^{1}P_{\mathrm{raw}}(2 i+k,2 j+l)\right\rfloor.
$$

Output is single-channel `uint16`, with one-quarter as many pixels. This is software averaging, not demosaicing or calibrated luminance conversion. For four independent, equal-variance samples of the same signal, noise standard deviation halves and SNR doubles. CFA response, correlated noise, and trail width can change that benefit. Peak memory also includes the full RAW buffer and a `uint32` temporary.

### 2.3 Morphological Filtering

Opening applies erosion followed by dilation using a 3×3 all-ones structuring element:

$$
M_f=(M\ominus K)\oplus K.
$$

It removes isolated structures that cannot contain the structuring element. A long but thin trail can also disappear; connectivity alone does not guarantee preservation.

### 2.4 Probabilistic Hough Transform

`cv2.HoughLinesP` returns line-segment endpoints. The detector sums their Euclidean lengths into a frame-level Hough segment-length score. Contour analysis separately computes the aspect ratio of a minimum-area enclosing rectangle. Neither quantity is a calibrated probability, and overlapping segments can contribute repeatedly to the score.

### 2.5 NPF Rule and Metadata-Informed Parameter Estimation

The implemented simplified formula is

$$
t_{\mathrm{npf}}=\frac{35N+30 p}{f},
$$

where $`N`$ is f-number, $`p`$ is pixel pitch in μm, and $`f`$ is focal length in mm. The exposure-to-recommendation ratio is the overshoot factor. The program passes 35 mm-equivalent focal length and physical pixel pitch to this formula. This is the implementation convention; the usual simplified NPF formula uses actual lens focal length with physical pixel pitch. The values can therefore differ for crop and medium format sensors. Treat the output as a heuristic recommendation, not a calibrated exposure limit.

Focal length, aperture, and exposure come from metadata or applicable overrides. Pixel pitch is supplied explicitly or by a sensor preset, calculated from sensor width and image width, or defaulted. It is not directly extracted as an EXIF pixel-pitch field. Presets are representative values, not specifications for every camera:

| Sensor type | Width (mm) | Crop factor | Pixel pitch (μm) |
| --- | --- | --- | --- |
| 1INCH | 13.2 | 2.7 | 2.4 |
| MFT | 17.3 | 2.0 | 3.7 |
| APS-C | 23.5 | 1.5 | 3.9 |
| APS-C_CANON | 22.3 | 1.6 | 3.2 |
| APS-H | 27.9 | 1.3 | 5.7 |
| FF | 36.0 | 1.0 | 4.3 |
| MF44X33 | 43.8 | 0.79 | 3.76 |
| MF54X40 | 53.4 | 0.64 | 4.6 |

For equisolid projection, $r=2f\sin(\theta/2)$ and the radial angular scale is $dr/d\theta=f\cos(\theta/2)$. Here $`r`$ is a physical image radius and $`\theta`$ is measured in radians. The code approximates $\theta$ as a linear function of normalized radius and applies a reciprocal-cosine trail multiplier. This multiplier describes the code, not a physical proof that edge trails are longer: radial scale actually decreases toward the edge, and tangential scale differs. The option adjusts parameter estimates; it does not rectify the image or calibrate the lens.

### 2.6 Startup Threshold Estimation

With `--auto-params`, a nonzero NPF recommendation selects metadata-based heuristics; otherwise estimation uses image samples. These are alternative paths, not successive refinements of the same threshold. Explicitly supplied detection thresholds are retained. Parameters are estimated near startup, rather than recalculated for every frame.

The empirical path takes the minimum of three integer noise estimates (`P98`, `mean + 1.5σ`, `3 × median`) and clamps to [3, 18]. Area estimation uses twice the 75th percentile of selected bright-region contour areas, at least the default 10, then clamps to [8, 50]. Hough segment-length score estimation uses 2.5% of the binned image diagonal, optionally scaled by focal length, then clamps to [40, 150].

The NPF path uses ISO, exposure, overshoot, focal length, and trail-length proxies. Its 3× star-trail multiplier is a tuning heuristic, not a physical meteor-to-star speed ratio.

## 3. System Architecture

### 3.1 Pipeline Overview

![Figure 1. Detection pipeline: pixels to candidates](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-01.png)

**Figure 1. Detection pipeline: pixels to candidates**

**1 — Loading.** Average each 2×2 RAW mosaic block into one single-channel `uint16` pixel; the analysis image has one quarter as many pixels.

**2 — Difference.** Take the absolute difference of adjacent images. Unchanged stars cancel; moving stars and trails from either image can remain because the sign is lost.

**3 — Threshold.** Values above `diff_threshold` become 255; other values become 0 in a `uint8` mask.

**4 — ROI.** Take the pixelwise AND of the binary mask and the polygonal sky ROI mask to suppress pixels outside ROI.

**5 — Opening.** A 3×3 square structuring element removes isolated structures. Thick structures can survive; long but narrow trails can disappear.

**6 — Lines.** `HoughLinesP` returns segments. The image-wide Hough segment-length score is the sum of their lengths; overlapping segments may contribute more than once.

**7 — Contours.** For a contour with `A > min_area`, use a minimum-area enclosing rectangle. Compute `R = long_side / max(short_side, 1)` and skip zero-sided rectangles.

**8 — Decision.** Require `S >= min_line_score` over the whole mask AND at least one contour satisfying `A > min_area` and `R > min_aspect_ratio`. Save the current RAW and candidate debug image for human review. Lines are not assigned to that contour.

![Figure 2. Parameter setup: parallel calculations, then heuristics](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-02.png)

**Figure 2. Parameter setup: parallel calculations, then heuristics**

**1 — Inputs.** Resolve equivalent focal length, aperture, exposure and pixel pitch from metadata, supplied values, width/resolution or defaults.

**2 — Parallel calculations.** NPF supplies `(35N + 30p) / f` and an exposure overshoot ratio. A separate rotation/exposure/angular-scale calculation supplies the star-trail proxy.

**3 — Heuristics.** `diff_threshold`: base 5 plus ISO/exposure/overshoot factors, clipped to [3,25]. `min_area`: trail/focal/overshoot factors, clipped to [3,50]. `min_line_score`: `3 × trail_proxy × 0.6` plus factors, clipped to [30,200].

**4 — Interpretation.** The multiplier 3 is a tuning proxy, not a measured speed ratio. The code uses equivalent focal length; the usual simplified NPF convention uses actual focal length. Preserve explicit CLI threshold tokens and review estimated starting settings.

The CLI coordinates configuration and parameter setup; `MeteorDetectionPipeline` orchestrates plugins and processing. Parallel work is submitted as batches of adjacent frame pairs. See [[Technical Processing Overview|Technical Processing Overview]].

### 3.2 Preprocessing Stage

The default loader reads the RAW mosaic and averages 2×2 blocks. This directly yields a single-channel array; there is no separate color-channel conversion stage. ROI selection uses this analysis image. During detection, the ROI mask is applied after differencing and thresholding.

### 3.3 Detection Loop

For each adjacent pair: absolute difference → threshold → ROI masking → opening → Hough segment-length score → contour geometry → candidate decision. Worker completion order may differ from frame order. Saving a current file means its pair passed the test; it does not prove the transient was present only in that file.

### 3.4 Candidate Decision Rule

$$
S\ge S_{min}\quad\land\quad\exists c: A_c>A_{min} \land R_c>R_{min}.
$$

For a nondegenerate minimum-area enclosing rectangle,

$$
R_c=\frac{\max(w_c,h_c)}{\max(\min(w_c,h_c),1)}.
$$

The default aspect-ratio threshold is 3.0. The Hough segment-length score is computed over the entire filtered ROI mask. A frame pair is a candidate when this score meets its threshold and at least one contour passes both area and aspect-ratio tests. The line segments need not belong to that contour. Equality is accepted for Hough segment-length score, but rejected for area and aspect ratio.

# Part II: Extensibility Framework

## 4. Extension Requirements

### 4.1 Diverse Needs at Each Pipeline Phase

Input extensions could support FITS, processed images, or video-derived files. Detector extensions could use learned models, templates, or temporal information. Output extensions could store results in a database or notify another system. These are extension examples, not built-in capabilities. Continuous streams would also require adapting the file-oriented pipeline.

### 4.2 Design Principles

Loaders, detectors, and handlers communicate through explicit contracts. Registries resolve named plugins; discovery finds installed and local implementations. Hooks add filtering, transformation, or observations at defined boundaries. Plugins remain responsible for their own image-format and configuration requirements.

## 5. Plugin Architecture

### 5.1 Plugin Categories

![Figure 3. Plugin infrastructure](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-03.png)

**Figure 3. Plugin infrastructure**

**1 — Input.** `BaseInputLoader.load(filepath)` returns `InputContext`; `LoaderRegistry` selects the loader (default: `raw`).

**2 — Detector.** `BaseDetector.detect(context)` returns `DetectionResult`; `DetectorRegistry` selects the detector (default: `hough`).

**3 — Output.** `BaseOutputHandler.save_candidate(...)` returns `OutputResult`; `OutputHandlerRegistry` selects the handler (default: `file`).

Discovery checks built-ins, sorted entry points, then sorted local files. Runtime registrations override name lookup only in their own process. `MeteorDetectionPipeline` coordinates the named plugins and versioned contracts.

| Category | Base class | Registry | Default |
| --- | --- | --- | --- |
| Input | `BaseInputLoader` | `LoaderRegistry` | `RawImageLoader` (`raw`) |
| Detection | `BaseDetector` | `DetectorRegistry` | `HoughDetector` (`hough`) |
| Output | `BaseOutputHandler` | `OutputHandlerRegistry` | `FileOutputHandler` (`file`) |

The output handler copies source files and writes debug images. Progress persistence belongs to the pipeline and `ProgressManager`, not the file handler.

### 5.2 Data Contracts

![Figure 4. Data crosses explicit boundaries](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-04.png)

**Figure 4. Data crosses explicit boundaries**

**1 — Loader.** `InputContext` carries the image, filepath, metadata and loader information.

**2 — Detector.** Image pairs enter `DetectionContext`; `DetectionResult` carries candidate status, score, lines, aspect, metrics and extras.

**3 — Output bridge.** Pass the source path, filename, optional debug image and ROI polygon. Do not pass the entire `DetectionResult` to `save_candidate`.

**4 — Output.** `OutputResult` carries `saved`, output/debug paths and handler information.

**5 — Progress.** The pipeline's progress manager records pair outcomes and candidate details in progress JSON.

| Contract | Role |
| --- | --- |
| `InputContext` | Image, path, metadata, loader information |
| `DetectionContext` | Current/previous images, ROI, runtime parameters, metadata |
| `DetectionResult` | Candidate flag, score, lines, aspect ratio, debug image, metrics, extras |
| `OutputResult` | Saved flag, output/debug paths, handler information, metrics |
| `RuntimeParams` | Global parameters and per-detector overrides |
| `SortedDetection` | Lightweight frame-indexed record without images |

Contracts carry schema version 1. Schema normalizers accept the current version or a registered converter for a different version; unregistered versions fail. `ImageLike` describes NumPy, optional PyTorch, or PIL images, but does not make every plugin support every format. Output saving receives file paths and an optional debug image, rather than a `DetectionResult` directly.

### 5.3 Registry and Discovery

Discovery loads built-ins first, then entry points sorted by name, then files sorted by name in `~/.detect_meteors/{input,detector,output}_plugins/`. Later duplicates warn and are ignored. Runtime registration is a separate override map with precedence during lookup. Names are case-insensitive. `get()` returns a class, `create()` makes a configured instance, and `list_available()` lists names. Runtime registration is process-local. Parallel workers use the classes already selected by the main process.

## 6. Hook System

### 6.1 Purpose and Design

Hooks support file filtering, image transformation, score adjustment, and telemetry without replacing the core plugins. They execute in configured order. They are optional: an absent or empty hook list does not automatically enable every discovered hook.

### 6.2 Pipeline Hooks

![Figure 5. Hook insertion points and process boundaries](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-05.png)

**Figure 5. Hook insertion points and process boundaries**

**1 — Main-process setup.** `on_file_found` can keep or drop discovered files; ROI and parameters are prepared.

**2 — Pair processing.** Workers load and normalize the two `InputContext` objects, run `on_image_loaded`, build `DetectionContext`, detect, normalize `DetectionResult`, then run `on_detection_complete`.

**3 — Main-process output.** `on_detection_result` runs for every returned result. Candidates call `save_candidate`, `on_output_saved`, then `on_candidate_detected`; non-candidates skip saving. Record pair progress.

**4 — Batch completion.** Sort the completed batch by `frame_index`, run `on_batch_results_sorted`, then `on_batch_complete`. Parallel batches arrive in completion order.

**5 — Invocation end.** Run `on_pipeline_complete`, then `on_all_detections_sorted` on the final list sorted across completed batches. Merge aircraft extras into existing candidate details after persistence.

| Hook | Effect |
| --- | --- |
| `on_file_found(filepath)` | Keep/drop a file before loading |
| `on_image_loaded(context)` | Return an updated `InputContext` |
| `on_detection_complete(result, context)` | Return an updated `DetectionResult` |
| `on_output_saved(result)` | Observe the normalized `OutputResult` |
| `on_batch_results_sorted(detections)` | Annotate ordered results within a completed batch |
| `on_all_detections_sorted(detections)` | Analyze this run’s results in global frame order |

The last two hooks were added in v1.6.10 and run in the main process after output/progress recording. They do not retroactively change saved candidates. Parallel batches still arrive in completion order. See [[Hook System Architecture|Technical Processing Overview Hook System Architecture]].

### 6.3 Output Handler Lifecycle Hooks

`on_detection_result(context_dict, result, filepath)` observes each result; `on_candidate_detected(filename, saved, score, aspect_ratio)` follows candidate saving. `on_batch_complete(processed, detected, batch_size)` and `on_pipeline_complete(total_processed, total_detected, elapsed)` are also invoked by the current pipeline. Keep notification failures from masking processing results; the pipeline applies its hook error mode to lifecycle exceptions.

### 6.4 HookRegistry and Discovery

Hooks use entry-point group `detect_meteors.hook`, directory `~/.detect_meteors/hook_plugins/`, or runtime registration. `hook_error_mode="raise"` is the default and wraps failures in `MeteorHookError`; `"warn"` logs and continues. Choose the mode according to whether a failed transformation or analysis can be safely skipped.

In v1.6.12, invalid returns from image, detection-result, and sorted-result hooks follow this same policy. In `warn` mode, the next hook receives the last accepted value. In-place changes can still be visible. See [[Hook System Architecture|Technical Processing Overview Hook System Architecture]] for the accepted return types.

### 6.5 Pipeline Configuration

```yaml
schema_version: 1
target_folder: ./rawfiles
output_folder: ./candidates
debug_folder: ./debug_masks
params:
  diff_threshold: 8
  min_area: 10
  min_aspect_ratio: 3.0
input_loader_name: raw
detector_name: hough
output_handler_name: file
hooks:
  - name: aircraft_trail
    config: {}
hook_error_mode: raise
```

Load YAML or JSON with `--config pipeline.yaml` or `--config pipeline.json`. Since v1.6.12, the CLI accepts the top-level integer `schema_version: 1` and treats files without the key as version 1. Other explicit values raise `MeteorConfigError`. Explicit CLI options override file settings, and missing settings use built-in defaults.

Use `meteor_core.config_io.dump_pipeline_config(config, format="yaml")` or `format="json"` to produce versioned file text. `PipelineConfig.to_dict()` continues to return the in-memory settings shape. Pipeline file versions are independent of the application release, plugin payloads, progress JSON, and analysis reports. [Configuration implementation](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/config_io.py)

# Part III: Implementation and Evolution

## 7. Implementation Details

### 7.1 Parallel Processing

`ProcessPoolExecutor` distributes batches across processes. This permits concurrent Python execution across cores; decoding, disk I/O, process startup, and result transfer can limit speed. Automatic batch sizing is optional and estimates available-memory capacity; it cannot guarantee that paging never occurs.

With `spawn`, workers load the plugin classes and schema converters chosen by the main process. Each batch restores serialized loader and detector state and creates its pair hooks from the selected classes and settings. See [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]] for import and serialization requirements.

<a id="resume-capability"></a>

### 7.2 Resume Capability

`ProgressManager` stores JSON progress, parameters, ROI information, and result details. Writes use a temporary file and replacement; a SHA-256 parameter hash helps detect changed settings. Resume skips recorded filenames. This improves recovery from interruption but is not a guarantee of exactly-once processing, source-file identity, or full configuration equivalence.

An incompatible result from the detector raises `MeteorDetectorCompatibilityError` in sequential and parallel runs. The error identifies the detector, frame, and expected schema version. The failing pair stays unrecorded, while a valid non-candidate counts as processed. After fixing the detector or converter, rerun with the same progress file and detection settings, with resume enabled (the default). In parallel, other unrecorded pairs from the failed batch may also be retried.

If an older release already recorded an incompatible result as a non-candidate, use `--progress-file` with a new path to process that frame again and retain the original record. [Recovery instructions](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/RELEASE_NOTES_1.6.md#version-1612)

### 7.3 Maintainability and Deployment

Project configuration uses `pyproject.toml`. Development uses uv, Ruff, and ty (updated to 0.0.104 in v1.6.13); supported Python versions are 3.12 and 3.13. The developer guide covers interpreter setup in VS Code and PyCharm. The user interface supports English and Japanese. CLI locale → `DETECT_METEORS_LOCALE` → English determines language; the operating-system locale is not automatically selected. Logs and exception text generally remain English, while diagnostic-report labels can be localized.

### 7.4 Missed-Meteor Analysis and Session Replay (v1.6.11)

`meteor_core.analysis` reproduces detector-only decisions from original image pairs, effective parameters, and ROI. `meteor_core.tuning` generates budget-constrained proposals and compares sequences; `meteor_core.analysis_reports` exports evidence and an explicitly selected session configuration. Measurement and decision-threshold evaluation are separate, allowing reuse when measurement settings are unchanged. Normal candidate rules and plugin contracts are preserved.

`roi_polygon` and `enable_roi_selection` persist fixed ROI in configuration. Exported sessions use sequential processing and dedicated output paths, and start as separate normal runs. Parallel candidate-save and output-result normalization failures now propagate the original exception like sequential processing, without marking the failed candidate as processed. `hook_error_mode: warn` does not suppress persistence failures.

See [[Missed-Meteor Analysis and Parameter Tuning|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]] for the workflow and limitations.

### 7.5 Compatibility Baseline for 2.x

The 2.x roadmap uses the 1.x behavior of configuration files, plugin discovery and data contracts, hook order and scope, and error recovery as its compatibility baseline. Multi-detector chains and new pipeline stages are planned as opt-in features. [Roadmap](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/ROADMAP.md#1x-contract-to-preserve)

## 8. Version History

| Version | Features |
| --- | --- |
| 1.2.x | Temporal differencing and difference-threshold estimation |
| 1.3.x | Area and Hough segment-length score estimation |
| 1.4.x | EXIF and NPF-based heuristics |
| 1.5.0–1.5.3 | Sensor presets, medium format, fisheye estimates |
| 1.5.6–1.5.13 | Plugins, ABCs, registries, diagnostics, i18n |
| 1.6.0–1.6.1 | uv/Ruff, versioned dataclass contracts |
| 1.6.4–1.6.6 | Output lifecycle methods, pipeline configuration and hooks |
| 1.6.7–1.6.8 | Roadmap and supported Python clarification; ty and type fixes |
| 1.6.10 | Sorted hooks and aircraft annotations (1.6.9 skipped) |
| 1.6.11 | Missed-meteor analysis, budget-constrained parameter search, analysis/session export, save-error propagation fix |
| 1.6.12 | Versioned pipeline files, consistent worker plugin selection, detector error recovery, and hook return validation |
| 1.6.13 | Automated distribution builds and post-publication verification, plus NumPy and development tool updates |

## 9. Conclusion

Temporal differencing and geometric filters provide a practical way to shortlist transient trails. Metadata-based heuristics supply initial parameters, with empirical fallbacks when metadata is incomplete. These estimates have documented assumptions and still need review against the actual images. The plugin and hook architecture allows alternate detectors and analyses to be added without rewriting the default detector. ML inference and GPU acceleration remain possible extensions rather than demonstrated performance claims.

## References

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]
- [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]
- [[Hook System Architecture|Technical Processing Overview Hook System Architecture]]

- [docs/PLUGIN_AUTHOR_GUIDE.md](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/PLUGIN_AUTHOR_GUIDE.md)
- [Developer installation guide](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL_DEV.md)
- [docs/RELEASE_NOTES_1.5.md](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/RELEASE_NOTES_1.5.md)
- [docs/RELEASE_NOTES_1.6.md](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/RELEASE_NOTES_1.6.md)
- [meteor_core/detectors/hough_default.py](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/detectors/hough_default.py)
- [meteor_core/utils.py](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/utils.py)
- [meteor_core/pipeline.py](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/pipeline.py)

---

Last reviewed: 2026-11-16 · Software version: 1.6.13
