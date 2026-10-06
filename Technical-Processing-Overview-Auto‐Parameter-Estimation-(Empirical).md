# Technical Processing Overview: Auto-Parameter Estimation (Empirical)

[[日本語|Technical Processing Overview Auto‐Parameter Estimation (Empirical) (日本語)]]



## Auto-Parameter Estimation Extensions

### Abstract

Version 1.3 extended image-based estimation to contour area and line score. The functions remain the fallback when the CLI cannot obtain the metadata needed to compute an NPF recommendation. They supply initial settings from sample differences, bright-contour sizes, and image dimensions. This page distinguishes implemented heuristics from general physical laws. For the full pipeline, see [[Technical Processing Overview|Technical Processing Overview]].

## 1. Introduction

### 1.1 Motivation

Manual tuning can require repeated runs. Image-based estimates give a reproducible starting point without requiring lens metadata. They are not guaranteed optimal for every scene, and a short initial sample may not represent a changing night sky.

### 1.2 Estimation Strategy

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ INITIAL SAMPLES                                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Analysis images + selected sky ROI                                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
              ┌──────────────────────────────┴──────────────────────────────┐
              ▼                              ▼                              ▼
┌──────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────────────┐
│ NOISE                    │   │ BRIGHT CONTOURS          │   │ GEOMETRY                 │
├──────────────────────────┤   ├──────────────────────────┤   ├──────────────────────────┤
│ Up to 5 files            │   │ Up to 3 files            │   │ Binned width/height      │
│ Adjacent differences     │   │ ROI brightness P98       │   │ Diagonal x 0.025         │
│ min(P98,mean+1.5*SD,     │   │ Areas in [2,100]         │   │ Optional f / 50          │
│     3 x median)          │   │ 2 x area P75             │   │ clip to [40,150]         │
│ SD = std. deviation      │   │ floor 10, clip [8,50]    │   │                          │
│ clip to [3,18]           │   │                          │   │                          │
└──────────────────────────┘   └──────────────────────────┘   └──────────────────────────┘
              │                              │                              │
              └──────────────────────────────┬──────────────────────────────┘
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ STARTING PARAMETERS                                                                    │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ diff_threshold              min_area               min_line_score                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 1. Three image-based estimators**

**Diagram notes.** Three complementary estimators. Difference estimation uses up to five initial files, with at least two successfully loaded. It selects the minimum of integer P98, mean+1.5σ, and 3×median, clamped to [3, 18]. Too few valid samples return the default threshold 8.

### 1.3 Design Philosophy

Lower thresholds favor sensitivity but may increase false positives. Percentiles reduce dependence on extreme values; they do not make every distribution robust or imply a specific noise law. Numeric coefficients are tuning choices reflected in source and tests. Loading failures and insufficient samples use defaults, but an empty or unsuitable ROI is not guaranteed to be handled by every estimation function.

## 2. Automatic min_area Estimation

### 2.1 Purpose

`min_area` is a strict lower bound on contour polygon area in binned-image pixels². Small structures are rejected. Bright contours in sample images act as a size reference; the routine does not verify that every sampled contour is a star or that every meteor is larger than those contours.

### 2.2 Algorithm Overview

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. Load samples                                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Up to 3 files; failed loads skipped                                                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. Bright foreground within ROI                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ ROI pixels >= 100? -> brightness threshold = P98                                       │
│ Threshold image -> uint8 mask AND ROI -> external contours                             │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 3. Select reference sizes                                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Keep 2 <= contourArea <= 100 (pixels^2)                                                │
│ Retained contours >= 10? NO -> return default 10                                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 4. Calculate area threshold                                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ YES -> twice the 75th percentile of retained contour areas                             │
│ max(int(2 x P75), 10) -> clip [8,50] -> min_area                                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 2. Bright-contour area estimation**

Load up to three files → determine ROI brightness P98 → threshold the full image and apply ROI → extract external contours → retain areas in [2, 100] → require at least ten retained contours → compute twice P75 → enforce default floor 10 → clamp to [8, 50].

**Diagram notes.** The area-estimation sequence. `diff_threshold` is accepted by the function signature but is not used in the current calculation.

### 2.3 Implementation

The following executable excerpt operates on already-loaded samples. The production function additionally limits sample count, catches loading failures, and prints statistics.

```python
import cv2
import numpy as np

def estimate_area_from_loaded_samples(samples, roi_mask):
    areas = []
    for image in samples:
        roi_pixels = image[roi_mask == 255]
        if len(roi_pixels) < 100:
            continue
        threshold = int(np.percentile(roi_pixels, 98))
        _, mask = cv2.threshold(image, threshold, 255, cv2.THRESH_BINARY)
        mask = cv2.bitwise_and(mask.astype(np.uint8), roi_mask)
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        for contour in contours:
            area = cv2.contourArea(contour)
            if 2.0 <= area <= 100.0:
                areas.append(area)
    if len(areas) < 10:
        return 10
    return int(np.clip(max(int(np.percentile(areas, 75) * 2), 10), 8, 50))
```

### 2.4 Design Decisions

#### 2.4.1 Star Detection Threshold (98 th Percentile)

The ROI’s 98 th brightness percentile selects a bright tail of the sampled image. It avoids choosing a fixed intensity for all cameras, but saturation, light pollution, and clouds can alter the selected contours. It is not the frame-difference threshold.

#### 2.4.2 Size Filtering (2-100 pixels²)

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ CONTOUR AREA (binned-image pixels^2)                                                   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Area < 2             -> omit tiny contours                                             │
│ 2 <= area <= 100     -> retain for size statistics                                     │
│ Area > 100           -> omit large contours                                            │
│                                                                                        │
│ Retained contours can still include artifacts.                                         │
│ Contour polygon area is not the foreground-pixel count.                                │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 3. Size filtering is a reference selection, not star identification**

Contours below 2 or above 100 pixels² are omitted from size statistics. This suppresses tiny and large structures; it does not prove that the remaining objects are stars. A contour area is not interchangeable with a count of bright pixels.

#### 2.4.3 75 th Percentile × 2.0 Formula

$$
A_{min}=\operatorname{clip}(\max(\lfloor 2P_{75}\rfloor,10),8,50).
$$

P75 represents the larger portion of selected contours; twice that value sets a conservative size filter. Neither the percentile nor the multiplier is a physical constant. An idealized swept point-spread footprint has area roughly $\pi r^2+Lw$, but brightness thresholding and opening determine the measured contour, so this expression cannot guarantee a 2× area ratio.

### 2.5 Statistical Validation

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Illustrative sampled distribution                                                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Suppose at least 10 accepted contours; area P75 = 5 pixels^2                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Compute                                                                                │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ int(2 x 5) = 10 -> max(10, default 10) = 10                                            │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ Range guard                                                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ clip(10, 8, 50) = 10                                                                   │
│ P75 below 5 still yields at least 10 with the default floor                            │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 4. Area arithmetic: illustrative P75, not an accuracy benchmark**

For an illustrative P75 area of 5 pixels², twice P75 is 10, the default floor remains 10, and clamping leaves 10. Smaller P75 values still produce at least 10 with the current default. This arithmetic example is not a labeled-data accuracy evaluation. Historical counts of sampled stars and “2/2” detections require traceable data and settings before they can support a validation claim.

## 3. Automatic min_line_score Estimation

### 3.1 Purpose

The line-score threshold limits acceptance based on summed Hough segment lengths. Image diagonal supplies a resolution-dependent starting scale. Focal-length scaling is an optional heuristic; because the score can include overlapping lines, it is not a direct measurement of one meteor’s length.

### 3.2 Algorithm Overview

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ BINNED IMAGE GEOMETRY                                                                  │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ W = 2620 px, H = 1956 px                                                               │
│ Diagonal D = sqrt(W^2 + H^2) = 3269.61 px                                              │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ BASE SCALE                                                                             │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ B = D x 0.025 = 81.74                                                                  │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ OPTIONAL FOCAL SCALE                                                                   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ No focal value: k = 1                                                                  │
│ Supplied equivalent focal f: k = f / 50                                                │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ FINAL THRESHOLD                                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ min_line_score = clip(B x k, 40, 150)                                                  │
│ 24 mm: 81.74 x 0.48 = 39.24 -> 40.0                                                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 5. Image geometry to line-score threshold**

$$
D=\sqrt{W^2+H^2},\quad B=0.025D,\quad S_{min}=\operatorname{clip}(Bk,40,150),
$$

where $k=f/50$ if focal length is supplied, otherwise $k=1$. W and H are binned dimensions.

**Diagram notes.** Geometry-based estimation, with focal scaling before clamping.

### 3.3 Implementation

```python
import math

def estimate_line_score(image_shape, focal_length_mm=None):
    height, width = image_shape
    score = math.hypot(width, height) * 0.025
    if focal_length_mm:
        score *= focal_length_mm / 50.0
    return max(40.0, min(150.0, score))
```

### 3.4 Mathematical Foundation

#### 3.4.1 Image Diagonal Relationship

| W×H | Diagonal (px) | Unscaled base / clamped score |
| --- | --- | --- |
| 2620×1956 | 3269.61 | 81.74 |
| 4000×3000 | 5000.00 | 125.00 |
| 6000×4000 | 7211.10 | 180.28 → 150 |
| 8000×6000 | 10000.00 | 250.00 → 150 |

#### 3.4.2 Base Coefficient Derivation (2.5%)

The source records a reduction from 4% to 2.5% based on detection feedback. For a 3269.61-pixel diagonal, the default score 80 is about 2.45%. This explains the scale of the choice; it does not establish that meteors generally span 2–5% of an image or that shorter trails are always detected.

#### 3.4.3 Focal Length Physics

```text
┌────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ WIDE ANGLE: 14 mm                      │      │ LONGER FOCAL: 50 mm                    │
├────────────────────────────────────────┤      ├────────────────────────────────────────┤
│ 36 mm-wide sensor                      │      │ Same sensor/resolution                 │
│ FOV about 104 degrees                  │      │ FOV about 40 degrees                   │
│                                        │      │                                        │
│ +-------------------+                  │      │ +-------------------+                  │
│ |    --             |                  │      │ |    --------       |                  │
│ |                   |                  │      │ |                   |                  │
│ +-------------------+                  │      │ +-------------------+                  │
│ Shorter central                        │      │ Longer central                         │
│ pixel displacement                     │      │ pixel displacement                     │
└────────────────────────────────────────┘      └────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ SAME ANGULAR MOTION, CENTRAL FIELD                                                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Schematic, not a predicted meteor length. Fisheye uses another mapping.                │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 6. The same angular motion at different focal lengths**

For a rectilinear lens, horizontal FOV is

$$
2\arctan(s/(2 f)),
$$

with sensor width s and actual focal length f. At a fixed sensor/resolution, a longer focal length generally increases pixel displacement for the same central angular motion. For a 36 mm-wide sensor: 14 mm ≈104°, 24 mm ≈74°, 35 mm ≈54°, 50 mm ≈40°, and 85 mm ≈24°. This formula does not model fisheye projection.

#### 3.4.4 Adjustment Factor

The implemented f/50 factors are 0.28 (14 mm), 0.48 (24 mm), 0.70 (35 mm), 1.00 (50 mm), 1.70 (85 mm), and 2.70 (135 mm), applied before the [40, 150] limits. These are threshold multipliers, not exact FOV ratios. The CLI describes `--focal-length` as 35 mm-equivalent focal length; do not confuse f/50 here with the separate sensor crop-factor option.

### 3.5 Clamp Range Rationale

#### Lower Bound (40.0)

A floor of 40 prevents the geometry estimate from becoming arbitrarily small. It excludes weak linear structure but can also reject a real short or faint trail.

#### Upper Bound (150.0)

A ceiling of 150 prevents large images or focal-length factors from producing arbitrarily high thresholds. These bounds are tuning safeguards, not proven optical detection limits.

### 3.6 Real-World Validation

For 2620×1956, the unadjusted result is 81.74. Supplying 24 mm gives 39.24 before clamping and 40.0 after it. A line score of 114.4 or 126.8 exceeds either value, but score alone does not prove acceptance: a contour must also pass area and aspect-ratio tests. Use labeled samples to evaluate missed events and false candidates separately.

## 4. Focal Length Support

### 4.1 Command-Line Interface

```bash
python detect_meteors_cli.py --auto-params
python detect_meteors_cli.py --auto-params --focal-length 24
```

The second command supplies 24 mm equivalent focal length. When an NPF recommendation can be computed, it affects the metadata-based path instead of forcing the geometry estimator.

### 4.2 Parameter Interaction

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ --focal-length (35mm-equivalent mm)                                                    │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ EMPIRICAL PATH                      NPF / METADATA PATH                                │
│ diff_threshold: sample differences   ISO + exposure + overshoot                        │
│ min_area: sampled contour sizes      trail + focal + overshoot                         │
│ min_line_score: diagonal x f/50       trail proxy + focal + exposure                   │
│                                                                                        │
│ Only line score changes directly with f in the empirical path.                         │
│ In the NPF path, focal length can affect all three estimates.                          │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 7. Where focal length affects parameter estimates**

Within the empirical fallback, focal length directly changes only `min_line_score`; `diff_threshold` uses sampled differences and `min_area` uses sampled bright contours. In the NPF branch, focal length can affect all three settings. The two branches should not be conflated.

### 4.3 Expected Behavior by Lens Type

Wide-angle factors lower the line-score estimate, subject to the floor. Telephoto factors raise it, subject to the ceiling. Actual usefulness depends on resolution, field position, motion direction, brightness, and Hough segmentation; these factors do not predict every trail.

## 5. Path to Physics-Based Optimization

### 5.1 Limitations of Image-Based Estimation

Initial samples can contain foreground motion, clouds, unusually bright stars, or transients. A global diagonal-based score ignores aperture, exposure, ISO, projection, and local scale. The estimated settings should be checked against representative detections.

### 5.2 Vision for EXIF Integration

Metadata makes the optical setup explicit and permits exposure/trail heuristics. It does not replace image validation or make coefficients universally optimal. Per-image adaptation would be additional work beyond the current startup estimation.

### 5.3 Implementation Status

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ v1.3: IMAGE-BASED ESTIMATION                                                           │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Sample differences -> threshold                                                        │
│ Bright-contour sizes -> area                                                           │
│ Binned geometry + manual focal value -> line score                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ v1.4: METADATA-BASED HEURISTICS                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ EXIF + NPF recommendation + star-trail proxy                                           │
│ ISO / exposure / focal / overshoot adjustments                                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ v1.5: SENSOR AND OPTICS SETUP                                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Presets + override warnings + fisheye scalar estimates                                 │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ CURRENT BEHAVIOR                                                                       │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ No NPF recommendation? -> retain image-based fallback                                  │
│ Estimates remain starting settings that need image review                              │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 8. Estimation evolution and the fallback that remains**

v1.4 added EXIF extraction, NPF assessment, star-trail estimates, and metadata-based threshold heuristics. v1.5 added sensor presets and fisheye estimate adjustments. The empirical estimators remain available as fallback. See [[Physics‐Based Optimization (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]] and [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]].

## 6. Summary

Area estimation uses selected bright-contour sizes with P75×2, a default floor, and range limits. Line-score estimation uses image diagonal×0.025, optional focal scaling, and [40, 150] limits. These are reproducible starting heuristics with known assumptions, rather than validated physical predictions of meteor size.

## References

### Internal Documents

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Physics‐Based Optimization (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]

- [meteor_core/pipeline.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/pipeline.py)
- [detect_meteors_cli.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/detect_meteors_cli.py)

### Technical Background

- [OpenCV shape descriptors](https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html)
- Bradski & Kaehler (2008), *Learning OpenCV*, O’Reilly Media.

---

Last reviewed: 2026-10-06 · Software version: 1.6.10
