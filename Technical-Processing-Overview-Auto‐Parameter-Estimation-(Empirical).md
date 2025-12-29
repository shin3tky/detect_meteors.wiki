# Technical Processing Overview: Auto-Parameter Estimation (Empirical)

## Auto-Parameter Estimation Extensions

### Abstract

Version 1.3 introduced comprehensive auto-parameter estimation capabilities, extending the initial ``diff_threshold`` estimation to include ``min_area`` and ``min_line_score`` parameters. This document describes the statistical methods, physical rationale, and implementation details for each estimation algorithm. These image-based empirical approaches laid the foundation for the physics-based NPF Rule optimization introduced in v1.4.

For the complete system architecture, see [[Technical Processing Overview|Technical Processing Overview]].

---

## 1. Introduction

### 1.1 Motivation

Prior to v1.3, users needed to manually specify detection parameters based on their equipment and observing conditions. This required iterative experimentation and domain expertise. The auto-parameter estimation system addresses this by deriving optimal parameters directly from the input images.

### 1.2 Estimation Strategy

The estimation system employs a three-phase approach:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     AUTO-PARAMETER ESTIMATION PIPELINE                      │
└─────────────────────────────────────────────────────────────────────────────┘

     ┌──────────────────────────────────────────────────────────────────┐
     │                    Sample Images (3-5 frames)                    │
     └──────────────────────────────────┬───────────────────────────────┘
                                        │
         ┌──────────────────────────────┼──────────────────────────────┐
         │                              │                              │
         ▼                              ▼                              ▼
┌─────────────────────┐    ┌─────────────────────┐    ┌─────────────────────┐
│ PHASE 1             │    │ PHASE 2             │    │ PHASE 3             │
│ diff_threshold      │    │ min_area            │    │ min_line_score      │
├─────────────────────┤    ├─────────────────────┤    ├─────────────────────┤
│                     │    │                     │    │                     │
│ Input:              │    │ Input:              │    │ Input:              │
│  • Frame differences│    │  • Sample images    │    │  • Image dimensions │
│  • ROI mask         │    │  • ROI mask         │    │  • Focal length     │
│                     │    │  • diff_threshold   │    │    (optional)       │
│ Method:             │    │                     │    │                     │
│  • 98th percentile  │    │ Method:             │    │ Method:             │
│  • Mean + 1.5σ      │    │  • Star detection   │    │  • Diagonal-based   │
│  • Median × 3       │    │  • Size distribution│    │  • FOV adjustment   │
│                     │    │  • 75th %ile × 2.0  │    │  • 2.5% coefficient │
│ Range: [3, 25]      │    │                     │    │                     │
│                     │    │ Range: [3, 50]      │    │ Range: [40, 150]    │
└──────────┬──────────┘    └──────────┬──────────┘    └──────────┬──────────┘
           │                          │                          │
           └──────────────────────────┼──────────────────────────┘
                                      │
                                      ▼
                    ┌─────────────────────────────────┐
                    │    Optimized Detection Params   │
                    │  • diff_threshold: 3-25         │
                    │  • min_area: 3-50 pixels²       │
                    │  • min_line_score: 40-150       │
                    └─────────────────────────────────┘
```

**Figure 1**: Auto-parameter estimation pipeline. Three phases analyze sample images to estimate optimal detection parameters: diff_threshold (noise analysis), min_area (star size distribution), and min_line_score (image geometry).

### 1.3 Design Philosophy

The estimation algorithms share common design principles:

1. **Sensitivity-first**: Prefer lower thresholds to avoid missed detections
2. **Robust statistics**: Use percentiles rather than moments to handle outliers
3. **Empirical validation**: All formulas derived from real meteor detection data
4. **Graceful degradation**: Apply sensible defaults when estimation fails

---

## 2. Automatic min_area Estimation

### 2.1 Purpose

The ``min_area`` parameter specifies the minimum contour area (in pixels²) required for a candidate to be considered. This filter eliminates single-pixel noise and small artifacts while preserving meteor trails.

The key insight is that **meteors produce motion-blurred trails larger than point-source stars**. By measuring the star size distribution, we can set a threshold that excludes stars while capturing meteors.

### 2.2 Algorithm Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       min_area ESTIMATION ALGORITHM                         │
└─────────────────────────────────────────────────────────────────────────────┘

  Sample Images                Star Detection               Size Distribution
 ┌─────────────┐             ┌─────────────┐              ┌─────────────────┐
 │ ★  ★    ★   │             │ ●  ●    ●   │              │ Frequency       │
 │    ★  ★     │  ────────▶  │    ●  ●     │  ────────▶   │    ▓            │
 │  ★      ★   │  98th %ile  │  ●      ●   │  Contour     │   ▓▓▓           │
 │     ★   ★   │  threshold  │     ●   ●   │  Analysis    │  ▓▓▓▓▓▓         │
 └─────────────┘             └─────────────┘              │ ▓▓▓▓▓▓▓▓▓       │
                                                          └──┬──────────────┘
                                                             │
                                    ┌────────────────────────┘
                                    │
                                    ▼
                    ┌───────────────────────────────┐
                    │  75th Percentile × 2.0        │
                    │                               │
                    │  Star: ~5 pixels² (typical)   │
                    │  ──────────────────────────   │
                    │  Meteor: >10 pixels² (motion) │
                    │                               │
                    │  min_area = max(P75×2, 10)    │
                    └───────────────────────────────┘
```

**Figure 2**: min_area estimation algorithm. Stars are detected using a 98th percentile brightness threshold, and the 75th percentile of star areas multiplied by 2.0 yields the minimum contour area for meteor candidates.

### 2.3 Implementation

```python
def estimate_min_area_from_samples(files, roi_mask, diff_threshold, sample_size=3):
    """
    Estimate optimal min_area from star size distribution.
    
    The algorithm detects stars in sample images and measures their areas.
    Since meteors are motion-blurred, they produce larger contours than
    point-source stars. The threshold is set above the star distribution.
    
    Args:
        files: List of RAW file paths
        roi_mask: Binary mask defining the region of interest
        diff_threshold: Previously estimated difference threshold
        sample_size: Number of images to analyze (default: 3)
    
    Returns:
        Estimated min_area value (pixels²)
    """
    all_star_areas = []
    
    # 1. Load sample images
    samples = [load_and_bin_raw_fast(files[i]) for i in range(sample_size)]
    
    # 2. Detect stars using bright pixel threshold
    for img in samples:
        roi_pixels = img[roi_mask == 255]
        threshold = np.percentile(roi_pixels, 98)  # Top 2% brightness
        _, star_mask = cv2.threshold(img, int(threshold), 255, cv2.THRESH_BINARY)
        
        # 3. Find and filter star contours
        contours, _ = cv2.findContours(star_mask, cv2.RETR_EXTERNAL, 
                                        cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if 2.0 <= area <= 100.0:  # Filter noise and artifacts
                all_star_areas.append(area)
    
    # 4. Calculate robust statistic
    p75 = np.percentile(all_star_areas, 75)
    
    # 5. Estimate min_area
    estimated = int(p75 * 2.0)
    estimated = max(estimated, DEFAULT_MIN_AREA)  # Ensure minimum
    estimated = np.clip(estimated, 3, 50)
    
    return estimated
```

### 2.4 Design Decisions

#### 2.4.1 Star Detection Threshold (98th Percentile)

The 98th percentile brightness threshold selects only the brightest 2% of pixels within the ROI:

| Percentile | Selected Content | Rationale |
|------------|-----------------|-----------|
| 50th | Sky background + noise | Too much noise |
| 90th | Faint stars + some noise | Still noisy |
| 98th | Bright stars only | Optimal balance |
| 99.9th | Only brightest stars | Too few samples |

#### 2.4.2 Size Filtering (2-100 pixels²)

```
┌─────────────────────────────────────────────────────────────────┐
│                    CONTOUR SIZE CLASSIFICATION                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  < 2 pixels²    │  Single-pixel noise, hot pixels               │
│                 │  → REJECT (not reliable star measurement)     │
│                                                                 │
│  2-100 pixels²  │  Actual stars (typical range for binned img)  │
│                 │  → ACCEPT (use for statistics)                │
│                                                                 │
│  > 100 pixels²  │  Large artifacts (clouds, light leaks)        │
│                 │  → REJECT (would skew statistics)             │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Figure 3**: Contour size classification for star detection. The 2-100 pixels² range captures actual stars while filtering noise and artifacts.

#### 2.4.3 75th Percentile × 2.0 Formula

The formula balances several considerations:

**Why 75th percentile (not median)?**
- More robust than median against small faint stars
- Represents "typical large star" in the distribution
- Less affected by detection threshold variations

**Why factor of 2.0?**
- Meteors are motion-blurred, producing elongated trails
- A 5-pixel star becomes a 10+ pixel meteor trail
- Provides safety margin for varying meteor speeds

**Mathematical basis:**

For a star (point source):

$$A_{star} \approx \pi r^2$$

For a meteor (motion blur):

$$A_{meteor} \approx \pi r^2 + L \times w$$

where $L$ = trail length, $w$ = trail width. For typical meteors: $L \times w > \pi r^2$, so meteor area is typically $> 2 \times$ star area.

### 2.5 Statistical Validation

**Test Configuration:**
- Camera: Olympus OM-1 (Micro Four Thirds)
- Lens: 24mm f/2.8
- ISO: 1600
- Exposure: 5 seconds

**Results:**

```
Sample Analysis:
  Images analyzed: 3
  Stars detected: 266 (after size filtering)

Size Distribution:
┌────────────────────────────────────────┐
│  Statistic      │  Value (pixels²)     │
├────────────────────────────────────────┤
│  Minimum        │  2.0                 │
│  Median         │  3.0                 │
│  Mean           │  4.8                 │
│  75th %ile      │  5.0                 │
│  90th %ile      │  10.0                │
│  Maximum        │  98.0                │
└────────────────────────────────────────┘

Estimation Process:
  Step 1: P75 = 5.0 pixels²
  Step 2: P75 × 2.0 = 10.0 pixels²
  Step 3: max(10.0, 10) = 10
  Step 4: clip(10, 3, 50) = 10 ✓

Detection Result: 2/2 actual meteors detected
```

---

## 3. Automatic min_line_score Estimation

### 3.1 Purpose

The ``min_line_score`` parameter defines the minimum total Hough line segment length required for meteor classification. This filter ensures that candidates exhibit sufficient linear structure.

The estimation leverages the relationship between **image geometry** and **expected meteor trail length**: longer focal lengths produce longer apparent trails, while wider fields of view compress trails.

### 3.2 Algorithm Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    min_line_score ESTIMATION ALGORITHM                      │
└─────────────────────────────────────────────────────────────────────────────┘

        Image Dimensions              Diagonal Calculation
       ┌───────────────┐             ┌─────────────────────────┐
       │               │             │                         │
       │   W pixels    │             │  D = √(W² + H²)         │
       │ ┌───────────┐ │             │                         │
       │ │           │H│  ────────▶  │  Example:               │
       │ │           │ │             │  2620×1956 → D = 3270   │
       │ └───────────┘ │             │                         │
       └───────────────┘             └────────────┬────────────┘
                                                  │
                                                  ▼
                                     ┌─────────────────────────┐
                                     │  Base Score = D × 0.025 │
                                     │  (2.5% of diagonal)     │
                                     └────────────┬────────────┘
                                                  │
                    ┌─────────────────────────────┼─────────────────────────┐
                    │                             │                         │
                    ▼                             ▼                         │
         ┌──────────────────┐         ┌──────────────────┐                  │
         │ No focal length  │         │ Focal length     │                  │
         │ specified        │         │ specified        │                  │
         ├──────────────────┤         ├──────────────────┤                  │
         │                  │         │                  │                  │
         │ score = base     │         │ factor = f/50    │                  │
         │                  │         │ score = base × f │                  │
         │                  │         │                  │                  │
         └────────┬─────────┘         └────────┬─────────┘                  │
                  │                            │                            │
                  └────────────┬───────────────┘                            │
                               │                                            │
                               ▼                                            │
                  ┌─────────────────────────┐                               │
                  │  clip(score, 40, 150)   │                               │
                  └─────────────────────────┘                               │
```

**Figure 4**: min_line_score estimation algorithm. The image diagonal determines the base score (2.5% coefficient), with optional focal length adjustment for field of view effects.

### 3.3 Implementation

```python
def estimate_min_line_score_from_image(image_shape, focal_length_mm=None):
    """
    Estimate optimal min_line_score from image geometry.
    
    The algorithm uses the image diagonal as a proxy for potential
    meteor trail length. Focal length adjustment accounts for the
    field of view effect on apparent trail length.
    
    Args:
        image_shape: Tuple of (height, width) in pixels
        focal_length_mm: Optional focal length in millimeters
    
    Returns:
        Estimated min_line_score value
    """
    # 1. Calculate image diagonal
    height, width = image_shape
    diagonal = sqrt(width**2 + height**2)
    
    # 2. Apply base coefficient (2.5% of diagonal)
    base_score = diagonal * 0.025
    
    # 3. Optional: Adjust for focal length
    if focal_length_mm:
        focal_factor = focal_length_mm / 50.0
        adjusted_score = base_score * focal_factor
    else:
        adjusted_score = base_score
    
    # 4. Clamp to reasonable range
    estimated = np.clip(adjusted_score, 40.0, 150.0)
    
    return estimated
```

### 3.4 Mathematical Foundation

#### 3.4.1 Image Diagonal Relationship

The image diagonal provides a scale-independent measure of image size:

$$D = \sqrt{W^2 + H^2}$$

| Resolution | Diagonal (pixels) | Base Score (2.5%) |
|-----------|-------------------|-------------------|
| 2620×1956 | 3,270 | 81.7 |
| 4000×3000 | 5,000 | 125.0 |
| 6000×4000 | 7,211 | 180.3 → 150 (clamped) |
| 8000×6000 | 10,000 | 250.0 → 150 (clamped) |

#### 3.4.2 Base Coefficient Derivation (2.5%)

The 2.5% coefficient was derived empirically from real meteor detection data:

```
Reference Data:
  Camera: Olympus OM-1
  Resolution: 2620×1956 pixels (after binning)
  Diagonal: 3270 pixels

Observed Meteor Scores:
  Meteor 1: 114.4 (confirmed)
  Meteor 2: 126.8 (confirmed)

Working Backward:
  Default threshold: 80.0
  Ratio: 80.0 / 3270 = 2.45%
  Rounded: 2.5% (for computational stability)

Validation:
  2.5% × 3270 = 81.7 ≈ 80.0 ✓
  Both meteors well above threshold ✓
```

**Physical interpretation:**
- Meteors typically traverse 2-5% of the image diagonal
- The 2.5% coefficient captures the lower bound
- Ensures detection of shorter/fainter meteors

#### 3.4.3 Focal Length Physics

The field of view (FOV) relationship explains why focal length affects apparent trail length:

```
                    Wide-Angle (14mm)                Telephoto (50mm)
                   ┌─────────────────┐              ┌─────────────────┐
                   │                 │              │                 │
    Meteor ───────▶│  ╲              │              │      ╲          │
    Path           │   ╲  Short      │              │       ╲  Long   │
                   │    ╲  trail     │              │        ╲ trail  │
                   │                 │              │         ╲       │
                   └─────────────────┘              └─────────────────┘
                   
                   Large FOV (~104°)                Narrow FOV (~40°)
                   Meteor crosses small             Meteor crosses large
                   fraction of frame                fraction of frame
```

**FOV Formula:**

$$\text{Horizontal FOV} \approx 2 \times \arctan\left(\frac{\text{sensor}_{\text{width}}}{2 \times f}\right)$$

**Focal Length Examples (35mm full-frame):**

| Focal Length | FOV | Trail Relative Length |
|-------------|-----|----------------------|
| 14mm | ~104° | Short (wide view) |
| 24mm | ~74° | Moderate |
| 35mm | ~54° | Standard |
| 50mm | ~40° | Baseline (1.0×) |
| 85mm | ~24° | Long (narrow view) |

#### 3.4.4 Adjustment Factor

The focal length adjustment normalizes to a 50mm baseline:

$$\text{focal}_{\text{factor}} = \frac{f}{50}$$

| Focal Length | Factor | Effect on Threshold |
|-------------|--------|---------------------|
| 14mm | 0.28 | Reduce to 28% (shorter trails expected) |
| 24mm | 0.48 | Reduce to 48% |
| 35mm | 0.70 | Reduce to 70% |
| 50mm | 1.00 | Baseline (no change) |
| 85mm | 1.70 | Increase to 170% (longer trails expected) |
| 135mm | 2.70 | Increase to 270% → clamped to 150 |

### 3.5 Clamp Range Rationale

#### Lower Bound (40.0)

- Ensures minimum detection sensitivity
- Prevents false positives from very short line segments
- Derived from minimum detectable meteor trail length
- Applies to ultra-wide lenses where trails are compressed

#### Upper Bound (150.0)

- Prevents excessive thresholds that miss real meteors
- Maintains reasonable sensitivity for telephoto lenses
- Validated with 85-135mm lens scenarios
- Accounts for slower/fainter meteors at any focal length

### 3.6 Real-World Validation

**Test Case: Olympus OM-1, 24mm f/2.8, ISO 1600**

**Without focal length specification:**
```
Input:
  Image dimensions: 2620×1956 pixels
  Focal length: Not specified

Calculation:
  Diagonal = √(2620² + 1956²) = 3270 pixels
  Base score = 3270 × 0.025 = 81.7
  Final (no adjustment) = 81.7

Validation:
  Actual meteor scores: 114.4, 126.8
  Margin above threshold: ~40%
  Result: 2/2 detected ✓
```

**With focal length specification (24mm):**
```
Input:
  Image dimensions: 2620×1956 pixels
  Focal length: 24mm

Calculation:
  Diagonal = 3270 pixels
  Base score = 3270 × 0.025 = 81.7
  Focal factor = 24/50 = 0.48
  Adjusted score = 81.7 × 0.48 = 39.2
  Final (clamped) = 40.0

Validation:
  Actual meteor scores: 114.4, 126.8
  Margin above threshold: ~185%
  Result: 2/2 detected ✓ (with extra safety margin)
```

---

## 4. Focal Length Support

### 4.1 Command-Line Interface

```bash
# Basic usage with auto-parameters
python detect_meteors_cli.py --auto-params

# With focal length specification
python detect_meteors_cli.py --auto-params --focal-length 24

# Focal length affects only min_line_score
python detect_meteors_cli.py --auto-params --focal-length 14  # Ultra-wide
python detect_meteors_cli.py --auto-params --focal-length 85  # Telephoto
```

### 4.2 Parameter Interaction

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    FOCAL LENGTH PARAMETER INTERACTION                       │
└─────────────────────────────────────────────────────────────────────────────┘

  --focal-length VALUE
         │
         ▼
  ┌──────────────────────────────────────────────────────────────────────────┐
  │                                                                          │
  │   diff_threshold    │   NOT AFFECTED                                     │
  │   (noise-based)     │   Depends on: frame differences, ISO, sensor       │
  │                                                                          │
  │   min_area          │   NOT AFFECTED                                     │
  │   (star-based)      │   Depends on: star size distribution, PSF          │
  │                                                                          │
  │   min_line_score    │   MODIFIED by focal_factor = focal_length/50       │
  │   (geometry-based)  │   Wide-angle → lower threshold                     │
  │                     │   Telephoto → higher threshold                     │
  │                                                                          │
  └──────────────────────────────────────────────────────────────────────────┘
```

**Figure 5**: Focal length parameter interaction. Only min_line_score is affected by focal length specification; diff_threshold and min_area are derived from image statistics independent of optical configuration.

### 4.3 Expected Behavior by Lens Type

| Lens Category | Focal Length | Factor | Typical Score | Primary Use Case |
|--------------|-------------|--------|---------------|------------------|
| Ultra-wide | 8-14mm | 0.16-0.28 | 40 (min) | All-sky cameras, meteor showers |
| Wide-angle | 16-24mm | 0.32-0.48 | 40-50 | Meteor shower monitoring |
| Standard | 28-35mm | 0.56-0.70 | 55-70 | General astrophotography |
| Normal | 50mm | 1.00 | 80-100 | Baseline reference |
| Short telephoto | 85-100mm | 1.70-2.00 | 135-150 | Radiant targeting |
| Telephoto | 135mm+ | 2.70+ | 150 (max) | Specific object tracking |

---

## 5. Path to Physics-Based Optimization

### 5.1 Limitations of Image-Based Estimation

The v1.3 estimation system relies on **empirical image analysis**, which has inherent limitations:

| Limitation | Description | Impact |
|-----------|-------------|--------|
| Camera-agnostic | No sensor-specific calibration | Suboptimal for extreme sensors |
| ISO-unaware | ``diff_threshold`` doesn't adapt to noise level | May miss faint meteors at low ISO |
| Exposure-unaware | ``min_area`` doesn't account for star trailing | May reject trailed stars as meteors |
| Manual focal length | Requires user to specify lens characteristics | User burden, potential errors |

### 5.2 Vision for EXIF Integration

Version 1.3 documented a roadmap for **EXIF metadata integration**, enabling:

1. **Automatic focal length extraction** from RAW files
2. **ISO-dependent threshold adjustment** for noise characteristics
3. **Exposure-time corrections** for star trailing effects
4. **Camera-specific calibration** profiles

### 5.3 Implementation Status

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      EXIF INTEGRATION ROADMAP                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   v1.3 (This Document)                                                      │
│   ├── ✅ Manual --focal-length option                                       │
│   ├── ✅ Geometry-based min_line_score estimation                           │
│   └── 📋 EXIF integration planned                                           │
│                                                                             │
│   v1.4 (Implemented)                                                        │
│   ├── ✅ Automatic EXIF metadata extraction                                 │
│   ├── ✅ NPF Rule integration (physics-based)                               │
│   ├── ✅ Star trail length calculation                                      │
│   ├── ✅ Meteor trail estimation (3× star rate)                             │
│   └── ✅ Shooting quality scoring                                           │
│                                                                             │
│   See: [[Technical Processing Overview v1.4 Additions]]                     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Figure 6**: EXIF integration roadmap. v1.3 introduced manual focal length support, while v1.4 implemented full EXIF extraction and NPF Rule-based physics optimization.

---

## 6. Summary

Version 1.3 completed the auto-parameter estimation framework by introducing algorithms for ``min_area`` and ``min_line_score`` estimation:

**min_area Estimation:**
- Derives threshold from star size distribution
- Uses 75th percentile × 2.0 formula
- Exploits motion blur difference between stars and meteors
- Range: [3, 50] pixels²

**min_line_score Estimation:**
- Based on image diagonal geometry
- Optional focal length adjustment for FOV effects
- Uses 2.5% coefficient derived from real meteor data
- Range: [40, 150]

These image-based empirical approaches provide robust parameter estimation without requiring external metadata. The subsequent v1.4 release built upon this foundation with physics-based NPF Rule optimization, leveraging EXIF metadata for even more accurate parameter tuning.

---

## References

### Internal Documents

1. [[Technical Processing Overview|Technical Processing Overview]] — Main system architecture and algorithms
2. [[Physics‐Based Optimization (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]] — NPF Rule and EXIF metadata integration
3. [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]] — Sensor presets and fisheye correction

### Technical Background

4. OpenCV Documentation. "Structural Analysis and Shape Descriptors." https://docs.opencv.org/

5. Bradski, G. & Kaehler, A. (2008). *Learning OpenCV: Computer Vision with the OpenCV Library*. O'Reilly Media.

---

*Document Version: 2.1*  
*Last Updated: 2025-12-29*  
*Software Version: 1.6.6*
