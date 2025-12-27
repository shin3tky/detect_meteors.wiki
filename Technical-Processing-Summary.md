# Automated Meteor Detection via Temporal Differencing and Physics-Based Parameter Optimization

## Abstract

This paper presents a robust computer vision pipeline designed for the automated detection of meteors in sequential RAW astronomical images. The system addresses the challenge of distinguishing transient linear phenomena from static stellar backgrounds and sensor noise. The core methodology utilizes temporal differencing, morphological operations, and the Probabilistic Hough Transform to isolate candidate streaks. A key contribution of this work is the implementation of a hybrid parameter optimization framework: it combines statistical analysis of image noise distributions (v1.3.1) with a physics-based model using the NPF Rule and EXIF metadata (v1.4.1). The v1.5.x series extends this foundation with sensor type presets for simplified configuration (v1.5.0), medium format support (v1.5.1), sensor override validation (v1.5.2), fisheye lens correction using equisolid angle projection (v1.5.3), and a modular plugin architecture for extensibility (v1.5.6–1.5.13). The v1.6.x series modernizes the development toolchain (v1.6.0), introduces schema versioning for plugin contracts along with multi-framework image support (v1.6.1), adds pipeline configuration files and CLI plugin selection (v1.6.5), and implements a comprehensive pipeline hook system with centralized HookRegistry (v1.6.6). This approach allows the system to dynamically adapt detection thresholds based on focal length, pixel pitch, exposure time, and lens characteristics, significantly improving precision across varying optical setups.

---

## 1. Introduction

The detection of meteors in astronomical survey data is traditionally hindered by the high volume of image data and the presence of noise sources such as satellites, aircraft, and cosmic rays. This software implements a sophisticated processing pipeline to identify meteor candidates from RAW sensor data.

The system evolves beyond simple thresholding by incorporating "Auto-Parameter Estimation" and "Scientific Optimization." By leveraging the NPF Rule and analyzing star trail physics, the algorithm distinguishes between Earth-rotation-induced star movement and actual meteor trajectories, ensuring high detection sensitivity while minimizing false positives. The v1.5.x series introduced a plugin architecture that enables customization of input loaders, detection algorithms, and output handlers, facilitating integration with diverse imaging systems and workflows. The v1.6.x series further enhances this architecture with schema versioning, multi-framework image type support, pipeline configuration files, and a comprehensive hook system for pipeline extensibility, preparing the foundation for ML-based detector plugins and advanced telemetry.

---

## 2. System Architecture

The processing pipeline is designed for high-throughput batch processing using parallel computation. The following diagram illustrates the complete data flow from RAW input through candidate classification.

### 2.1 Pipeline Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        DETECT METEORS CLI v1.6.6                                │
│                     Automated Meteor Detection Pipeline                         │
└─────────────────────────────────────────────────────────────────────────────────┘

    ┌─────────────┐
    │  RAW Files  │  Input Directory (e.g., rawfiles/)
    │  (Bayer)    │
    └──────┬──────┘
           │
           ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│  ┌────────────────────────────────────────────────────────────────────────────┐  │
│  │                    INPUT LOADER [Plugin: RawImageLoader]                   │  │
│  │  ┌─────────────┐   ┌─────────────────┐   ┌──────────────────────────────┐  │  │
│  │  │ Load RAW    │──▶│  2×2 Binning    │──▶│  Monochrome Conversion       │  │  │
│  │  │ (rawpy)     │   │  SNR: ×2        │   │  Memory: -75%                │  │  │
│  │  └─────────────┘   └─────────────────┘   └──────────────────────────────┘  │  │
│  └────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│  ┌────────────────────────────────────────────────────────────────────────────┐  │
│  │                         EXIF METADATA EXTRACTION                           │  │
│  │  ┌─────────────┐   ┌─────────────────┐   ┌──────────────────────────────┐  │  │
│  │  │ Focal Length│   │ Aperture (f/N)  │   │ Exposure Time (s)            │  │  │
│  │  │ ISO Speed   │   │ Sensor Size     │   │ Pixel Pitch (μm)             │  │  │
│  │  └──────┬──────┘   └────────┬────────┘   └──────────────┬───────────────┘  │  │
│  └─────────┼───────────────────┼───────────────────────────┼──────────────────┘  │
│            └───────────────────┴───────────────────────────┘                     │
│                                    │                                             │
│                                    ▼                                             │
│  ┌────────────────────────────────────────────────────────────────────────────┐  │
│  │                    PARAMETER OPTIMIZATION ENGINE                           │  │
│  │                                                                            │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │                    NPF Rule Calculation                          │     │  │
│  │   │                                                                  │     │  │
│  │   │             t_npf = (35N + 30p) / f_eff                          │     │  │
│  │   │                                                                  │     │  │
│  │   │   where: N = aperture, p = pixel pitch, f_eff = focal length     │     │  │
│  │   │          For fisheye: f_eff = f × cos(θ/2) at image edge         │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  │                                                                            │  │
│  │   ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────┐     │  │
│  │   │  diff_threshold  │  │    min_area      │  │   min_line_score     │     │  │
│  │   │  (noise floor)   │  │  (star size)     │  │  (trail length)      │     │  │
│  │   └──────────────────┘  └──────────────────┘  └──────────────────────┘     │  │
│  └────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
│                                    │                                             │
│                                    ▼                                             │
│  ┌────────────────────────────────────────────────────────────────────────────┐  │
│  │                           ROI SELECTION                                    │  │
│  │                  (Exclude terrestrial foreground)                          │  │
│  └────────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                    DETECTION LOOP (Parallel Processing)                          │
│  ┌────────────────────────────────────────────────────────────────────────────┐  │
│  │  For each consecutive frame pair (I_t, I_{t-1}):                           │  │
│  │                                                                            │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │ TEMPORAL DIFFERENCING                                            │     │  │
│  │   │                                                                  │     │  │
│  │   │   D(x,y) = |I_t(x,y) - I_{t-1}(x,y)|                             │     │  │
│  │   │                                                                  │     │  │
│  │   │   → Nullifies static stars, isolates transient objects           │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  │                              │                                             │  │
│  │                              ▼                                             │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │ THRESHOLDING & MORPHOLOGICAL OPERATIONS                          │     │  │
│  │   │                                                                  │     │  │
│  │   │   Binary mask: D(x,y) > τ                                        │     │  │
│  │   │   Opening: Erosion(3×3) → Dilation(3×3)                          │     │  │
│  │   │                                                                  │     │  │
│  │   │   → Removes isolated thermal noise pixels                        │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  │                              │                                             │  │
│  │                              ▼                                             │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │ DETECTOR [Plugin: HoughDetector]                                 │     │  │
│  │   │                                                                  │     │  │
│  │   │   Probabilistic Hough Transform                                  │     │  │
│  │   │   → Detects linear structures (meteor trails)                    │     │  │
│  │   │   → Calculates line_score (total detected length)                │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  │                              │                                             │  │
│  │                              ▼                                             │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │ CANDIDATE CLASSIFICATION                                         │     │  │
│  │   │                                                                  │     │  │
│  │   │   Accept if: (line_score > S_min) AND (aspect_ratio > R_min)     │     │  │
│  │   │                                                                  │     │  │
│  │   │   → Rejects: bright stars (R≈1), noise clusters (low S)          │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  └────────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                    OUTPUT HANDLER [Plugin: FileOutputHandler]                    │
│  ┌───────────────────┐  ┌───────────────────┐  ┌───────────────────────────────┐ │
│  │  Candidate Images │  │   Debug Masks     │  │   Progress JSON               │ │
│  │  (candidates/)    │  │   (debug/)        │  │   (Resumable Processing)      │ │
│  └───────────────────┘  └───────────────────┘  └───────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Preprocessing and Binning

To maximize signal-to-noise ratio (SNR) and reduce memory footprint, RAW images are processed directly from the Bayer filter array. A 2×2 binning algorithm averages adjacent Green, Red, and Blue pixels into a single monochrome value:

$$P_{binned}(i,j) = \frac{1}{4} \sum_{k=0}^{1}\sum_{l=0}^{1} P_{raw}(2i+k, 2j+l)$$

This operation reduces Gaussian noise by a factor of 2 and decreases memory usage by 75%.

### 2.3 Temporal Differencing and ROI

The core detection mechanism relies on frame-to-frame subtraction. For consecutive images $I_t$ and $I_{t-1}$, the difference map $D$ is calculated as:

$$D(x,y) = |I_t(x,y) - I_{t-1}(x,y)|$$

This effectively nullifies static stars, leaving only transient objects. A Region of Interest (ROI) mask is applied via bitwise operations to exclude terrestrial foregrounds such as trees, buildings, and horizon features.

### 2.4 Feature Extraction

Binary masks are generated from difference images and subjected to morphological opening (erosion followed by dilation) using a 3×3 kernel to remove isolated thermal noise. The Probabilistic Hough Transform is then employed to detect linear structures characteristic of meteor trails.

---

## 3. Physics-Based Parameter Optimization

A significant innovation in software version 1.4.1 is the transition from empirical constants to scientifically grounded parameter selection. The v1.5.x series further extends this foundation with sensor presets, fisheye lens correction, and plugin-based extensibility.

### 3.1 The NPF Rule Integration

To validate shooting conditions, the system implements the NPF Rule. The recommended maximum exposure time $t_{npf}$ is calculated as:

$$t_{npf} = \frac{35N + 30p}{f}$$

where $N$ is the aperture f-number, $p$ is the pixel pitch in micrometers, and $f$ is the focal length in millimeters. The system extracts these values from EXIF metadata to assess if star trailing will interfere with detection, calculating an "overshoot factor" to adjust sensitivity thresholds dynamically.

### 3.2 Sensor Type Presets (v1.5.0+)

To simplify configuration, the system provides unified sensor presets that automatically set focal factor, sensor width, and pixel pitch based on the camera's sensor format:

| Sensor Type | Sensor Width | Crop Factor | Pixel Pitch |
|-------------|--------------|-------------|-------------|
| 1INCH       | 13.2 mm      | 2.7×        | 2.4 μm      |
| MFT         | 17.3 mm      | 2.0×        | 3.3 μm      |
| APS-C       | 23.5 mm      | 1.5×        | 3.9 μm      |
| APS-C_CANON | 22.3 mm      | 1.6×        | 4.1 μm      |
| APS-H       | 28.7 mm      | 1.3×        | 5.2 μm      |
| FF          | 36.0 mm      | 1.0×        | 4.3 μm      |
| MF44X33     | 43.8 mm      | 0.79×       | 3.76 μm     |
| MF54X40     | 53.4 mm      | 0.64×       | 4.6 μm      |

Medium format support (MF44X33, MF54X40) was added in v1.5.1 to accommodate professional camera systems from Fujifilm GFX, Pentax 645, and Hasselblad lines. Individual CLI parameters can override preset values when needed, with automatic validation warnings for significant deviations (v1.5.2).

### 3.3 Fisheye Lens Correction (v1.5.3)

For fisheye lenses using equisolid angle projection, the effective focal length varies across the image plane. The projection formula relates image radius to field angle:

$$r = 2f \cdot \sin\left(\frac{\theta}{2}\right)$$

Consequently, the effective focal length at any point is:

$$f_{eff}(r) = f_{nominal} \times \cos\left(\frac{\theta}{2}\right)$$

where $\theta = 2 \times \arcsin\left(\frac{r}{2f}\right)$ for image radius $r$. At the image edge ($\theta = 90°$), the effective focal length reduces to approximately $0.707 \times f_{nominal}$. The NPF calculation uses this edge value for conservative recommendations, and star trail estimation accounts for the ~1.414× longer trails at image corners compared to the center.

### 3.4 Dynamic Thresholding

Detection thresholds are optimized using three distinct strategies that adapt to the specific optical and sensor characteristics:

**Difference Threshold (τ):** Rather than employing a fixed value, τ is estimated by analyzing the pixel intensity distribution of the sky background. The system calculates the 98th percentile of frame differences ($P_{98}$) to account for the peaked (leptokurtic) nature of night sky noise, setting $τ = \min(P_{98}, \mu + 1.5\sigma)$. In v1.4.1, this is further refined by ISO sensitivity and NPF compliance, increasing the threshold logarithmically as ISO doubles from a baseline of 800.

**Minimum Area Estimation:** To distinguish meteors from noise, the system analyzes the size distribution of stars in the image. It calculates the 75th percentile of star areas and applies a multiplier (default 2.0) to account for motion blur, ensuring the minimum area threshold adapts to the specific focus and resolution of the optical system.

**Line Score Optimization:** Using the focal length $f$, the system differentiates between star trails (caused by Earth's rotation) and meteor trails. The expected star trail length $L_{star}$ is modeled based on the sidereal rotation rate (0.00417°/s). Since meteors typically exhibit angular velocities approximately 3× faster than stars, the minimum line score threshold is dynamically set to $0.6 \times (3 \times L_{star})$.

---

## 4. Candidate Classification

Final classification relies on geometric properties derived from contour analysis to distinguish genuine meteor trails from artifacts and noise.

### 4.1 Scoring Metrics

Candidates are validated using a dual-criterion logic:

**Line Score (S):** The summation of lengths of all linear segments detected by the Hough transform, measured in pixels. Higher values indicate longer, more coherent linear structures.

**Aspect Ratio (R):** Derived from the minimum area bounding rectangle of the contour. Meteor trails exhibit elongated shapes with R >> 1, while stellar profiles and noise clusters tend toward circular shapes with R ≈ 1.

### 4.2 Decision Logic

A candidate is accepted only if both criteria are satisfied:

$$(S > S_{min}) \land (R > R_{min})$$

where $R_{min}$ is typically 3.0. This dual-criterion approach effectively rejects bright stars (which may have high $S$ but $R \approx 1$) and random noise clusters (which lack the linear structure necessary for high $S$).

---

## 5. Plugin and Hook Architecture (v1.5.6–v1.6.6)

Version 1.5.6 introduces a modular plugin architecture designed to accommodate diverse imaging systems and workflows. The v1.6.x series extends this with pipeline hook integration (v1.6.6), configuration file support (v1.6.5), and schema versioning (v1.6.1), targeting the v2.0 stable release.

### 5.1 Architecture Overview

The plugin system is designed with **loose coupling** between three distinct processing layers (Input, Detection, Output), each communicating through well-defined data contracts. Version 1.6.6 adds a **pipeline hook system** that enables cross-cutting concerns such as telemetry, filtering, and transformation without modifying core plugin logic.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                      Plugin + Hook Architecture (v1.6.6)                        │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│   ┌───────────────────┐   ┌───────────────────┐   ┌───────────────────┐         │
│   │   Input Layer     │   │  Detection Layer  │   │   Output Layer    │         │
│   │  (Input Loaders)  │──▶│    (Detectors)    │──▶│ (Output Handlers) │         │
│   └───────────────────┘   └───────────────────┘   └───────────────────┘         │
│           │                        │                        │                   │
│           ▼                        ▼                        ▼                   │
│    ┌─────────────┐         ┌───────────────┐        ┌─────────────┐             │
│    │InputContext │         │DetectionResult│        │OutputResult │             │
│    └─────────────┘         └───────────────┘        └─────────────┘             │
│                                                                                 │
│  ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─    │
│                                                                                 │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                    HOOK SYSTEM (v1.6.6)                                 │   │
│   │                                                                         │   │
│   │   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────────┐   │   │
│   │   │  HookRegistry   │   │ Pipeline Hooks  │   │ Output Handler      │   │   │
│   │   │  (discovery)    │   │ (4 hook points) │   │ Lifecycle Hooks     │   │   │
│   │   └─────────────────┘   └─────────────────┘   └─────────────────────┘   │   │
│   │                                                                         │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
│  ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─    │
│                                                                                 │
│   ┌─────────────────────────────────────────────────────────────────────────┐   │
│   │                    REGISTRIES & DISCOVERY                               │   │
│   │                                                                         │   │
│   │   ┌───────────────┐  ┌────────────────┐  ┌────────────────────────┐     │   │
│   │   │LoaderRegistry │  │DetectorRegistry│  │OutputHandlerRegistry   │     │   │
│   │   │(case-insens.) │  │(case-insens.)  │  │(case-insens.)          │     │   │
│   │   └───────────────┘  └────────────────┘  └────────────────────────┘     │   │
│   │                                                                         │   │
│   │   Discovery: Entry points | Plugin directories | Built-in | Runtime     │   │
│   └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Plugin Categories

The system defines three plugin categories, each implemented as Abstract Base Classes (migrated from Protocol-based interfaces in v1.5.10):

**Input Loaders:** Handle various image sources including RAW files, video frames, and pre-processed images. The default `RawImageLoader` processes Bayer-pattern RAW files using the rawpy library. Input loaders return an `InputContext` containing the loaded image data and metadata.

**Detectors:** Implement meteor detection algorithms. The default `HoughDetector` uses the Probabilistic Hough Transform, but the architecture supports alternative approaches such as machine learning-based detectors. Detectors receive a `DetectionContext` (image pair + parameters) and return a `DetectionResult`.

**Output Handlers:** Manage result persistence including file output, database storage, and custom logging. The default `FileOutputHandler` writes candidate images and maintains progress state. Output handlers return an `OutputResult` and may implement lifecycle hooks for real-time notifications.

### 5.3 Pipeline Flow with Hook Insertion Points

The following diagram illustrates the complete detection pipeline with hook insertion points. Hooks (introduced in v1.6.6) allow external code to filter, transform, or observe data at key stages without modifying core plugin logic:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                 Detection Pipeline with Hook Insertion Points                │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐            │
│  │ 1. Initialize│───▶│ 2. Collect   │───▶│ 3. ROI Selection     │            │
│  │    Pipeline  │    │    Files     │    │    (if enabled)      │            │
│  └──────────────┘    └──────────────┘    └──────────────────────┘            │
│         │                  │                      │                          │
│         │                  ▼                      ▼                          │
│         │    ┌──────────────────────┐   ┌──────────────────────┐             │
│         │    │ HOOK: on_file_found  │   │ 4. Process Batches   │             │
│         │    │ Filter files before  │   │    (parallel/seq)    │             │
│         │    │ loading              │   └──────────────────────┘             │
│         │    └──────────────────────┘            │                           │
│         │                                        ▼                           │
│         │                            ┌─────────────────────────────┐         │
│         │                            │      INPUT LOADER           │         │
│         │                            │   load(filepath) → context  │         │
│         │                            └─────────────────────────────┘         │
│         │                                        │                           │
│         │                                        ▼                           │
│         │                            ┌─────────────────────────────┐         │
│         │                            │ HOOK: on_image_loaded       │         │
│         │                            │ Transform image/metadata    │         │
│         │                            └─────────────────────────────┘         │
│         │                                        │                           │
│         │                                        ▼                           │
│         │                            ┌─────────────────────────────┐         │
│         │                            │       DETECTOR              │         │
│         │                            │   detect(ctx) → result      │         │
│         │                            └─────────────────────────────┘         │
│         │                                        │                           │
│         │                                        ▼                           │
│         │                            ┌─────────────────────────────┐         │
│         │                            │ HOOK: on_detection_complete │         │
│         │                            │ Adjust score/candidate flag │         │
│         │                            └─────────────────────────────┘         │
│         │                                        │                           │
│         │                                        ▼                           │
│         │                            ┌─────────────────────────────┐         │
│         │                            │     OUTPUT HANDLER          │         │
│         │                            │   save_candidate() → result │         │
│         │                            └─────────────────────────────┘         │
│         │                                        │                           │
│         │                                        ▼                           │
│         │                            ┌─────────────────────────────┐         │
│         │                            │ HOOK: on_output_saved       │         │
│         │                            │ Telemetry/notifications     │         │
│         │                            └─────────────────────────────┘         │
│         │                                        │                           │
│         │                                        ▼                           │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐            │
│  │ 6. Finalize  │◀───│ 5. Save      │◀───│ Results              │            │
│  │    & Report  │    │    Results   │    └──────────────────────┘            │
│  └──────────────┘    └──────────────┘                                        │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 5.4 Hook System (v1.6.6)

Version 1.6.6 introduces a comprehensive pipeline hook system managed through a centralized `HookRegistry`. Hooks enable cross-cutting functionality—such as filtering, transformation, and telemetry—without modifying core plugin logic.

#### 5.4.1 Pipeline Hooks

The pipeline invokes four hook points during processing:

| Hook | Signature | Invocation Point | Use Case |
|------|-----------|------------------|----------|
| `on_file_found` | `(filepath: str) -> bool` | After file collection | Filter/exclude files before loading |
| `on_image_loaded` | `(context: InputContext) -> InputContext` | After InputContext normalized | Transform image/metadata |
| `on_detection_complete` | `(result, context) -> DetectionResult` | After detector returns | Adjust score/candidate flag |
| `on_output_saved` | `(result: OutputResult) -> None` | After output handler returns | Telemetry/metrics collection |

#### 5.4.2 Output Handler Lifecycle Hooks

Output Handlers may additionally implement lifecycle hooks for per-frame and pipeline-level events:

| Hook | Signature | Status | Use Case |
|------|-----------|--------|----------|
| `on_detection_result` | `(context, result, filepath) -> None` | Invoked | Per-frame inspection, logging |
| `on_candidate_detected` | `(filename, saved, score, aspect_ratio) -> None` | Invoked | Real-time notifications |
| `on_batch_complete` | `(processed, detected, batch_size) -> None` | Reserved | Progress reporting (v2.0) |
| `on_pipeline_complete` | `(total_processed, total_detected, elapsed) -> None` | Reserved | Final summary (v2.0) |

#### 5.4.3 HookRegistry and Discovery

Hooks are discovered through the standard plugin discovery mechanisms:

- **Entry points:** Register under `detect_meteors.hook` entry point group
- **Plugin directories:** Place hook classes in `~/.detect_meteors/hook_plugins/`
- **Runtime registration:** `HookRegistry.register(MyHook)` for tests/single-process runs

**Multiprocessing Note:** Runtime registration is single-process only. For production with `num_workers > 1`, use discovery mechanisms (entry points or plugin directories).

#### 5.4.4 Hook Error Handling

The `hook_error_mode` parameter in `PipelineConfig` controls error handling:
- `"raise"` (default): Exceptions propagate and halt processing
- `"warn"`: Log warnings and continue processing (recommended for production)

### 5.5 Data Contracts

Each processing layer communicates through well-defined dataclasses. All contracts include a `schema_version` field (currently version 1) for forward-compatible evolution:

| Dataclass | Purpose | Key Fields | Schema Version |
|-----------|---------|------------|----------------|
| `InputContext` | Loader output | `image_data`, `filepath`, `metadata`, `loader_info` | 1 |
| `DetectionContext` | Detector input | `current_image`, `previous_image`, `roi_mask`, `runtime_params`, `metadata` | 1 |
| `DetectionResult` | Detector output | `is_candidate`, `score`, `lines`, `aspect_ratio`, `debug_image`, `metrics`, `extras` | 1 |
| `OutputResult` | Handler output | `saved`, `output_path`, `debug_path`, `handler_info`, `metrics` | 1 |
| `RuntimeParams` | Parameter bundle | `global_params`, `detector` (per-plugin overrides) | 1 |

**ImageLike Type Alias (v1.6.1):** Supports multiple image frameworks for ML-based detector integration:

```python
ImageLike = Union[np.ndarray, torch.Tensor, PIL.Image.Image]
```

**DetectionResult Enhancements (v1.6.1):**
- `metrics` field for standardized detector diagnostics (`duration_ms`, `num_contours`, `mask_area`, `hough_votes`)
- `extras` field for detector-specific data (bounding boxes, polygons, masks)
- `to_dict()` method for JSON serialization support

### 5.6 Registry System (v1.5.11)

Plugin registries provide case-insensitive lookup and automatic discovery. Names like "raw", "RAW", and "Raw" all resolve to the same loader, improving usability and reducing configuration errors.

**Registry Operations:**
- `Registry.register(cls)` — Register a plugin class
- `Registry.get(name)` — Get plugin class by name (case-insensitive)
- `Registry.create(name, config)` — Create configured instance
- `Registry.create_default()` — Create with zero-arg ConfigType defaults
- `Registry.list_available()` — List registered plugin names
- `Registry.discover()` — Trigger discovery (automatic on first use)

**Discovery Order (duplicates warn but don't overwrite):**
1. Built-in plugins (RawImageLoader, HoughDetector, FileOutputHandler)
2. Entry points (sorted alphabetically)
3. Plugin directories (sorted alphabetically)
4. Runtime registrations via `Registry.register()`

### 5.7 Schema Versioning and Normalization (v1.6.1)

Schema versioning enables gradual migration of plugins without breaking changes. The pipeline normalizes data contracts immediately after plugin methods return:

| Dataclass | normalize function | converter registration |
|-----------|-------------------|------------------------|
| `InputContext` | `normalize_input_context()` | `register_input_context_converter()` |
| `DetectionContext` | `normalize_detection_context()` | `register_detection_context_converter()` |
| `DetectionResult` | `normalize_detection_result()` | `register_detection_result_converter()` |
| `OutputResult` | `normalize_output_result()` | `register_output_result_converter()` |

**Normalization Flow:**
1. Plugin returns a dataclass instance with its implemented `schema_version`
2. Pipeline calls the appropriate `normalize_*()` function
3. If version matches current, instance passes through unchanged
4. If version is older, registered converters upgrade the instance
5. If no converter exists for an older version, pipeline raises an error

### 5.8 Pipeline Configuration (v1.6.5)

Version 1.6.5 enables complete pipeline configuration through YAML/JSON files and CLI arguments, providing flexible deployment options.

#### 5.8.1 Configuration Files

```yaml
# pipeline.yaml
target_folder: ./rawfiles
output_folder: ./candidates
debug_folder: ./debug_masks

params:
  diff_threshold: 8
  min_area: 10
  min_aspect_ratio: 3.0

# Plugin selection
input_loader_name: raw
input_loader_config:
  binning: 1
  normalize: true

detector_name: hough
detector_config:
  use_probabilistic: true

output_handler_name: file
output_handler_config:
  overwrite: false

# Hook configuration (v1.6.6)
hooks:
  - name: telemetry_hook
    config:
      endpoint: https://metrics.example.com
```

#### 5.8.2 CLI Plugin Selection

```bash
# Select plugins by name
python detect_meteors_cli.py \
    --config pipeline.yaml \
    --input-loader raw \
    --detector hough \
    --output-handler file

# Override config with CLI arguments
python detect_meteors_cli.py \
    --config pipeline.yaml \
    --detector-config '{"use_probabilistic": true}'
```

#### 5.8.3 Configuration Precedence

When multiple sources provide configuration (highest to lowest):

1. CLI arguments (`--detector`, `--detector-config`, etc.)
2. Configuration file (`--config pipeline.yaml`)
3. Built-in defaults

---

## 6. Internationalization (v1.5.13)

Version 1.5.13 introduces internationalization (i18n) support, enabling multilingual user interfaces while maintaining English for system-level output.

### 6.1 Localization Policy

The system distinguishes between user-facing messages and technical output:

| Category            | Language Policy        | Examples                           |
|---------------------|------------------------|------------------------------------|
| UI/UX Messages      | Localized              | Progress, prompts, confirmations   |
| System Output       | English (invariant)    | Logs, debug info, exceptions       |
| File Names          | ASCII (portable)       | Output files, progress.json        |
| Technical Terms     | English (untranslated) | "NPF Rule", "Hough Transform"      |

### 6.2 Implementation

Locale selection follows a precedence order: CLI option (`--locale`) → environment variable (`DETECT_METEORS_LOCALE`) → system default. Message catalogs use YAML format with ICU-style plural rules for proper grammatical handling across languages.

```yaml
# Example: meteor_core/locales/en/messages.yaml
detection:
  found_candidates: "{count, plural, one {Found # candidate} other {Found # candidates}}"
```

Currently supported locales: English (en), Japanese (ja).

---

## 7. Implementation and Performance

### 7.1 Parallel Batch Processing

The system utilizes a `ProcessPoolExecutor` to distribute image batches across available CPU cores, bypassing the Python Global Interpreter Lock (GIL). Memory usage is dynamically managed by estimating the footprint of RAW buffers and difference arrays, preventing paging on limited-RAM systems.

### 7.2 Resume Capability

To support long-duration processing, the system maintains an atomic JSON progress file containing a SHA-256 hash of the processing parameters. This ensures that processing can be interrupted and resumed without data loss or parameter inconsistency. Version 1.5.13 adds progress file normalization helpers for cross-platform compatibility.

### 7.3 Code Quality and Development Toolchain

The codebase follows modern Python standards with comprehensive tooling:

**v1.5.8–1.5.9:** Introduced flake8 linting, Black formatting, and pre-commit hooks. Configuration follows PEP 621 standards using `pyproject.toml` for project metadata and build system configuration.

**v1.6.0 (Toolchain Modernization):** Migrated from pip/black/flake8 to uv/ruff for faster, unified development workflow:
- **uv**: Rust-based Python package manager (10-100× faster than pip)
- **Ruff**: Rust-based linter and formatter replacing both Black and flake8
- Unified configuration in `pyproject.toml` (removed `.flake8`)
- Updated `.pre-commit-config.yaml` to use local Ruff hooks
- Simplified developer setup: `uv sync --all-extras` installs everything

---

## 8. Version History

The following table summarizes major features introduced in each version:

| Version | Date       | Key Features                                                        |
|---------|------------|---------------------------------------------------------------------|
| 1.5.0   | 2025-11-29 | Sensor type presets for simplified NPF configuration                |
| 1.5.1   | 2025-11-30 | Medium format sensor support (MF44X33, MF54X40)                     |
| 1.5.2   | 2025-12-01 | Sensor override validation with automatic warnings                  |
| 1.5.3   | 2025-12-02 | Fisheye lens correction (equisolid angle projection)                |
| 1.5.4   | 2025-12-03 | ROI display improvement, NOTICE document                            |
| 1.5.5   | 2025-12-05 | Code architecture refactoring, meteor_core package                  |
| 1.5.6   | 2025-12-07 | Plugin architecture design (inputs/outputs/detectors)               |
| 1.5.7   | 2025-12-08 | Progress metadata enrichment (params, ROI, processing_params)       |
| 1.5.8   | 2025-12-09 | Code quality improvements (flake8, Black, pre-commit)               |
| 1.5.9   | 2025-12-10 | PEP 621 project configuration (pyproject.toml)                      |
| 1.5.10  | 2025-12-11 | Protocol → ABC migration for plugin architecture                    |
| 1.5.11  | 2025-12-15 | Case-insensitive registry lookup, plugin directory standardization  |
| 1.5.12  | 2025-12-18 | Custom exception hierarchy, diagnostic reporting, structured logging|
| 1.5.13  | 2025-12-19 | Internationalization (i18n) with English/Japanese support           |
| 1.6.0   | 2025-12-21 | Development toolchain modernization (uv/ruff)                       |
| 1.6.1   | 2025-12-22 | Schema versioning, ImageLike type, DetectionResult metrics          |
| 1.6.5   | 2025-12-24 | Pipeline configuration files (YAML/JSON), CLI plugin selection      |
| 1.6.6   | 2025-12-27 | Pipeline hook system, HookRegistry for centralized hook management  |

---

## 9. Conclusion

The presented software (v1.6.6) offers a scientifically rigorous approach to automated meteor detection. By integrating EXIF metadata, the NPF rule, sensor type presets, and fisheye lens correction, the system moves beyond arbitrary thresholding, adapting its detection logic to the physical reality of the optical setup. The equisolid angle projection compensation enables accurate detection even with ultra-wide fisheye lenses commonly used for meteor shower observation.

The modular plugin architecture introduced in v1.5.6 and refined through v1.6.6 provides extensibility for diverse imaging systems, from consumer cameras to professional medium format systems. Schema versioning and multi-framework image support (v1.6.1) prepare the architecture for ML-based detector integration. The comprehensive hook system (v1.6.6) enables telemetry, filtering, and transformation capabilities without modifying core detection logic. Pipeline configuration files and CLI plugin selection (v1.6.5) provide flexible deployment options. Internationalization support (v1.5.13) enhances accessibility for a global user base while maintaining system integrity through consistent technical output. The modernized development toolchain (v1.6.0) improves contributor experience with faster dependency management and unified code quality tools.

Future development targets the v2.0 stable release, which will include batch/pipeline-level hooks (`on_batch_complete`, `on_pipeline_complete`), machine learning integration for transient event classification, and potential GPU acceleration for real-time processing capabilities.

---

## References

For detailed technical documentation, consult the following resources:

1. [[Technical Processing Overview]] — Complete algorithm documentation
2. [[Technical Processing Overview v1.3 Additions]] — Auto-parameter estimation methodology
3. [[Technical Processing Overview v1.4 Additions]] — NPF Rule and EXIF metadata integration
4. [[Technical Processing Overview v1.5 Additions]] — Sensor presets and fisheye correction
5. [[Technical Processing Overview v1.5 Architecture Additions]] — Plugin architecture design and ABC migration
6. [[Technical Processing Overview v1.6 Architecture Additions]] — Hook system, schema versioning, and pipeline configuration
7. [PLUGIN_AUTHOR_GUIDE](https://github.com/shin3tky/detect_meteors/blob/main/PLUGIN_AUTHOR_GUIDE.md) — Plugin development documentation (v1.5.6+)
8. [RELEASE_NOTES_1.5](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.5.md) — Comprehensive v1.5.x release notes
9. [RELEASE_NOTES_1.6](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.6.md) — Comprehensive v1.6.x release notes

---

*Document Version: 2.2*  
*Last Updated: 2025-12-27*  
*Software Version: 1.6.6*
