# Automated Meteor Detection via Temporal Differencing and Physics-Based Parameter Optimization

## Abstract

This paper presents a computer vision pipeline for automated meteor detection in sequential RAW astronomical images. The fundamental challenge lies in distinguishing transient linear phenomena—meteor trails—from static stellar backgrounds and sensor noise. Our methodology combines temporal differencing to isolate transient objects, morphological operations to suppress noise, and the Probabilistic Hough Transform to identify linear structures. A key contribution is the physics-based parameter optimization framework: by integrating EXIF metadata with the NPF Rule, the system dynamically adapts detection thresholds to focal length, pixel pitch, exposure time, and lens characteristics. This approach significantly improves precision across diverse optical configurations, from consumer cameras to professional medium format systems with fisheye lenses. To accommodate evolving requirements and diverse workflows, the system implements a modular plugin architecture with a pipeline hook system, enabling extension of input processing, detection algorithms, and output handling without modification of core logic.

---

## 1. Introduction

### 1.1 Background and Motivation

Meteor shower observation generates substantial image data—thousands of RAW files from a single night's session. Manual review of this volume is impractical, yet automated detection must reliably distinguish genuine meteor trails from numerous artifacts: satellites, aircraft, cosmic ray hits, and sensor noise.

Traditional approaches rely on fixed thresholds, requiring manual tuning for each optical setup. This software addresses that limitation through physics-based parameter optimization, automatically adapting detection sensitivity based on the actual optical and sensor characteristics extracted from image metadata.

### 1.2 Challenges

The detection problem presents several technical challenges:

1. **Transient Isolation**: Meteor trails appear in single frames, requiring differentiation from persistent stellar objects that remain consistent across exposures.

2. **Noise Discrimination**: Thermal noise, cosmic rays, and hot pixels create point-like artifacts that must be distinguished from legitimate linear structures.

3. **Star Trail Differentiation**: Earth's rotation causes star movement during long exposures. Detection thresholds must account for expected star trail lengths to avoid false positives.

4. **Optical Diversity**: Different camera systems—varying sensor sizes, pixel pitches, focal lengths, and lens types—require different detection parameters. Fisheye lenses introduce additional complexity with non-uniform effective focal length across the image plane.

5. **Workflow Integration**: Users employ diverse imaging pipelines and require customization of input formats, detection algorithms, and output handling.

### 1.3 Document Structure

This document is organized into three parts:

**Part I: Meteor Detection System** — Presents the theoretical foundations (temporal differencing, morphological filtering, Hough Transform, NPF Rule) and their implementation in the processing pipeline.

**Part II: Extensibility Framework** — Describes the plugin architecture and hook system that enable customization without modifying core detection logic.

**Part III: Implementation and Evolution** — Covers practical implementation details, development toolchain, and version history.

---

# Part I: Meteor Detection System

## 2. Theoretical Foundation

This section establishes the mathematical basis for meteor detection, progressing from image differencing through feature extraction to physics-based parameter optimization.

### 2.1 Temporal Differencing

The core detection mechanism exploits the transient nature of meteor trails. For consecutive images $I_t$ and $I_{t-1}$, the difference map $D$ is calculated as:

$$D(x,y) = |I_t(x,y) - I_{t-1}(x,y)|$$

This operation nullifies static objects (stars at consistent positions) while preserving transient phenomena. Objects appearing in only one frame produce high-intensity regions in the difference map.

### 2.2 Preprocessing: Binning and SNR Enhancement

To maximize signal-to-noise ratio (SNR) and reduce computational load, RAW images undergo 2×2 binning directly from the Bayer filter array:

$$P_{binned}(i,j) = \frac{1}{4} \sum_{k=0}^{1}\sum_{l=0}^{1} P_{raw}(2i+k, 2j+l)$$

This operation reduces Gaussian noise by a factor of 2 (SNR improvement of $\sqrt{4} = 2$) and decreases memory usage by 75%.

### 2.3 Morphological Filtering

Binary masks generated from thresholded difference images contain isolated noise pixels. Morphological opening (erosion followed by dilation) with a 3×3 kernel removes these artifacts:

$$M_{filtered} = \text{Dilate}(\text{Erode}(M_{binary}, K_{3×3}), K_{3×3})$$

This preserves connected structures (meteor trails) while eliminating isolated thermal noise pixels.

### 2.4 Probabilistic Hough Transform

The Probabilistic Hough Transform detects linear structures in the filtered binary mask. Unlike the standard Hough Transform, the probabilistic variant operates on a random subset of edge points, providing computational efficiency while maintaining detection accuracy.

The transform identifies line segments characterized by:
- **Line Score (S)**: Total length of detected linear segments in pixels
- **Aspect Ratio (R)**: Ratio of major to minor axis of the minimum bounding rectangle

### 2.5 NPF Rule and Physics-Based Optimization

The NPF Rule provides a physics-based model for calculating the maximum exposure time before star trailing becomes visible:

$$t_{npf} = \frac{35N + 30p}{f}$$

where:
- $N$ = aperture f-number
- $p$ = pixel pitch in micrometers
- $f$ = focal length in millimeters

The system extracts these values from EXIF metadata to calculate an "overshoot factor"—the ratio of actual exposure time to $t_{npf}$. This factor drives dynamic threshold adjustment.

**Parameter Extraction and Presets**: The parameters $p$ (pixel pitch) and $f$ (focal length) are extracted from EXIF metadata, while $N$ (aperture) is directly recorded. However, pixel pitch must be calculated from sensor dimensions and resolution—information that may be incomplete in older cameras, manual lenses, or third-party RAW converters. **Sensor Type Presets** address this limitation by providing baseline values for sensor width and pixel pitch across diverse sensor formats (e.g., MF44X33, MFT, APS-C). These presets ensure reliable NPF calculations even when EXIF data is insufficient:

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

**Fisheye Lens Correction**: For fisheye lenses using equisolid angle projection, effective focal length varies across the image plane:

$$r = 2f \cdot \sin\left(\frac{\theta}{2}\right)$$

$$f_{eff}(r) = f_{nominal} \times \cos\left(\frac{\theta}{2}\right)$$

At the image edge ($\theta = 90°$), effective focal length reduces to approximately $0.707 \times f_{nominal}$. The NPF calculation uses this edge value for conservative threshold recommendations.

### 2.6 Dynamic Threshold Determination

Detection thresholds adapt to optical and sensor characteristics through three mechanisms:

**Difference Threshold (τ)**: Estimated from sky background statistics. The system calculates the 98th percentile of frame differences ($P_{98}$) to account for the leptokurtic distribution of night sky noise:

$$τ = \min(P_{98}, \mu + 1.5\sigma)$$

This is further refined by ISO sensitivity, with threshold increasing logarithmically as ISO doubles from a baseline of 800.

**Minimum Area Estimation**: The system analyzes star size distribution, calculating the 75th percentile of star areas and applying a multiplier (default 2.0) to account for motion blur.

**Line Score Optimization**: Expected star trail length $L_{star}$ is modeled based on the sidereal rotation rate (0.00417°/s). Since meteors exhibit angular velocities approximately 3× faster than stars, the minimum line score threshold is set to:

$$S_{min} = 0.6 \times (3 \times L_{star})$$

---

## 3. System Architecture

This section describes how the theoretical foundations are implemented in a parallel processing pipeline.

### 3.1 Pipeline Overview

The following diagram illustrates the complete data flow. **Key differentiators**: (1) the Parameter Optimization Engine dynamically derives detection thresholds from NPF Rule calculations, and (2) the Detection Loop executes in parallel across CPU cores for high-throughput batch processing.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                     Automated Meteor Detection Pipeline                         │
└─────────────────────────────────────────────────────────────────────────────────┘

    ┌─────────────┐
    │  RAW Files  │  Input Directory
    │  (Bayer)    │
    └──────┬──────┘
           │
           ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│  ┌────────────────────────────────────────────────────────────────────────────┐  │
│  │                         INPUT LOADER                                       │  │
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
│  │   ┌══════════════════════════════════════════════════════════════════┐     │  │
│  │   ║              ★ NPF Rule Calculation (Core Innovation) ★          ║     │  │
│  │   ║                                                                  ║     │  │
│  │   ║             t_npf = (35N + 30p) / f_eff                          ║     │  │
│  │   ║   For fisheye: f_eff = f × cos(θ/2) at image edge                ║     │  │
│  │   └══════════════════════════════════════════════════════════════════┘     │  │
│  │                                    │                                       │  │
│  │                    ┌───────────────┼───────────────┐                       │  │
│  │                    ▼               ▼               ▼                       │  │
│  │   ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────────┐     │  │
│  │   │  diff_threshold  │  │    min_area      │  │   min_line_score     │     │  │
│  │   │  (noise floor)   │  │  (star size)     │  │  (trail length)      │     │  │
│  │   └──────────────────┘  └──────────────────┘  └──────────────────────┘     │  │
│  └────────────────────────────────────────────────────────────────────────────┘  │
│                                                                                  │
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
│  │   │   D(x,y) = |I_t(x,y) - I_{t-1}(x,y)|                             │     │  │
│  │   │   → Nullifies static stars, isolates transient objects           │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  │                              │                                             │  │
│  │                              ▼                                             │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │ THRESHOLDING & MORPHOLOGICAL OPERATIONS                          │     │  │
│  │   │   Binary mask: D(x,y) > τ                                        │     │  │
│  │   │   Opening: Erosion(3×3) → Dilation(3×3)                          │     │  │
│  │   │   → Removes isolated thermal noise pixels                        │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  │                              │                                             │  │
│  │                              ▼                                             │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │ DETECTOR                                                         │     │  │
│  │   │   Probabilistic Hough Transform                                  │     │  │
│  │   │   → Detects linear structures (meteor trails)                    │     │  │
│  │   │   → Calculates line_score (total detected length)                │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  │                              │                                             │  │
│  │                              ▼                                             │  │
│  │   ┌──────────────────────────────────────────────────────────────────┐     │  │
│  │   │ CANDIDATE CLASSIFICATION                                         │     │  │
│  │   │   Accept if: (line_score > S_min) AND (aspect_ratio > R_min)     │     │  │
│  │   │   → Rejects: bright stars (R≈1), noise clusters (low S)          │     │  │
│  │   └──────────────────────────────────────────────────────────────────┘     │  │
│  └────────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌──────────────────────────────────────────────────────────────────────────────────┐
│                              OUTPUT HANDLER                                      │
│  ┌───────────────────┐  ┌───────────────────┐  ┌───────────────────────────────┐ │
│  │  Candidate Images │  │   Debug Masks     │  │   Progress JSON               │ │
│  │  (candidates/)    │  │   (debug/)        │  │   (Resumable Processing)      │ │
│  └───────────────────┘  └───────────────────┘  └───────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 1**: Complete meteor detection pipeline. The Parameter Optimization Engine (highlighted) represents the core innovation—NPF Rule calculations drive all three detection thresholds, enabling automatic adaptation to any optical configuration without manual tuning.

The following diagram provides a detailed view of the NPF Rule-based optimization process—the core differentiator that establishes scientific rigor in parameter selection:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                 NPF RULE-BASED OPTIMIZATION PIPELINE                        │
└─────────────────────────────────────────────────────────────────────────────┘

   RAW Files                    EXIF Extraction              NPF Calculation
  ┌──────────┐                 ┌──────────────────┐         ┌────────────────┐
  │ IMG_0001 │                 │ focal_length: 24 │         │                │
  │ IMG_0002 │  ──────────▶    │ aperture: f/2.8  │  ────▶  │  t = (35N+30p) │
  │ IMG_0003 │   Strategy 1:   │ iso: 1600        │         │      ───────── │
  │   ...    │   Thumbnail     │ exposure: 5.0s   │         │         f      │
  └──────────┘   Strategy 2:   │ pixel_pitch: 3.3 │         │                │
                 PIL/EXIF      └──────────────────┘         └───────┬────────┘
                 Strategy 3:                                        │
                 rawpy dims                                         │
                                                                    ▼
                                                       ┌────────────────────┐
                                                       │ NPF Compliance     │
                                                       │ ├─ OK (≤1.0×)      │
                                                       │ ├─ WARNING (≤1.5×) │
                                                       │ └─ CRITICAL (>1.5×)│
                                                       └─────────┬──────────┘
                                                                 │
         ┌───────────────────────────────────────────────────────┼───────────┐
         │                                                       │           │
         ▼                                                       ▼           ▼
┌─────────────────┐                                  ┌─────────────────────────┐
│ Star Trail      │                                  │ Meteor Trail            │
│ Estimation      │                                  │ Estimation              │
├─────────────────┤                                  ├─────────────────────────┤
│ Earth rotation: │                                  │ meteor_trail =          │
│ 15°/hour        │                                  │   star_trail × 3.0      │
│                 │                                  │                         │
│ trail = f(focal,│                                  │ (meteors ~3× faster     │
│   exposure,     │                                  │  than Earth rotation)   │
│   image_width)  │                                  │                         │
└────────┬────────┘                                  └────────────┬────────────┘
         │                                                        │
         └────────────────────────┬───────────────────────────────┘
                                  │
                                  ▼
                    ┌──────────────────────────────┐
                    │    PARAMETER OPTIMIZATION    │
                    ├──────────────────────────────┤
                    │ diff_threshold:              │
                    │   Base + ISO adj + NPF adj   │
                    │                              │
                    │ min_area:                    │
                    │   star_trail × 0.5 + focal   │
                    │                              │
                    │ min_line_score:              │
                    │   meteor_trail × 0.6 + focal │
                    └──────────────────────────────┘
```

**Figure 2**: NPF Rule-based parameter optimization. EXIF metadata flows through NPF calculation to produce compliance assessment, which then drives star/meteor trail estimation. These physics-based estimates directly determine the three core detection thresholds (`diff_threshold`, `min_area`, `min_line_score`), eliminating arbitrary manual tuning.

### 3.2 Preprocessing Stage

The preprocessing stage transforms RAW sensor data into analysis-ready monochrome images:

1. **RAW Loading**: Bayer-pattern data is read using the rawpy library
2. **2×2 Binning**: Adjacent pixels are averaged, improving SNR by factor of 2
3. **Monochrome Conversion**: Color channels are combined into single-channel data
4. **ROI Application**: Terrestrial foreground regions are masked via bitwise operations

### 3.3 Detection Loop

The detection loop processes consecutive frame pairs in parallel using `ProcessPoolExecutor`:

1. **Temporal Differencing**: Compute absolute difference between frames
2. **Thresholding**: Generate binary mask using dynamically calculated threshold
3. **Morphological Opening**: Remove isolated noise pixels
4. **Hough Transform**: Detect linear structures
5. **Feature Extraction**: Calculate line score and aspect ratio
6. **Classification**: Apply dual-criterion acceptance logic

### 3.4 Candidate Classification

Final classification uses geometric properties from contour analysis:

**Acceptance Criteria**:
$$(S > S_{min}) \land (R > R_{min})$$

where $R_{min}$ is typically 3.0. This dual-criterion approach effectively rejects:
- Bright stars: High $S$ but $R \approx 1$ (circular profile)
- Noise clusters: Low $S$ (lack linear structure)

---

# Part II: Extensibility Framework

## 4. Extension Requirements

### 4.1 Diverse Needs at Each Pipeline Phase

Real-world deployment reveals diverse requirements that cannot be satisfied by a monolithic architecture:

**Input Processing**:
- RAW formats vary across camera manufacturers
- Video frame extraction for continuous recording systems
- Pre-processed TIFF/FITS files from observatory pipelines
- Network streams from remote cameras

**Detection Algorithms**:
- Classical computer vision (Hough Transform) for CPU-only environments
- Machine learning models for improved accuracy
- Specialized algorithms for specific meteor types (fireballs, persistent trains)
- Multi-stage detection with candidate filtering

**Output Handling**:
- File-based output for local processing
- Database storage for survey operations
- Real-time notifications for alert systems
- Custom metadata formats for downstream analysis

### 4.2 Design Principles

The extensibility framework follows these principles:

**Loose Coupling**: Processing layers communicate only through well-defined data contracts. Input loaders know nothing about detectors; detectors know nothing about output handlers.

**Data Contracts**: Each layer boundary is defined by a dataclass with versioned schema, enabling independent evolution of plugins.

**Discovery Mechanisms**: Plugins are discovered automatically through entry points, plugin directories, or runtime registration.

**Non-Invasive Extension**: Hooks enable cross-cutting concerns (telemetry, filtering, transformation) without modifying core logic.

---

## 5. Plugin Architecture

### 5.1 Plugin Categories

Three plugin categories cover the complete processing pipeline, each implemented as Abstract Base Classes:

**Input Loaders**: Transform various image sources into standardized `InputContext`. The default `RawImageLoader` handles Bayer-pattern RAW files; custom loaders can support video frames, FITS files, or network streams.

**Detectors**: Implement meteor detection algorithms, receiving `DetectionContext` (image pair + parameters) and returning `DetectionResult`. The default `HoughDetector` uses Probabilistic Hough Transform; ML-based detectors can integrate via the same interface.

**Output Handlers**: Manage result persistence, receiving detection results and returning `OutputResult`. The default `FileOutputHandler` writes candidate images and maintains progress state; alternatives might store to databases or trigger notifications.

The following diagram illustrates how Abstract Base Classes, Registries, and Discovery Mechanisms form the plugin infrastructure:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PLUGIN ARCHITECTURE OVERVIEW                            │
└─────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────────────────────────────┐
                    │         MeteorDetectionPipeline     │
                    └───────────────┬─────────────────────┘
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         │                          │                          │
         ▼                          ▼                          ▼
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│  INPUT LOADERS  │      │    DETECTORS    │      │ OUTPUT HANDLERS │
├─────────────────┤      ├─────────────────┤      ├─────────────────┤
│ BaseInputLoader │      │  BaseDetector   │      │BaseOutputHandler│
│    (ABC)        │      │     (ABC)       │      │     (ABC)       │
├─────────────────┤      ├─────────────────┤      ├─────────────────┤
│ • load()        │      │ • detect()      │      │ • save_candidate│
│ • get_info()    │      │ • compute_score │      │ • save_debug    │
│                 │      │ • validate_params│     │ • on_* hooks    │
└────────┬────────┘      └────────┬────────┘      └────────┬────────┘
         │                        │                        │
         ▼                        ▼                        ▼
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│ InputRegistry   │      │ DetectorRegistry│      │ OutputRegistry  │
│ (case-insens.)  │      │ (case-insens.)  │      │ (case-insens.)  │
└────────┬────────┘      └────────┬────────┘      └────────┬────────┘
         │                        │                        │
         └────────────────────────┼────────────────────────┘
                                  │
                                  ▼
                    ┌─────────────────────────────┐
                    │     Discovery Mechanisms    │
                    ├─────────────────────────────┤
                    │ 1. Built-in Plugins         │
                    │ 2. Entry Points             │
                    │ 3. Plugin Directory         │
                    │ 4. Runtime Registration     │
                    └─────────────────────────────┘
```

**Figure 3**: Plugin architecture infrastructure. Each plugin category has an Abstract Base Class defining the contract, a case-insensitive Registry for lookup, and shared Discovery Mechanisms for automatic plugin loading.

### 5.2 Data Contracts

**To maintain independence between processing layers and enable independent evolution of plugins, all data input/output is performed through strictly defined, version-managed `dataclass` contracts.** Each plugin receives and returns only these contracts—never direct references to other plugins. This architectural decision ensures that input loaders, detectors, and output handlers can be developed, tested, and deployed independently, while schema versioning allows gradual migration without breaking existing integrations.

```
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│  Input Loader   │      │    Detector     │      │ Output Handler  │
│                 │      │                 │      │                 │
│  load()         │      │  detect()       │      │  save()         │
└────────┬────────┘      └────────┬────────┘      └────────┬────────┘
         │                        │                        │
         ▼                        ▼                        ▼
   ┌────────────┐         ┌────────────────┐         ┌─────────────┐
   │InputContext│────────▶│DetectionContext│         │ OutputResult│
   └────────────┘         └───────┬────────┘         └─────────────┘
                                  │                        ▲
                                  ▼                        │
                          ┌────────────────┐               │
                          │DetectionResult │───────────────┘
                          └────────────────┘
```

**Figure 4**: Data flow between plugin categories. Each boundary is defined by a versioned dataclass, enabling independent evolution of plugins.

| Dataclass | Purpose | Key Fields |
|-----------|---------|------------|
| `InputContext` | Loader output | `image_data`, `filepath`, `metadata`, `loader_info` |
| `DetectionContext` | Detector input | `current_image`, `previous_image`, `roi_mask`, `runtime_params` |
| `DetectionResult` | Detector output | `is_candidate`, `score`, `lines`, `aspect_ratio`, `metrics`, `extras` |
| `OutputResult` | Handler output | `saved`, `output_path`, `debug_path`, `handler_info` |
| `RuntimeParams` | Parameter bundle | `global_params`, `detector` (per-plugin overrides) |

**ImageLike Type Alias**: Supports multiple image frameworks for ML integration:

```python
ImageLike = Union[np.ndarray, torch.Tensor, PIL.Image.Image]
```

**Schema Versioning**: All contracts include a `schema_version` field (currently version 1). The pipeline normalizes data contracts immediately after plugin methods return, enabling gradual migration without breaking changes.

### 5.3 Registry and Discovery

Plugin registries provide case-insensitive lookup (names "raw", "RAW", "Raw" resolve identically) and automatic discovery:

**Discovery Order**:
1. Built-in plugins (RawImageLoader, HoughDetector, FileOutputHandler)
2. Entry points (sorted alphabetically)
3. Plugin directories (`~/.detect_meteors/plugins/`)
4. Runtime registrations

**Registry Operations**:
- `Registry.get(name)` — Get plugin class by name
- `Registry.create(name, config)` — Create configured instance
- `Registry.list_available()` — List registered plugin names

---

## 6. Hook System

### 6.1 Purpose and Design

The hook system enables **cross-cutting functionality without modifying core detection logic**. This architectural decision ensures that telemetry collection, real-time filtering, and data transformation capabilities can be added, removed, or modified independently of the plugin implementations.

**Strategic Value**: By separating concerns, the system achieves:
- **Telemetry**: Performance metrics collection across the entire pipeline
- **Filtering**: Dynamic file exclusion or candidate adjustment based on external criteria  
- **Transformation**: Image preprocessing or result post-processing for specialized workflows
- **Notification**: Real-time alerts triggered by detection events

Hooks are managed through a centralized `HookRegistry` and discovered through entry points, plugin directories, or runtime registration.

### 6.2 Pipeline Hooks

The following diagram shows how hooks intercept the processing flow at strategic points, enabling telemetry, filtering, and transformation without modifying core logic:

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                 Detection Pipeline with Hook Insertion Points                │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐            │
│  │ 1. Initialize│───▶│ 2. Collect   │───▶│ 3. ROI Selection     │            │
│  │    Pipeline  │    │    Files     │    │    (if enabled)      │            │
│  └──────────────┘    └──────────────┘    └──────────────────────┘            │
│                            │                      │                          │
│                            │                      ▼                          │
│                            │          ┌──────────────────────┐               │
│                            │          │ 4. Process Batches   │               │
│                            │          │    (parallel/seq)    │               │
│                            │          └──────────────────────┘               │
│                            │                      │                          │
│                            ▼                      ▼                          │
│  ┌─────────────────────────────┐      ┌─────────────────────────────┐        │
│  │ ★ Hook: on_file_found       │      │        INPUT LOADER         │        │
│  │   Filter files before load  │      │        load() → context     │        │
│  └─────────────────────────────┘      └─────────────────────────────┘        │
│                                                   │                          │
│                                                   ▼                          │
│                                       ┌─────────────────────────────┐        │
│                                       │ ★ Hook: on_image_loaded     │        │
│                                       │   Transform image/metadata  │        │
│                                       └─────────────────────────────┘        │
│                                                   │                          │
│                                                   ▼                          │
│                                       ┌─────────────────────────────┐        │
│                                       │          DETECTOR           │        │
│                                       │     detect() → result       │        │
│                                       └─────────────────────────────┘        │
│                                                   │                          │
│                                                   ▼                          │
│                                       ┌──────────────────────────────┐       │
│                                       │ ★ Hook: on_detection_complete│       │
│                                       │   Adjust score/candidate     │       │
│                                       └──────────────────────────────┘       │
│                                                   │                          │
│                                                   ▼                          │
│                                       ┌─────────────────────────────┐        │
│                                       │       OUTPUT HANDLER        │        │
│                                       │     save_candidate()        │        │
│                                       └─────────────────────────────┘        │
│                                                   │                          │
│                                                   ▼                          │
│                                       ┌─────────────────────────────┐        │
│                                       │ ★ Hook: on_output_saved     │        │
│                                       │   Telemetry/notifications   │        │
│                                       └─────────────────────────────┘        │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

**Figure 5**: Hook insertion points in the detection pipeline. Each hook (★) provides an opportunity to intercept, filter, transform, or observe data without modifying the core processing sequence.

Four hook points provide insertion opportunities at key pipeline stages:

| Hook | Signature | Invocation Point | Use Case |
|------|-----------|------------------|----------|
| `on_file_found` | `(filepath: str) -> bool` | After file collection | Filter/exclude files before loading |
| `on_image_loaded` | `(context: InputContext) -> InputContext` | After input normalization | Transform image/metadata |
| `on_detection_complete` | `(result, context) -> DetectionResult` | After detector returns | Adjust score/candidate flag |
| `on_output_saved` | `(result: OutputResult) -> None` | After output handler returns | Telemetry/metrics collection |

### 6.3 Output Handler Lifecycle Hooks

Output handlers may implement additional lifecycle hooks:

| Hook | Signature | Use Case |
|------|-----------|----------|
| `on_detection_result` | `(context, result, filepath) -> None` | Per-frame inspection, logging |
| `on_candidate_detected` | `(filename, saved, score, aspect_ratio) -> None` | Real-time notifications |
| `on_batch_complete` | `(processed, detected, batch_size) -> None` | Progress reporting |
| `on_pipeline_complete` | `(total_processed, total_detected, elapsed) -> None` | Final summary |

### 6.4 HookRegistry and Discovery

Hooks are discovered through standard mechanisms:

- **Entry points**: Register under `detect_meteors.hook` group
- **Plugin directories**: Place hook classes in `~/.detect_meteors/hook_plugins/`
- **Runtime registration**: `HookRegistry.register(MyHook)` for tests

**Error Handling**: The `hook_error_mode` configuration controls behavior:
- `"raise"` (default): Exceptions propagate and halt processing
- `"warn"`: Log warnings and continue (recommended for production)

---

## 6.5 Pipeline Configuration

Complete pipeline configuration through YAML/JSON files:

```yaml
# pipeline.yaml
target_folder: ./rawfiles
output_folder: ./candidates

params:
  diff_threshold: 8
  min_area: 10
  min_aspect_ratio: 3.0

# Plugin selection
input_loader_name: raw
detector_name: hough
output_handler_name: file

# Hook configuration
hooks:
  - name: telemetry_hook
    config:
      endpoint: https://metrics.example.com
```

**Configuration Precedence** (highest to lowest):
1. CLI arguments
2. Configuration file
3. Built-in defaults

---

# Part III: Implementation and Evolution

## 7. Implementation Details

### 7.1 Parallel Processing

The system utilizes `ProcessPoolExecutor` to distribute image batches across CPU cores, bypassing the Python GIL. Memory usage is dynamically managed by estimating RAW buffer footprint, preventing paging on limited-RAM systems.

### 7.2 Resume Capability

Long-duration processing is supported through atomic JSON progress files containing SHA-256 hashes of processing parameters. This ensures interrupted processing can resume without data loss or parameter inconsistency.

### 7.3 Maintainability and Deployment

The system incorporates features that enhance maintainability and global deployment:

- **Development Toolchain**: Modernized with uv (Rust-based package manager, 10-100× faster than pip) and Ruff (unified linter/formatter), with configuration consolidated in `pyproject.toml` following PEP 621
- **Internationalization**: Multilingual UI support (English/Japanese) while maintaining English for system output, file names, and technical terms—ensuring portability and consistency across deployments

---

## 8. Version History

| Version | Key Features |
|---------|--------------|
| 1.3.x | Auto-parameter estimation from noise analysis |
| 1.4.x | NPF Rule integration, EXIF metadata extraction |
| 1.5.0–1.5.2 | Sensor type presets, medium format support |
| 1.5.3 | Fisheye lens correction (equisolid angle projection) |
| 1.5.6–1.5.13 | Plugin architecture, ABC migration, i18n support |
| 1.6.0 | Development toolchain modernization (uv/ruff) |
| 1.6.1 | Schema versioning, ImageLike type, DetectionResult metrics |
| 1.6.5 | Pipeline configuration files, CLI plugin selection |
| 1.6.6 | Pipeline hook system, HookRegistry |

---

## 9. Conclusion

This system achieves automated meteor detection through two complementary pillars:

**Scientific Rigor**: By integrating EXIF metadata with the NPF Rule, detection thresholds adapt dynamically to the physical characteristics of each optical setup—focal length, pixel pitch, aperture, and lens type. This physics-based approach eliminates manual threshold tuning and ensures consistent precision across configurations ranging from consumer cameras to professional medium format systems with fisheye lenses.

**Architectural Flexibility**: The modular plugin architecture with pipeline hooks enables customization without modifying core detection logic. Input loaders, detectors, and output handlers can be independently developed and deployed, while hooks provide non-invasive extension points for telemetry, filtering, and transformation.

Together, these foundations prepare the system for v2.0 evolution: ML-based detector integration through the existing plugin interface, comprehensive telemetry via batch/pipeline-level hooks, and potential GPU acceleration for real-time processing capabilities.

---

## References

1. [PLUGIN_AUTHOR_GUIDE](https://github.com/shin3tky/detect_meteors/blob/main/PLUGIN_AUTHOR_GUIDE.md) — Plugin development documentation
2. [RELEASE_NOTES_1.5](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.5.md) — v1.5.x release notes
3. [RELEASE_NOTES_1.6](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.6.md) — v1.6.x release notes
4. [NPF_RULE](https://github.com/shin3tky/detect_meteors/blob/main/NPF_RULE.md) — NPF Rule explanation

---

*Document Version: 3.5*  
*Last Updated: 2025-12-28*  
*Software Version: 1.6.6*
