# Technical Processing Overview: Meteor Detection Algorithm

## Abstract

This document presents a comprehensive technical overview of the Detect Meteors CLI, an automated meteor detection system that employs computer vision techniques to identify meteor candidates from sequential RAW astronomical images. The system implements a multi-stage processing pipeline combining temporal differencing, morphological operations, Hough line detection, and geometric analysis. This overview describes the scientific foundations, algorithmic approaches, and OpenCV implementations underlying each processing stage, providing implementers with the conceptual framework necessary to understand and extend the system.

---

## 1. Introduction

### 1.1 Problem Statement

Meteor detection in astronomical imagery presents a challenging pattern recognition problem. Meteors appear as brief, linear transient phenomena lasting mere fractions of a second, requiring specialized algorithms to distinguish them from static celestial objects (stars, galaxies), sensor artifacts (hot pixels, cosmic ray hits), and other moving objects (satellites, aircraft).

### 1.2 Approach

This software implements a frame-differencing approach that exploits the fundamental temporal characteristic of meteors: they appear in exactly one frame of a time-lapse sequence while stars remain fixed. By computing absolute differences between consecutive frames, static objects effectively cancel out, leaving only transient signals.

### 1.3 Document Scope

This overview emphasizes architectural understanding and core algorithmic principles. Detailed implementations of specific features are documented in supplementary materials:

- **v1.3 Additions**: Auto-parameter estimation (diff_threshold, min_area, min_line_score)
- **v1.4 Additions**: NPF Rule integration and EXIF metadata extraction
- **v1.5 Additions**: Sensor presets, medium format support, fisheye lens correction, plugin architecture, and internationalization (i18n)

**Note regarding the Appendices (v1.3/v1.4)**: These sections are deliberately detailed to serve as both a historical record of the algorithm's evolution and a tutorial for contributors. They explain not just how the code works, but why specific architectural decisions were made, evolving from statistical estimation to physics-based optimization.

---

## 2. System Architecture Overview

### 2.1 Processing Pipeline

The detection algorithm follows a sequential multi-stage pipeline, where each stage progressively refines the candidate pool:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     DETECT METEORS CLI - PROCESSING PIPELINE                │
└─────────────────────────────────────────────────────────────────────────────┘

 ┌─────────────────────┐
 │  RAW Image Files    │
 │  (ORF, CR2, ARW...) │
 └──────────┬──────────┘
            │
            ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 1: RAW Loading & 2×2 Binning                                       │
 │ ┌──────────────────┐   ┌──────────────────┐                              │
 │ │  Bayer Pattern   │   │  Binned Output   │  • Memory: 4× reduction      │
 │ │  [G][R][G][R]    │   │                  │  • SNR: √4 = 2× improvement  │
 │ │  [B][G][B][G]    │──▶│  [█][█]          │  • Speed: 4× fewer pixels    │
 │ │  [G][R][G][R]    │   │  [█][█]          │                              │
 │ │  [B][G][B][G]    │   │                  │                              │
 │ └──────────────────┘   └──────────────────┘                              │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 2: Temporal Differencing                                           │
 │                                                                          │
 │   Frame[t-1]         Frame[t]          Difference                        │
 │  ┌──────────┐      ┌──────────┐      ┌──────────┐                        │
 │  │    ★     │      │    ★     │      │          │  ★ Stars cancel        │
 │  │  ★   ★   │  ─   │  ★   ★   │  =   │   ╲      │  ╲ Meteor appears      │
 │  │     ★    │      │     ★ ╲  │      │    ╲     │                        │
 │  └──────────┘      └──────────┘      └──────────┘                        │
 │                                                                          │
 │  D(x,y) = |I₂(x,y) - I₁(x,y)|                                            │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 3: Binarization & Thresholding                                     │
 │                                                                          │
 │   Difference Image      Binary Mask         Threshold Selection          │
 │  ┌──────────────┐     ┌──────────────┐     ┌─────────────────────┐       │
 │  │ ░░░▓▓░░░░░░░ │     │ ░░░██░░░░░░░ │     │ Manual: --diff-thr  │       │
 │  │ ░░░░▓▓░░░░░░ │ ──▶ │ ░░░░██░░░░░░ │     │ Auto:   --auto-params│      │
 │  │ ░░░░░▓▓░░░░░ │     │ ░░░░░██░░░░░ │     └─────────────────────┘       │
 │  └──────────────┘     └──────────────┘                                   │
 │                                                                          │
 │  M(x,y) = 255 if D(x,y) > τ, else 0                                      │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 4: ROI Masking                                                     │
 │                                                                          │
 │   Binary Mask          ROI Polygon         Masked Result                 │
 │  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐              │
 │  │ ░░░██░░░░░░░ │     │ ╱────────╲   │     │   ░██░░░░    │              │
 │  │ ░░░░██░░░░░░ │  ∧  │/   SKY    ╲  │  =  │   ░░██░░     │  Excludes    │
 │  │ ░██░░▓▓░░░░░ │     │────────────  │     │   ░░░░░░     │  foreground  │
 │  │ ░░░░░░░░░░░░ │     │  HORIZON     │     │              │              │
 │  └──────────────┘     └──────────────┘     └──────────────┘              │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 5: Morphological Opening                                           │
 │                                                                          │
 │   Before Opening       3×3 Kernel          After Opening                 │
 │  ┌──────────────┐     ┌───────┐           ┌──────────────┐               │
 │  │ ░░░██░░•░░░░ │     │ 1 1 1 │           │ ░░░██░░░░░░░ │  • Hot pixel  │
 │  │ ░░░░██░░░░░░ │ ──▶ │ 1 1 1 │ ──▶       │ ░░░░██░░░░░░ │    removed    │
 │  │ ░░░░░██░░░░░ │     │ 1 1 1 │           │ ░░░░░██░░░░░ │               │
 │  └──────────────┘     └───────┘           └──────────────┘               │
 │                                                                          │
 │  Opening = Erosion followed by Dilation                                  │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 6: Hough Line Transform                                            │
 │                                                                          │
 │   Binary Mask        Parameter Space       Detected Lines                │
 │  ┌──────────────┐    ┌──────────────┐     ┌──────────────┐               │
 │  │     ██       │    │     ╱╲       │     │     ─────    │               │
 │  │      ██      │ ─▶ │    ╱  ╲      │ ─▶  │   detected   │               │
 │  │       ██     │    │   ★ peak     │     │ line segment │               │
 │  └──────────────┘    │  (ρ, θ)      │     └──────────────┘               │
 │                      └──────────────┘                                    │
 │  Line Score = Σ segment_lengths                                          │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 7: Contour Analysis & Shape Filtering                              │
 │                                                                          │
 │   Contour Detection      Bounding Box        Classification              │
 │  ┌──────────────┐      ┌──────────────┐     ┌──────────────────────┐     │
 │  │    ╭────╮    │      │ ┌──────────┐ │     │ Aspect Ratio = W/H   │     │
 │  │   ╱      ╲   │  ──▶ │ │  W       │ │ ──▶ │ Area = contour area  │     │
 │  │  ╱        ╲  │      │ │ H        │ │     │ Line Score = Σ lines │     │
 │  │ ╰──────────╯ │      │ └──────────┘ │     └──────────────────────┘     │
 │  └──────────────┘      └──────────────┘                                  │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌──────────────────────────────────────────────────────────────────────────┐
 │ STAGE 8: Classification Decision                                         │
 │                                                                          │
 │   ┌─────────────────────────────────────────────────────────────┐        │
 │   │ IF (line_score > min_line_score)                            │        │
 │   │    AND (aspect_ratio > min_aspect_ratio)                    │        │
 │   │    AND (area > min_area)                                    │        │
 │   │ THEN → METEOR CANDIDATE                                     │        │
 │   │ ELSE → REJECT (star, noise, artifact)                       │        │
 │   └─────────────────────────────────────────────────────────────┘        │
 └──────────────────────────────────┬───────────────────────────────────────┘
                                    │
                                    ▼
 ┌─────────────────────┐
 │  Meteor Candidates  │
 │  (for human review) │
 └─────────────────────┘
```

### 2.2 Parameter Estimation Architecture (v1.2+)

The system supports both manual parameter specification and automatic estimation:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    PARAMETER ESTIMATION ARCHITECTURE                        │
└─────────────────────────────────────────────────────────────────────────────┘

                     ┌────────────────────────────────────┐
                     │         --auto-params Flag         │
                     └────────────────┬───────────────────┘
                                      │
           ┌──────────────────────────┼──────────────────────────┐
           │                          │                          │
           ▼                          ▼                          ▼
 ┌─────────────────────┐   ┌─────────────────────┐   ┌─────────────────────┐
 │ diff_threshold      │   │ min_area            │   │ min_line_score      │
 │ (v1.2.1+)           │   │ (v1.3.1+)           │   │ (v1.3.1+)           │
 ├─────────────────────┤   ├─────────────────────┤   ├─────────────────────┤
 │ Source: Frame diffs │   │ Source: Star sizes  │   │ Source: Geometry    │
 │ Method: Percentile  │   │ Method: 75th %ile   │   │ Method: Diagonal    │
 │ Range: [3, 25]      │   │ Range: [3, 50]      │   │ Range: [30, 200]    │
 └─────────────────────┘   └─────────────────────┘   └─────────────────────┘
           │                          │                          │
           │                          │                          │
           ▼                          ▼                          ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │                    NPF Rule Optimization (v1.4.1+)                      │
 │  ┌─────────────────────────────────────────────────────────────────┐    │
 │  │  EXIF Metadata: focal_length, iso, exposure_time, aperture      │    │
 │  └──────────────────────────────┬──────────────────────────────────┘    │
 │                                 │                                       │
 │  ┌──────────────────────────────▼──────────────────────────────────┐    │
 │  │  NPF Rule: t = (35 × aperture + 30 × pixel_pitch) / focal_length│    │
 │  └──────────────────────────────┬──────────────────────────────────┘    │
 │                                 │                                       │
 │  ┌──────────────────────────────▼──────────────────────────────────┐    │
 │  │  Parameter Refinement based on star/meteor trail physics        │    │
 │  └─────────────────────────────────────────────────────────────────┘    │
 └─────────────────────────────────────────────────────────────────────────┘
           │                          │                          │
           ▼                          ▼                          ▼
 ┌─────────────────────────────────────────────────────────────────────────┐
 │                    Sensor Presets & Lens Correction (v1.5.x)            │
 │                                                                         │
 │  --sensor-type MFT/APS-C/FF/MF44X33...  │  --fisheye (equisolid proj.)  │
 │                                                                         │
 └─────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
                     ┌────────────────────────────────────┐
                     │     Optimized Detection Params     │
                     └────────────────────────────────────┘
```

---

## 3. Core Algorithms

### 3.1 RAW Image Loading and Binning

Digital camera sensors employ a Bayer color filter array (CFA), where each pixel captures only one color channel (red, green, or blue). For meteor detection, luminance information takes precedence over chrominance, enabling efficient 2×2 binning.

**Mathematical Operation:**

For a Bayer pattern at position (i, j):

```
binned[i/2, j/2] = (pixel[i,j] + pixel[i,j+1] + pixel[i+1,j] + pixel[i+1,j+1]) / 4
```

This averaging operation produces three key benefits:

1. **Spatial reduction**: (N×M) → (N/2 × M/2) pixels
2. **SNR improvement**: Averaging reduces Gaussian noise by √4 = 2×
3. **Memory efficiency**: 4× smaller arrays throughout the pipeline

The implementation employs NumPy strided array views to avoid data copying, achieving O(N) time complexity with minimal memory allocation.

### 3.2 Temporal Differencing

The fundamental insight enabling meteor detection is temporal isolation: meteors appear in exactly one frame while stars persist across frames. The absolute difference operation isolates transient signals:

```
D(x,y) = |I₂(x,y) - I₁(x,y)|
```

OpenCV's `cv2.absdiff()` function provides SIMD-optimized per-pixel absolute differences, handling unsigned integer data without overflow.

**Physical interpretation:**

| Object Type | Behavior | Difference Value |
|------------|----------|------------------|
| Static stars | Same position in both frames | D(x,y) ≈ 0 |
| Meteors | Present in one frame only | D(x,y) >> 0 |
| Satellites | Different positions | Creates displacement trail |

### 3.3 Binarization and Threshold Selection

The grayscale difference image is converted to a binary mask using a global threshold:

```
M(x,y) = { 255  if D(x,y) > τ
         {   0  otherwise
```

**Threshold selection** critically affects detection sensitivity:

- **Too low**: Excessive false positives from sensor noise
- **Too high**: Missed detections of faint meteors

The automatic estimation system (v1.2+) addresses this by analyzing actual image statistics rather than assuming fixed noise characteristics. The algorithm employs multiple estimation methods (98th percentile, mean + 1.5σ, median × 3) and selects the minimum value to prioritize sensitivity, relying on downstream geometric filters to reject false positives.

See **Technical Processing Overview - v1.3 Additions** for detailed estimation algorithms.

### 3.4 Morphological Noise Reduction

Isolated noise pixels (hot pixels, cosmic ray hits) are removed through morphological opening, a composition of erosion followed by dilation:

```
A ∘ B = (A ⊖ B) ⊕ B
```

A 3×3 structuring element provides optimal balance: removing single-pixel noise while preserving multi-pixel meteor trails. The operation eliminates structures smaller than the kernel while largely preserving larger connected components.

### 3.5 Hough Line Transform

Meteor trails exhibit characteristic linearity due to their ballistic trajectories. The Hough Transform maps edge points from image space to parameter space, where collinear points vote for the same (ρ, θ) cell:

```
ρ = x·cos(θ) + y·sin(θ)
```

The implementation uses the Probabilistic Hough Line Transform (`cv2.HoughLinesP`), which provides:

- Direct line segment endpoints (rather than infinite lines)
- Gap bridging for fragmented trails
- Computational efficiency through random sampling

**Line score** computation aggregates detected segment lengths:

```
S = Σ √((x₂ᵢ - x₁ᵢ)² + (y₂ᵢ - y₁ᵢ)²)
```

High scores indicate strong linear structure characteristic of meteor trails.

### 3.6 Contour Analysis and Geometric Classification

Connected components in the binary mask are extracted using Suzuki's border-following algorithm (`cv2.findContours`). For each contour, geometric properties determine classification:

**Aspect Ratio Analysis:**

```
R = max(width, height) / min(width, height)
```

| Feature | Typical Ratio | Interpretation |
|---------|--------------|----------------|
| Stars | R ≈ 1.0-1.5 | Circular point sources |
| Meteors | R > 3.0 | Elongated linear trails |
| Noise | Variable | Irregular shapes |

**Classification criterion:**

A candidate is flagged as a meteor if:

```
(line_score > min_line_score) AND (aspect_ratio > min_aspect_ratio) AND (area > min_area)
```

---

## 4. Scientific Optimization Framework (v1.4+)

### 4.1 NPF Rule Integration

Version 1.4 introduced physics-based parameter optimization through the NPF Rule (Nightscape Photography Formula), which models star trailing due to Earth's rotation:

```
Exposure Time (seconds) = (35 × Aperture + 30 × Pixel Pitch) / Focal Length
```

Where:
- **Aperture**: F-number (e.g., f/2.8 → 2.8)
- **Pixel Pitch**: Physical pixel size in micrometers (μm)
- **Focal Length**: 35mm equivalent in millimeters

The coefficients 35 and 30 were empirically determined through extensive testing to account for diffraction limits, point spread function characteristics, and Nyquist sampling constraints.

**Meteor Trail Physics:**

Meteors traverse the sky approximately 3× faster than the sidereal rate (Earth's rotation), enabling meteor trail estimation from star trail calculations:

```
meteor_trail_px ≈ star_trail_px × 3.0
```

This relationship informs min_line_score optimization.

See **Technical Processing Overview - v1.4 Additions** for complete NPF integration details.

### 4.2 EXIF Metadata Extraction

The system extracts shooting conditions directly from RAW file metadata:

```
┌───────────────────────────────────────────────────────────────┐
│                 EXIF EXTRACTION STRATEGIES                    │
├───────────────────────────────────────────────────────────────┤
│ Strategy 1: Embedded JPEG Thumbnail (fastest)                 │
│ Strategy 2: Direct PIL/EXIF Read (fallback)                   │
│ Strategy 3: rawpy Image Dimensions (last resort)              │
└───────────────────────────────────────────────────────────────┘
```

Extracted metadata includes: focal_length, focal_length_35mm, iso, exposure_time, f_number, camera_make, camera_model, and image dimensions.

---

## 5. Sensor Configuration System (v1.5+)

### 5.1 Sensor Type Presets

Version 1.5 simplified camera configuration through unified sensor presets:

```bash
# v1.4.x: Multiple parameters required
python detect_meteors_cli.py --sensor-width 17.3 --focal-factor 2.0 --pixel-pitch 3.3

# v1.5.x: Single parameter
python detect_meteors_cli.py --sensor-type MFT
```

Available presets include 1INCH, MFT, APS-C, APS-C_CANON, APS-H, FF, MF44X33, and MF54X40.

### 5.2 Medium Format Support (v1.5.1)

Medium format sensors are larger than 35mm, resulting in crop factors less than 1.0:

| Format | Dimensions | Crop Factor |
|--------|-----------|-------------|
| 35mm FF | 36×24mm | 1.00 |
| MF44X33 | 43.8×32.9mm | 0.79 |
| MF54X40 | 53.4×40mm | 0.64 |

### 5.3 Fisheye Lens Correction (v1.5.3)

Fisheye lenses employ non-rectilinear projection geometries causing position-dependent effective focal length. The equisolid angle projection (most common) follows:

```
r = 2f × sin(θ/2)
```

This results in:
- **Image center**: Effective focal length = nominal
- **Image edge**: Effective focal length ≈ 0.707 × nominal

The `--fisheye` flag enables appropriate NPF calculations using the worst-case (edge) focal length, ensuring accurate star trail estimation across the entire field of view.

See **Technical Processing Overview - v1.5 Additions** for detailed fisheye mathematics and sensor validation algorithms.

---

## 6. Performance Optimization

### 6.1 Parallel Batch Processing

The system employs Python's multiprocessing to distribute frame pairs across CPU cores:

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    PARALLEL PROCESSING ARCHITECTURE                     │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│    ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐                   │
│    │ Worker 1│  │ Worker 2│  │ Worker 3│  │ Worker N│                   │
│    │ Pair 1  │  │ Pair 2  │  │ Pair 3  │  │ Pair N  │                   │
│    │ Pair 5  │  │ Pair 6  │  │ Pair 7  │  │ Pair N+4│                   │
│    │   ...   │  │   ...   │  │   ...   │  │   ...   │                   │
│    └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘                   │
│         │            │            │            │                        │
│         └────────────┴─────┬──────┴────────────┘                        │
│                            │                                            │
│                            ▼                                            │
│                   ┌─────────────────┐                                   │
│                   │ Result Collector│                                   │
│                   └─────────────────┘                                   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### 6.2 Memory Optimization

Several techniques minimize memory footprint:

1. **2×2 binning**: 4× memory reduction from the outset
2. **Preallocated buffers**: Avoids repeated allocation in hot loops
3. **Strided array views**: NumPy views share memory with source arrays
4. **Early termination**: Skip expensive computations when preliminary checks fail

### 6.3 Computational Complexity

| Stage | Time Complexity | Space Complexity |
|-------|----------------|------------------|
| RAW Loading | O(N) | O(N/4) |
| Temporal Differencing | O(N/4) | O(N/4) |
| Binarization | O(N/4) | O(N/4) |
| Morphological Opening | O(N×K) | O(1) |
| Hough Transform | O(N×P) | O(P) |
| Contour Analysis | O(N) | O(√N) |

Where N = original pixel count, K = kernel size (9), P = parameter space resolution.

---

## 7. Limitations and Future Directions

### 7.1 Current Limitations

| Limitation | Description | Potential Mitigation |
|------------|-------------|---------------------|
| Satellite confusion | Fast satellites produce similar signatures | Velocity-based discrimination with timing data |
| Cloud interference | Moving clouds create false positives | Multi-frame temporal tracking |
| Aircraft lights | Blinking patterns may trigger detection | Periodic pattern detection |
| Very faint meteors | Below noise threshold | Machine learning classifiers |

### 7.2 Future Enhancements

**Machine Learning Integration:**
Training CNN classifiers on labeled meteor datasets could replace hand-crafted features with learned representations, potentially achieving 95%+ recall with 98%+ precision.

**Adaptive Thresholding:**
Per-image threshold adjustment based on local sky background would accommodate atmospheric variations across observing sessions.

**GPU Acceleration:**
Porting OpenCV operations to CUDA/OpenCL could provide 5-10× speedup for batch processing large datasets.

---

## 8. Conclusion

The Detect Meteors CLI represents a comprehensive application of computer vision techniques to astronomical image processing. The multi-stage pipeline—combining temporal differencing, morphological operations, Hough line detection, and geometric analysis—achieves robust meteor detection while maintaining manageable false positive rates.

The evolution from v1.2 through v1.5 demonstrates progressive sophistication: from basic percentile-based thresholding to physics-informed NPF Rule optimization, and from manual sensor configuration to unified presets with fisheye correction. Each enhancement maintains backward compatibility while reducing user configuration burden.

The modular architecture facilitates future extensions, including machine learning integration and advanced discrimination algorithms. The system provides a solid foundation for automated meteor detection in both amateur and research astronomical applications.

---

## References

### Computer Vision

1. Suzuki, S. & Abe, K. (1985). "Topological Structural Analysis of Digitized Binary Images by Border Following." *Computer Vision, Graphics, and Image Processing*, 30(1), 32-46. DOI: 10.1016/0734-189X(85)90016-7

2. Duda, R. O. & Hart, P. E. (1972). "Use of the Hough Transformation to Detect Lines and Curves in Pictures." *Communications of the ACM*, 15(1), 11-15. DOI: 10.1145/361237.361242

3. Haralick, R. M., Sternberg, S. R., & Zhuang, X. (1987). "Image Analysis Using Mathematical Morphology." *IEEE Transactions on Pattern Analysis and Machine Intelligence*, PAMI-9(4), 532-550. DOI: 10.1109/TPAMI.1987.4767941

### Astronomical Applications

4. Molau, S., Rendtel, J., & Gural, P. (2002). "Automated Meteor Detection and Classification." *Proceedings of the International Meteor Conference*, ESA SP-495, European Space Agency.

5. Gural, P. S. (2004). "Algorithms for Automated Detection and Tracking of Meteors." *Earth, Moon, and Planets*, 95(1), 541-558. DOI: 10.1007/s11038-005-1255-5

### Astrophotography

6. Michaud, F. (2016). "La Règle NPF / NPF Rule." Société Astronomique du Havre. https://sahavre.fr/wp/regle-npf-rule/

7. Kannala, J. & Brandt, S. S. (2006). "A Generic Camera Model and Calibration Method for Conventional, Wide-Angle, and Fish-Eye Lenses." *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 28(8), 1335-1340. DOI: 10.1109/TPAMI.2006.153

### Related Documents

- [[Technical Processing Overview - v1.3 Additions|Technical Processing Overview v1.3 Additions]] — Auto-parameter estimation methodology
- [[Technical Processing Overview - v1.4 Additions|Technical Processing Overview v1.4 Additions]] — NPF Rule and EXIF metadata integration
- [[Technical Processing Overview - v1.5 Additions|Technical Processing Overview v1.5 Additions]] — Sensor presets and fisheye correction
- [[Technical Processing Overview - v1.5 Architecture Additions|Technical Processing Overview v1.5 Architecture Additions]] - Plugin architecture and internationalization

---

*Document Version: 2.0*  
*Last Updated: 2025-12-20*  
*Software Version: 1.5.13*
