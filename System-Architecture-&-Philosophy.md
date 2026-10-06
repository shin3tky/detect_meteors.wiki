# Automated Meteor Detection via Temporal Differencing and Physics-Based Parameter Optimization

[[日本語|System Architecture & Philosophy (日本語)]]

Reviewed against v1.6.10 (source: `7625b0a`). Version numbers attached to features describe their introduction, not the current API contract.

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

Opening applies erosion followed by dilation using a 3×3 all-ones kernel:

$$
M_f=(M\ominus K)\oplus K.
$$

It removes isolated structures that cannot contain the kernel. A long but thin trail can also disappear; connectivity alone does not guarantee preservation.

### 2.4 Probabilistic Hough Transform

`cv2.HoughLinesP` returns line-segment endpoints. The detector sums their Euclidean lengths into a frame-level line score. Contour analysis separately computes the aspect ratio of a rotated minimum-area rectangle. Neither quantity is a calibrated probability, and overlapping segments can contribute repeatedly to the score.

### 2.5 NPF Rule and Physics-Based Optimization

The implemented simplified formula is

$$
t_{\mathrm{npf}}=\frac{35N+30 p}{f},
$$

where $N$ is f-number, $p$ is pixel pitch in μm, and $f$ is focal length in mm. The exposure-to-recommendation ratio is the overshoot factor. The program passes 35 mm-equivalent focal length and physical pixel pitch to this formula. This is the implementation convention; the usual simplified NPF formula uses actual lens focal length with physical pixel pitch. The values can therefore differ for crop and medium format sensors. Treat the output as a heuristic recommendation, not a calibrated exposure limit.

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

For equisolid projection, $r=2f\sin(\theta/2)$ and the radial angular scale is $dr/d\theta=f\cos(\theta/2)$. Here $r$ is a physical image radius and $\theta$ is measured in radians. The code approximates $\theta$ as a linear function of normalized radius and applies an inverse-cosine trail multiplier. This multiplier describes the code, not a physical proof that edge trails are longer: radial scale actually decreases toward the edge, and tangential scale differs. The option adjusts parameter estimates; it does not rectify the image or calibrate the lens.

### 2.6 Dynamic Threshold Determination

With `--auto-params`, a nonzero NPF recommendation selects metadata-based heuristics; otherwise estimation uses image samples. These are alternative paths, not successive refinements of the same threshold. Explicitly supplied detection thresholds are retained. Parameters are estimated near startup, rather than recalculated for every frame.

The empirical path takes the minimum of three integer noise estimates (`P98`, `mean + 1.5σ`, `3 × median`) and clamps to [3, 18]. Area estimation uses twice the 75 th percentile of selected bright-contour areas, at least the default 10, then clamps to [8, 50]. Line-score estimation uses 2.5% of the binned image diagonal, optionally scaled by focal length, then clamps to [40, 150].

The NPF path uses ISO, exposure, overshoot, focal length, and trail-length proxies. Its 3× star-trail multiplier is a tuning heuristic, not a physical meteor-to-star speed ratio.

## 3. System Architecture

### 3.1 Pipeline Overview

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 1: RAW loading and 2 x 2 averaging                                               │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Sensor mosaic                 Analysis image                                           │
│ R G R G                       a b                                                      │
│ G B G B    average blocks ->  c d                                                      │
│ R G R G                       uint16, one channel                                      │
│ G B G B                       1/4 as many pixels                                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 2: Absolute difference of adjacent frames (schematic pixels)                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Previous          Current           |current - previous|                               │
│ * . . . . .       * . . . . .         . . . . . .                                      │
│ . . . . . .       . # # # . .         . # # # . .                                      │
│ . . . . . .       . # # # . .         . # # # . .                                      │
│ . . . . . .       . # # # . .         . # # # . .                                      │
│ * unchanged star cancels; moving stars can leave residuals                             │
│ The sign is lost: a previous-frame trail also contributes                              │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 3: Threshold, then cast mask to uint8                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ D(x,y) > diff_threshold -> 255; otherwise -> 0                                         │
│ Intensity differences -> binary foreground                                             │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 4: Apply ROI mask                                                                │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Binary mask             Sky ROI polygon          Masked result                         │
│ +--------------+         /------------\          +--------------+                      │
│ |  ###         |        /     SKY      \         |  ###         |                      │
│ |   ###        |       /                \        |   ###        |                      │
│ |--------------|       ------------------        |--------------|                      │
│ | ##   ##      |          foreground             | . . . . . .  |                      │
│ +--------------+                                 +--------------+                      │
│ Binary mask AND ROI: keep sky pixels; exclude foreground (schematic)                   │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 5: Morphological opening (3 x 3 kernel)                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Before            Kernel            After (schematic)                                  │
│ . . . . . #       1 1 1             . . . . . .                                        │
│ . # # # . .       1 1 1             . # # # . .                                        │
│ . # # # . .       1 1 1             . # # # . .                                        │
│ . # # # . .                         . # # # . .                                        │
│ Isolated point removed; a sufficiently thick structure can remain                      │
│ Long but narrow trails can also disappear                                              │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 6: Probabilistic Hough line detection                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Binary foreground       Vote space (concept)      Returned segments                    │
│ . ### . . .             rho ^                    . / . . . .                           │
│ . . ### . .                 | . . . . .          . . / . . .                           │
│ . . . ### .                 | . . X . .          . . . / . .                           │
│                             +----------> theta   (x1,y1,x2,y2)                         │
│ X: a vote-space cell with line support; HoughLinesP returns segments                   │
│ Whole-mask score S = sum of returned segment lengths                                   │
│ Overlapping segments can contribute more than once                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 7: Contour geometry                                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Area A > min_area? -> rotated minimum-area rectangle                                   │
│           /-----------------/    long side                                             │
│          /-----------------/     short side                                            │
│ R = long_side / max(short_side, 1); skip zero-sided rectangles                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STAGE 8: Candidate decision                                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ S >= min_line_score  (score over the entire ROI mask)                                  │
│ AND at least ONE contour has:                                                          │
│     A > min_area AND R > min_aspect_ratio                                              │
│ YES -> current RAW + candidate debug image for human review                            │
│ NO  -> reject pair; line segments are not assigned to the contour                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 1. Detection pipeline: pixels to candidates**

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ RAW metadata + supplied sensor/lens values                                             │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Equivalent focal length f, aperture N, exposure t                                      │
│ Pixel pitch p: supplied / width-resolution / default                                   │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ TWO CALCULATIONS FROM THE SAME SETUP                                                   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ NPF: (35N + 30p) / f -> exposure recommendation                                        │
│      t / recommendation -> overshoot                                                   │
│ Star proxy: rotation x exposure x metadata pixels per degree                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ HEURISTIC PARAMETER SELECTION                                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ diff_threshold: base 5 + ISO/exposure/overshoot -> [3, 25]                             │
│ min_area: trail proxy + focal/overshoot -> [3, 50]                                     │
│ min_line_score: 3 x trail proxy x 0.6 + factors -> [30, 200]                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ INTERPRETATION                                                                         │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ 3 x is a tuning proxy, not a measured speed ratio                                      │
│ Code uses equivalent focal length; usual NPF uses actual focal                         │
│ Keep explicit CLI threshold tokens; otherwise allow estimation                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 2. Parameter setup: parallel calculations, then heuristics**

The CLI coordinates configuration and parameter setup; `MeteorDetectionPipeline` orchestrates plugins and processing. Parallel work is submitted as batches of adjacent frame pairs. See [[Technical Processing Overview|Technical Processing Overview]].

### 3.2 Preprocessing Stage

The default loader reads the RAW mosaic and averages 2×2 blocks. This directly yields a monochrome array; there is no separate color-channel conversion stage. ROI selection uses this analysis image. During detection, the ROI mask is applied after differencing and thresholding.

### 3.3 Detection Loop

For each adjacent pair: absolute difference → threshold → ROI masking → opening → Hough line score → contour geometry → candidate decision. Worker completion order may differ from frame order. Saving a current file means its pair passed the test; it does not prove the transient was present only in that file.

### 3.4 Candidate Classification

$$
S\ge S_{min}\quad\land\quad\exists c: A_c>A_{min} \land R_c>R_{min}.
$$

For a nondegenerate rotated rectangle,

$$
R_c=\frac{\max(w_c,h_c)}{\max(\min(w_c,h_c),1)}.
$$

The default aspect-ratio threshold is 3.0. The line score is computed over the entire filtered ROI mask. A frame pair is a candidate when this score meets its threshold and at least one contour passes both area and aspect-ratio tests. The line segments need not belong to that contour. Equality is accepted for line score, but rejected for area and aspect ratio.

# Part II: Extensibility Framework

## 4. Extension Requirements

### 4.1 Diverse Needs at Each Pipeline Phase

Input extensions could support FITS, processed images, or video-derived files. Detector extensions could use learned models, templates, or temporal information. Output extensions could store results in a database or notify another system. These are extension examples, not built-in capabilities. Continuous streams would also require adapting the file-oriented pipeline.

### 4.2 Design Principles

Loaders, detectors, and handlers communicate through explicit contracts. Registries resolve named plugins; discovery finds installed and local implementations. Hooks add filtering, transformation, or observations at defined boundaries. Plugins remain responsible for their own image-format and configuration requirements.

## 5. Plugin Architecture

### 5.1 Plugin Categories

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MeteorDetectionPipeline                                                                │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Named plugin selection + versioned contracts                                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
              ┌──────────────────────────────┴──────────────────────────────┐
              ▼                              ▼                              ▼
┌──────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────────────┐
│ INPUT                    │   │ DETECTOR                 │   │ OUTPUT                   │
├──────────────────────────┤   ├──────────────────────────┤   ├──────────────────────────┤
│ BaseInputLoader          │   │ BaseDetector             │   │ BaseOutputHandler        │
│ load(filepath)           │   │ detect(context)          │   │ save_candidate(...)      │
│ -> InputContext          │   │ -> DetectionResult       │   │ -> OutputResult          │
│ LoaderRegistry           │   │ DetectorRegistry         │   │ OutputHandlerRegistry    │
│ default: raw             │   │ default: hough           │   │ default: file            │
└──────────────────────────┘   └──────────────────────────┘   └──────────────────────────┘
              │                              │                              │
              └──────────────────────────────┬──────────────────────────────┘
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Discovery + lookup                                                                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Built-ins -> sorted entry points -> sorted local files                                 │
│ Runtime registrations override lookup, in their own process                            │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 3. Plugin infrastructure**

| Category | Base class | Registry | Default |
| --- | --- | --- | --- |
| Input | `BaseInputLoader` | `LoaderRegistry` | `RawImageLoader` (`raw`) |
| Detection | `BaseDetector` | `DetectorRegistry` | `HoughDetector` (`hough`) |
| Output | `BaseOutputHandler` | `OutputHandlerRegistry` | `FileOutputHandler` (`file`) |

The output handler copies source files and writes debug images. Progress persistence belongs to the pipeline and `ProgressManager`, not the file handler.

### 5.2 Data Contracts

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Loader                                                                                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ load(filepath) -> InputContext                                                         │
│ Image + filepath + metadata + loader information                                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Detector                                                                               │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ InputContext image pairs -> DetectionContext                                           │
│ detect(context) -> DetectionResult                                                     │
│ Candidate + score + lines + aspect + metrics + extras                                  │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Pipeline: output bridge                                                                │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Pass source path, filename, optional debug image and ROI polygon                       │
│ Do not pass the entire DetectionResult into save_candidate                             │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Output handler                                                                         │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ save_candidate(...) -> OutputResult                                                    │
│ saved + output/debug paths + handler information                                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Pipeline progress manager                                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Record pair outcome / candidate details in progress JSON                               │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 4. Data crosses explicit boundaries**

| Contract | Role |
| --- | --- |
| `InputContext` | Image, path, metadata, loader information |
| `DetectionContext` | Current/previous images, ROI, runtime parameters, metadata |
| `DetectionResult` | Candidate flag, score, lines, aspect ratio, debug image, metrics, extras |
| `OutputResult` | Saved flag, output/debug paths, handler information, metrics |
| `RuntimeParams` | Global parameters and per-detector overrides |
| `SortedDetection` | Lightweight frame-indexed record without images |

Contracts carry schema version 1. Normalizers accept the current version or a registered converter for a different version; unregistered versions fail. `ImageLike` describes NumPy, optional PyTorch, or PIL images, but does not make every plugin support every format. Output saving receives file paths and an optional debug image, rather than a `DetectionResult` directly.

### 5.3 Registry and Discovery

Discovery loads built-ins first, then entry points sorted by name, then files sorted by name in `~/.detect_meteors/{input,detector,output}_plugins/`. Later duplicates warn and are ignored. Runtime registration is a separate override map with precedence during lookup. Names are case-insensitive. `get()` returns a class, `create()` makes a configured instance, and `list_available()` lists names. Runtime registration is process-local; worker plugins should be discoverable.

## 6. Hook System

### 6.1 Purpose and Design

Hooks support file filtering, image transformation, score adjustment, and telemetry without replacing the core plugins. They execute in configured order. They are optional: an absent or empty hook list does not automatically enable every discovered hook.

### 6.2 Pipeline Hooks

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: discovery and setup                                                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Collect files -> on_file_found -> keep/drop                                            │
│ ROI selection and parameter setup                                                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PAIR PROCESSING (worker when parallel)                                                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Load current + previous -> normalize InputContext                                      │
│ on_image_loaded -> DetectionContext -> detector                                        │
│ Normalize DetectionResult -> on_detection_complete                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: output and progress                                                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ on_detection_result (every returned result)                                            │
│ is_candidate? YES -> save_candidate -> OutputResult                                    │
│                    -> on_output_saved -> on_candidate_detected                         │
│               NO  -> skip candidate saving                                             │
│ Record progress for the pair                                                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: completed batch                                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Sort this batch by frame_index -> on_batch_results_sorted                              │
│ on_batch_complete                                                                      │
│ Parallel batches arrive in completion order                                            │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: end of this invocation                                                   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ on_pipeline_complete -> on_all_detections_sorted                                       │
│ Final list is sorted across all completed batches                                      │
│ Merge aircraft extras into existing candidate details                                  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 5. Hook insertion points and process boundaries**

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

## 6.5 Pipeline Configuration

```yaml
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

Load with `--config pipeline.yaml`. Explicit CLI values take precedence over the configuration file; unspecified fields use built-in defaults. The example uses an available hook, rather than an unimplemented telemetry plugin.

# Part III: Implementation and Evolution

## 7. Implementation Details

### 7.1 Parallel Processing

`ProcessPoolExecutor` distributes batches across processes. This permits concurrent Python execution across cores; decoding, disk I/O, process startup, and result transfer can limit speed. Automatic batch sizing is optional and estimates available-memory capacity; it cannot guarantee that paging never occurs.

### 7.2 Resume Capability

`ProgressManager` stores JSON progress, parameters, ROI information, and result details. Writes use a temporary file and replacement; a SHA-256 parameter hash helps detect changed settings. Resume skips recorded filenames. This improves recovery from interruption but is not a guarantee of exactly-once processing, source-file identity, or full configuration equivalence.

### 7.3 Maintainability and Deployment

Project configuration uses `pyproject.toml`. Development uses uv, Ruff, and ty (introduced in v1.6.8); supported Python versions are 3.12 and 3.13. The user interface supports English and Japanese. CLI locale → `DETECT_METEORS_LOCALE` → English determines language; the operating-system locale is not automatically selected. Logs and exception text generally remain English, while diagnostic-report labels can be localized.

## 8. Version History

| Version | Features |
| --- | --- |
| 1.2.x | Temporal differencing and difference-threshold estimation |
| 1.3.x | Area and line-score estimation |
| 1.4.x | EXIF and NPF-based heuristics |
| 1.5.0–1.5.3 | Sensor presets, medium format, fisheye estimates |
| 1.5.6–1.5.13 | Plugins, ABCs, registries, diagnostics, i18 n |
| 1.6.0–1.6.1 | uv/Ruff, versioned dataclass contracts |
| 1.6.4–1.6.6 | Output lifecycle methods, pipeline configuration and hooks |
| 1.6.7–1.6.8 | Roadmap and supported Python clarification; ty and type fixes |
| 1.6.10 | Sorted hooks and aircraft annotations (1.6.9 skipped) |

## 9. Conclusion

Temporal differencing and geometric filters provide a practical way to shortlist transient trails. Metadata-based heuristics supply initial parameters, with empirical fallbacks when metadata is incomplete. These estimates have documented assumptions and still need review against the actual images. The plugin and hook architecture allows alternate detectors and analyses to be added without rewriting the default detector. ML inference and GPU acceleration remain possible extensions rather than demonstrated performance claims.

## References

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Physics‐Based Optimization (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]
- [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]
- [[Hook System Architecture|Technical Processing Overview Hook System Architecture]]

- [docs/PLUGIN_AUTHOR_GUIDE.md](https://github.com/shin3tky/detect_meteors/blob/7625b0a/docs/PLUGIN_AUTHOR_GUIDE.md)
- [docs/RELEASE_NOTES_1.5.md](https://github.com/shin3tky/detect_meteors/blob/7625b0a/docs/RELEASE_NOTES_1.5.md)
- [docs/RELEASE_NOTES_1.6.md](https://github.com/shin3tky/detect_meteors/blob/7625b0a/docs/RELEASE_NOTES_1.6.md)
- [meteor_core/detectors/hough_default.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/detectors/hough_default.py)
- [meteor_core/utils.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/utils.py)
- [meteor_core/pipeline.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/pipeline.py)

---

Last reviewed: 2026-10-06 · Software version: 1.6.10
