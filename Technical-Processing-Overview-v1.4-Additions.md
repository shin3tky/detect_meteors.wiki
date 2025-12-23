# Technical Processing Overview - v1.4 Additions

## NPF Rule-based Scientific Optimization

### Abstract

Version 1.4.1 introduced a physics-based approach to parameter optimization, marking the transition from empirical image-based estimation (v1.3.1) to scientifically-grounded optimization. This document describes the NPF Rule integration, EXIF metadata extraction, star trail physics, meteor speed modeling, and the comprehensive shooting quality assessment system. These physics-informed techniques provide more accurate parameter tuning by leveraging actual camera and lens characteristics.

For the complete system architecture, see [[Technical Processing Overview|Technical Processing Overview]].

---

## 1. Introduction

### 1.1 Evolution from Empirical to Physics-Based Optimization

Version 1.3.1 established auto-parameter estimation using image statistics. While effective, this approach had limitations:

| Limitation | v1.3.1 Approach | v1.4.1 Solution |
|-----------|-----------------|-----------------|
| Camera-agnostic | Generic thresholds | EXIF-aware calibration |
| ISO-unaware | Fixed noise model | ISO-based adjustment |
| Exposure-unaware | No trail consideration | NPF Rule physics |
| Manual focal length | CLI option required | Automatic EXIF extraction |

### 1.2 NPF Rule Foundation

The **NPF Rule** (Nightscape Photography Formula), developed by Frédéric Michaud of the Société Astronomique du Havre, provides a physics-based formula for calculating the maximum exposure time before star trailing becomes visible. This replaces empirical rules like the "500 Rule" with sensor-specific calculations.

### 1.3 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                 NPF RULE-BASED OPTIMIZATION PIPELINE (v1.4.1)               │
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
                    └──────────────┬───────────────┘
                                   │
                                   ▼
                    ┌──────────────────────────────┐
                    │   SHOOTING QUALITY SCORE     │
                    │                              │
                    │  Score = NPF × ISO × Focal   │
                    │                              │
                    │  EXCELLENT: ≥0.80            │
                    │  GOOD:      ≥0.60            │
                    │  FAIR:      ≥0.40            │
                    │  POOR:      <0.40            │
                    └──────────────────────────────┘
```

---

## 2. EXIF Metadata Extraction

### 2.1 Purpose

Automatic extraction of shooting conditions from RAW files eliminates manual configuration and enables physics-based parameter optimization.

### 2.2 Supported Metadata

```python
EXIF_METADATA = {
    'focal_length': float,          # Actual focal length (mm)
    'focal_length_35mm': float,     # 35mm equivalent focal length (mm)
    'iso': int,                     # ISO sensitivity
    'exposure_time': float,         # Exposure time (seconds)
    'f_number': float,              # Aperture F-number
    'camera_make': str,             # Camera manufacturer
    'camera_model': str,            # Camera model
    'lens_model': str,              # Lens model (if available)
    'image_width': int,             # Image width (pixels)
    'image_height': int,            # Image height (pixels)
}
```

### 2.3 Multi-Strategy Extraction

The system employs a fallback chain for maximum RAW format compatibility:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     EXIF EXTRACTION STRATEGY CHAIN                          │
└─────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │ STRATEGY 1: Embedded JPEG Thumbnail (Primary)                           │
  ├─────────────────────────────────────────────────────────────────────────┤
  │ Method: rawpy.extract_thumb() → PIL.Image → EXIF                        │
  │ Pros:   Fastest, works with most RAW formats                            │
  │ Cons:   Some metadata may be stripped, not all RAW have thumbnails      │
  └───────────────────────────────┬─────────────────────────────────────────┘
                                  │ Failed?
                                  ▼
  ┌─────────────────────────────────────────────────────────────────────────┐
  │ STRATEGY 2: Direct PIL/EXIF Read (Fallback)                             │
  ├─────────────────────────────────────────────────────────────────────────┤
  │ Method: PIL.Image.open(raw_path) → _getexif()                           │
  │ Pros:   Direct file access, may work when thumbnail fails               │
  │ Cons:   Limited format support, slower                                  │
  └───────────────────────────────┬─────────────────────────────────────────┘
                                  │ Failed?
                                  ▼
  ┌─────────────────────────────────────────────────────────────────────────┐
  │ STRATEGY 3: rawpy Image Dimensions (Last Resort)                        │
  ├─────────────────────────────────────────────────────────────────────────┤
  │ Method: rawpy.imread().sizes → width, height                            │
  │ Pros:   Always works, at least provides geometry                        │
  │ Cons:   No shooting parameters, falls back to v1.3.1 estimation         │
  └─────────────────────────────────────────────────────────────────────────┘
```

### 2.4 EXIF Tag Mapping

| Metadata Field | EXIF Tag Name | Tag ID | Processing |
|---------------|---------------|--------|------------|
| `focal_length` | FocalLength | 0x920a (37386) | `float(value)` |
| `focal_length_35mm` | FocalLengthIn35mmFilm | 0xa405 (41989) | `int(value)` |
| `iso` | ISOSpeedRatings | 0x8827 (34855) | `int(value)` |
| `exposure_time` | ExposureTime | 0x829a (33434) | `float(num/denom)` |
| `f_number` | FNumber | 0x829d (33437) | `float(num/denom)` |
| `camera_make` | Make | 0x010f (271) | `str(value)` |
| `camera_model` | Model | 0x0110 (272) | `str(value)` |
| `lens_model` | LensModel | 0xa434 (42036) | `str(value)` |

### 2.5 Fallback Defaults

When EXIF extraction fails, the system applies conservative defaults:

| Parameter | Default Value | Rationale |
|-----------|--------------|-----------|
| Focal length | CLI `--focal-length` or None | User override priority |
| ISO | 1600 | Common astrophotography setting |
| Exposure | 10.0s | Typical meteor capture exposure |
| Aperture | f/2.8 | Common fast lens aperture |
| Dimensions | rawpy extraction | Always available |

If critical metadata is missing, the system reverts to v1.3.1 image-based estimation.

---

## 3. NPF Rule Integration

### 3.1 Scientific Foundation

The NPF Rule accounts for three physical factors affecting star trailing:

1. **Aperture diffraction**: Larger apertures produce smaller Airy disks
2. **Pixel sampling**: Smaller pixels resolve finer details
3. **Focal length magnification**: Longer lenses magnify apparent motion

### 3.2 NPF Formula

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           NPF RULE FORMULA                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                        (35 × N) + (30 × p)                                  │
│              t_max  =  ─────────────────────                                │
│                              f_35mm                                         │
│                                                                             │
│  Where:                                                                     │
│    t_max   = Maximum exposure time (seconds)                                │
│    N       = Aperture F-number (e.g., 2.8)                                  │
│    p       = Pixel pitch in micrometers (μm)                                │
│    f_35mm  = Focal length in 35mm equivalent (mm)                           │
│                                                                             │
├─────────────────────────────────────────────────────────────────────────────┤
│  Coefficient Origins:                                                       │
│    35 = Aperture coefficient (diffraction limit, PSF characteristics)       │
│    30 = Pixel pitch coefficient (Nyquist sampling, motion blur)             │
│                                                                             │
│  Physical Basis:                                                            │
│    Earth's sidereal rotation: 15°/hour = 0.00417°/second                    │
│    Maximum acceptable trail: ~1-2 pixels                                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 3.3 Implementation

```python
def calculate_npf_rule(focal_length_mm: float, 
                       aperture: float, 
                       pixel_pitch_um: float) -> float:
    """
    Calculate NPF recommended maximum exposure time.
    
    Args:
        focal_length_mm: Focal length in 35mm equivalent (mm)
        aperture: F-number (aperture value)
        pixel_pitch_um: Pixel pitch in micrometers (μm)
    
    Returns:
        Recommended maximum exposure time in seconds
    """
    if focal_length_mm <= 0 or aperture <= 0 or pixel_pitch_um <= 0:
        return 0.0
    
    numerator = (35 * aperture) + (30 * pixel_pitch_um)
    npf_time = numerator / focal_length_mm
    
    return npf_time


def calculate_pixel_pitch(sensor_width_mm: float, image_width_px: int) -> float:
    """
    Calculate pixel pitch in micrometers (μm).
    
    Formula: pixel_pitch = (sensor_width_mm × 1000) / image_width_px
    """
    return (sensor_width_mm * 1000.0) / image_width_px
```

### 3.4 NPF Compliance Evaluation

```python
def evaluate_npf_compliance(exposure_time_sec: float,
                           npf_recommended_sec: float) -> Tuple[str, float]:
    """
    Evaluate actual exposure against NPF recommendation.
    
    Returns:
        Tuple of (compliance_level, overshoot_factor)
    """
    if npf_recommended_sec <= 0:
        return "UNKNOWN", 0.0
    
    overshoot_factor = exposure_time_sec / npf_recommended_sec
    
    if overshoot_factor <= 1.0:
        return "OK", overshoot_factor
    elif overshoot_factor <= 1.5:
        return "WARNING", overshoot_factor
    else:
        return "CRITICAL", overshoot_factor
```

**Compliance Levels:**

| Level | Overshoot Factor | Star Trailing | Detection Impact |
|-------|-----------------|---------------|------------------|
| OK | ≤1.0× | Minimal | Optimal parameters |
| WARNING | 1.0×-1.5× | Minor | Slight adjustment needed |
| CRITICAL | >1.5× | Significant | Major adjustment needed |

### 3.5 Real-World Example

**Test Case**: Olympus OM-1, 24mm f/2.8, ISO 1600, 5s exposure

```
Step 1: Calculate pixel pitch
  sensor_width = 17.3 mm (Micro Four Thirds)
  image_width = 5240 pixels
  pixel_pitch = (17.3 × 1000) / 5240 = 3.30 μm

Step 2: Calculate NPF recommended time
  numerator = (35 × 2.8) + (30 × 3.30) = 98 + 99 = 197
  npf_time = 197 / 24 = 8.2 seconds

Step 3: Evaluate compliance
  overshoot = 5.0 / 8.2 = 0.61×
  compliance = "OK" (0.61 ≤ 1.0)

Interpretation:
  Exposure is 39% under NPF limit → ideal conditions
  Expected star trailing: minimal
  Parameter optimization: can use more sensitive thresholds
```

---

## 4. Star Trail Physics

### 4.1 Physical Model

Stars appear to move across the sky due to Earth's rotation:

- **Sidereal rotation rate**: 15°/hour = 0.00417°/second
- **Full rotation**: 360° in 23h 56m 4s (sidereal day)

### 4.2 Trail Length Calculation

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     STAR TRAIL LENGTH CALCULATION                           │
└─────────────────────────────────────────────────────────────────────────────┘

                Earth Rotation                    Field of View
               ┌─────────────────┐              ┌─────────────────┐
               │                 │              │                 │
    Celestial  │    ★ ────▶ ★    │   Image      │ ┌─────────────┐ │
    Sphere     │   (15°/hour)    │   Plane      │ │    FOV      │ │
               │                 │              │ │  ◀─────▶    │ │
               └─────────────────┘              │ │             │ │
                                                │ └─────────────┘ │
                                                └─────────────────┘

  Trail Length Formula:

    1. angular_movement = 0.00417°/sec × exposure_time × cos(declination)

    2. FOV = 2 × arctan(36mm / (2 × focal_length))

    3. pixels_per_degree = image_width / FOV

    4. trail_length = angular_movement × pixels_per_degree
```

### 4.3 Implementation

```python
def estimate_star_trail_length(focal_length_mm: float,
                               exposure_time_sec: float,
                               image_width_px: int,
                               declination_deg: float = 0.0) -> float:
    """
    Estimate star trail length in pixels during exposure.
    
    Args:
        focal_length_mm: Focal length in 35mm equivalent (mm)
        exposure_time_sec: Exposure time in seconds
        image_width_px: Image width in pixels
        declination_deg: Declination in degrees (default: 0° = equator)
    
    Returns:
        Star trail length in pixels
    """
    if focal_length_mm <= 0 or exposure_time_sec <= 0 or image_width_px <= 0:
        return 0.0
    
    # Earth's rotation rate (degrees per second)
    EARTH_ROTATION_DEG_PER_SEC = 15.0 / 3600.0  # 0.00417°/sec
    
    # Angular movement during exposure
    star_movement_deg = EARTH_ROTATION_DEG_PER_SEC * exposure_time_sec
    
    # Declination correction
    declination_factor = math.cos(math.radians(declination_deg))
    star_movement_deg *= declination_factor
    
    # Field of view (35mm equivalent)
    sensor_width_35mm = 36.0  # mm
    fov_rad = 2 * math.atan(sensor_width_35mm / (2 * focal_length_mm))
    fov_deg = math.degrees(fov_rad)
    
    # Convert to pixels
    pixels_per_degree = image_width_px / fov_deg
    trail_length_px = star_movement_deg * pixels_per_degree
    
    return trail_length_px
```

### 4.4 Declination Effects

Stars near the celestial poles move slower due to the cosine factor:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        DECLINATION CORRECTION FACTOR                        │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Declination    cos(dec)    Effect                                          │
│  ────────────────────────────────────────────────────────                   │
│  0° (equator)   1.000       Full rotation effect                            │
│  30°            0.866       13% slower apparent motion                      │
│  45°            0.707       29% slower apparent motion                      │
│  60°            0.500       50% slower apparent motion                      │
│  90° (pole)     0.000       No apparent motion (circumpolar)                │
│                                                                             │
│  Note: Current implementation assumes dec=0° (worst case)                   │
│        Future versions may extract GPS for accurate declination             │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.5 Calculation Example

**Test Case**: Olympus OM-1, 24mm, 5s exposure

```
Step 1: Angular movement
  rotation_rate = 15.0 / 3600.0 = 0.00417°/sec
  exposure = 5.0 sec
  angular_movement = 0.00417 × 5.0 = 0.0208°

Step 2: Declination correction (assume equator, dec=0°)
  declination_factor = cos(0°) = 1.0
  angular_movement = 0.0208° × 1.0 = 0.0208°

Step 3: Field of view
  sensor_width = 36.0 mm (35mm equivalent)
  focal_length = 24 mm
  FOV = 2 × arctan(36 / (2 × 24)) = 2 × arctan(0.75) = 73.74°

Step 4: Pixels per degree
  image_width = 5240 px (full resolution)
  pixels_per_degree = 5240 / 73.74 = 71.05 px/°

Step 5: Trail length
  trail_length = 0.0208° × 71.05 px/° = 1.48 pixels

After 2×2 binning:
  binned_trail = 1.48 / 2 ≈ 0.74 pixels
```

---

## 5. Meteor Speed Physics

### 5.1 Physical Comparison

| Property | Stars | Meteors |
|----------|-------|---------|
| Motion source | Earth rotation | Atmospheric entry |
| Rate | 0.00417°/sec | 2-15°/sec (typical) |
| Velocity | Apparent only | 11-72 km/s actual |
| Altitude | N/A | 80-120 km |

### 5.2 Angular Velocity Analysis

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     METEOR ANGULAR VELOCITY                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Physical Parameters:                                                       │
│    Linear speed: 11-72 km/s (average ~40 km/s)                              │
│    Typical altitude: 80-120 km                                              │
│    Distance from observer: ~100-300 km                                      │
│                                                                             │
│  Theoretical Angular Velocity:                                              │
│    ω = (linear_velocity / distance) × (180/π)                               │
│                                                                             │
│    Example: 40 km/s at 200 km distance                                      │
│           = (40,000 / 200,000) × 57.3°/rad                                  │
│           = 0.2 rad/s × 57.3 = 11.46°/sec                                   │
│                                                                             │
│    Ratio to stars: 11.46 / 0.00417 ≈ 2750×                                  │
│                                                                             │
│  Practical Factor:                                                          │
│    Due to trajectory angles and varied distances,                           │
│    empirical observation shows meteors appear 2-5× faster                   │
│    Average factor: 3× (conservative estimate)                               │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.3 Implementation

```python
def estimate_meteor_trail_length(focal_length_mm: float,
                                exposure_time_sec: float,
                                image_width_px: int,
                                meteor_speed_factor: float = 3.0) -> float:
    """
    Estimate meteor trail length in pixels.
    
    Args:
        focal_length_mm: Focal length in 35mm equivalent (mm)
        exposure_time_sec: Exposure time in seconds
        image_width_px: Image width in pixels
        meteor_speed_factor: Speed multiplier vs stars (default: 3×)
    
    Returns:
        Estimated meteor trail length in pixels
    """
    star_trail_px = estimate_star_trail_length(
        focal_length_mm,
        exposure_time_sec,
        image_width_px
    )
    
    meteor_trail_px = star_trail_px * meteor_speed_factor
    
    return meteor_trail_px
```

### 5.4 Why 3× Factor

The 3× speed factor is derived empirically:

1. **Conservative**: Avoids underestimation that would miss meteors
2. **Validated**: Real meteor detections confirm this range
3. **Geometry-robust**: Accounts for non-optimal trajectory angles
4. **Universally applicable**: Works across different meteor velocities

---

## 6. Shooting Quality Assessment

### 6.1 Purpose

Provide an objective, comprehensive assessment of shooting conditions to guide parameter optimization and user feedback.

### 6.2 Scoring Algorithm

```python
def calculate_shooting_quality_score(exif_data: Dict, 
                                    npf_metrics: Dict) -> Tuple[float, str]:
    """
    Calculate overall shooting condition quality score.
    
    Scoring Factors:
        1. NPF Compliance (primary factor)
        2. ISO Sensitivity
        3. Focal Length
    
    Returns:
        Tuple of (score: 0.0-1.0, level: str)
    """
    # Factor 1: NPF Compliance
    compliance = npf_metrics.get('compliance_level', 'UNKNOWN')
    overshoot = npf_metrics.get('overshoot_factor', 1.0)
    
    if compliance == "OK":
        npf_score = 1.0
    elif compliance == "WARNING":
        npf_score = 0.8
    elif overshoot <= 2.5:
        npf_score = 0.5
    else:
        npf_score = 0.3
    
    # Factor 2: ISO Sensitivity
    iso = exif_data.get('iso', 1600)
    if iso <= 1600:
        iso_score = 1.0
    elif iso <= 3200:
        iso_score = 0.9
    elif iso <= 6400:
        iso_score = 0.7
    else:
        iso_score = 0.5
    
    # Factor 3: Focal Length
    focal_length = exif_data.get('focal_length_35mm', 50)
    if focal_length <= 24:
        focal_score = 1.0
    elif focal_length <= 35:
        focal_score = 0.95
    elif focal_length <= 50:
        focal_score = 0.85
    else:
        focal_score = 0.7
    
    # Overall score (multiplicative)
    overall_score = npf_score * iso_score * focal_score
    
    # Level determination
    if overall_score >= 0.8:
        level = "EXCELLENT"
    elif overall_score >= 0.6:
        level = "GOOD"
    elif overall_score >= 0.4:
        level = "FAIR"
    else:
        level = "POOR"
    
    return overall_score, level
```

### 6.3 Factor Weights and Rationale

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     QUALITY SCORE FACTOR ANALYSIS                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  NPF Compliance (Primary Factor)                                            │
│  ───────────────────────────────                                            │
│    • Most directly impacts detection quality                                │
│    • Controls star trailing (primary noise source)                          │
│    • Based on physics, not empirical observation                            │
│    • Scores: OK=1.0, WARNING=0.8, MODERATE=0.5, CRITICAL=0.3                │
│                                                                             │
│  ISO Sensitivity (Secondary Factor)                                         │
│  ──────────────────────────────────                                         │
│    • Affects noise characteristics                                          │
│    • Higher ISO increases false positives                                   │
│    • Manageable with threshold adjustment                                   │
│    • Scores: ≤1600=1.0, ≤3200=0.9, ≤6400=0.7, >6400=0.5                     │
│                                                                             │
│  Focal Length (Tertiary Factor)                                             │
│  ─────────────────────────────                                              │
│    • Affects meteor capture probability                                     │
│    • Wide angle captures more sky                                           │
│    • Less critical than NPF/ISO                                             │
│    • Scores: ≤24mm=1.0, ≤35mm=0.95, ≤50mm=0.85, >50mm=0.7                   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.4 Score Interpretation

| Score | Level | Interpretation | Recommendation |
|-------|-------|---------------|----------------|
| 0.80-1.00 | EXCELLENT | Ideal conditions | Process with confidence |
| 0.60-0.79 | GOOD | Acceptable | Minor adjustments may help |
| 0.40-0.59 | FAIR | Suboptimal | Consider parameter tuning |
| 0.00-0.39 | POOR | Challenging | Review shooting setup |

### 6.5 Real-World Examples

**Example 1: Ideal Setup**
```
Camera: Olympus OM-1, 24mm f/2.8, ISO 1600, 5s
NPF: 0.61× (OK) → score = 1.0
ISO: 1600 (≤1600) → score = 1.0
Focal: 24mm (≤24mm) → score = 1.0
Overall: 1.0 × 1.0 × 1.0 = 1.00 (EXCELLENT)
```

**Example 2: Challenging Setup**
```
Camera: Full Frame, 50mm f/1.8, ISO 6400, 10s
NPF: 1.8× (CRITICAL) → score = 0.5
ISO: 6400 (≤6400) → score = 0.7
Focal: 50mm (≤50mm) → score = 0.85
Overall: 0.5 × 0.7 × 0.85 = 0.30 (POOR)
```

**Example 3: Moderate Setup**
```
Camera: APS-C, 18mm f/3.5, ISO 3200, 15s
NPF: 1.2× (WARNING) → score = 0.8
ISO: 3200 (≤3200) → score = 0.9
Focal: 18mm (≤24mm) → score = 1.0
Overall: 0.8 × 0.9 × 1.0 = 0.72 (GOOD)
```

---

## 7. Physics-Informed Parameter Optimization

### 7.1 diff_threshold Optimization

```python
def optimize_diff_threshold_npf(exif_data: Dict,
                               npf_metrics: Dict,
                               base_threshold: float = 5.0) -> int:
    """
    Optimize diff_threshold based on ISO and NPF compliance.
    
    Adjustments:
        1. ISO: +2 per ISO doubling from 800
        2. Exposure: +1 per doubling above 15s
        3. NPF overshoot: +1.5 per 1× above 1.5×
    
    Range: [3, 25]
    """
    threshold = base_threshold
    
    # ISO adjustment (noise increases with ISO)
    iso = exif_data.get('iso', 1600)
    if iso > 0:
        iso_adjustment = math.log2(iso / 800.0) * 2.0
        threshold += iso_adjustment
    
    # Exposure adjustment (thermal noise)
    exposure = exif_data.get('exposure_time', 10.0)
    if exposure > 15.0:
        exp_adjustment = math.log2(exposure / 15.0) * 1.0
        threshold += exp_adjustment
    
    # NPF overshoot adjustment (star trailing noise)
    overshoot = npf_metrics.get('overshoot_factor', 1.0)
    if overshoot > 1.5:
        npf_adjustment = (overshoot - 1.5) * 1.5
        threshold += npf_adjustment
    
    threshold = int(np.clip(threshold, 3, 25))
    return threshold
```

**Example Calculation** (ISO 1600, 5s, NPF 0.61×):
```
Base: 5
ISO: log₂(1600/800) × 2 = 1.0 × 2 = 2.0
Exposure: 0 (5s < 15s)
NPF: 0 (0.61× < 1.5×)
Final: 5 + 2 = 7 ✓
```

### 7.2 min_area Optimization

```python
def optimize_min_area_npf(exif_data: Dict, npf_metrics: Dict) -> int:
    """
    Optimize min_area based on star trail length.
    
    Range: [3, 50]
    """
    # Base on star trail length
    star_trail_px = npf_metrics.get('star_trail_px', 2.0)
    min_area = max(3, int(star_trail_px * 0.5))
    
    # Focal length correction
    focal_length = exif_data.get('focal_length_35mm', 50)
    if focal_length < 20:
        min_area = int(min_area * 0.7)
    elif focal_length < 35:
        min_area = int(min_area * 0.85)
    elif focal_length > 70:
        min_area = int(min_area * 1.3)
    
    # NPF overshoot adjustment
    overshoot = npf_metrics.get('overshoot_factor', 1.0)
    if overshoot > 2.0:
        min_area = int(min_area * 1.2)
    elif overshoot < 0.8:
        min_area = int(min_area * 0.8)
    
    min_area = np.clip(min_area, 3, 50)
    return min_area
```

### 7.3 min_line_score Optimization

```python
def optimize_min_line_score_npf(exif_data: Dict, npf_metrics: Dict) -> float:
    """
    Optimize min_line_score based on meteor physics.
    
    Range: [30.0, 200.0]
    """
    # Estimate meteor trail (3× star trail)
    star_trail_px = npf_metrics.get('star_trail_px', 5.0)
    meteor_trail_px = star_trail_px * 3.0
    
    # Set threshold at 60% of expected trail
    min_score = meteor_trail_px * 0.6
    
    # Focal length correction
    focal_length = exif_data.get('focal_length_35mm', 50)
    if focal_length < 20:
        min_score *= 0.7
    elif focal_length < 35:
        min_score *= 0.85
    elif focal_length > 70:
        min_score *= 1.2
    
    # Exposure time correction
    exposure = exif_data.get('exposure_time', 10.0)
    if exposure < 5:
        min_score *= 0.8
    elif exposure > 20:
        min_score *= 1.1
    
    min_score = np.clip(min_score, 30.0, 200.0)
    return min_score
```

---

## 8. Output and Reporting

### 8.1 NPF Analysis Display

```
NPF Rule Analysis
============================================================
  Pixel pitch:      3.30μm (sensor: 17.3mm)
  NPF recommended:  8.2s
  Actual exposure:  5.0s ✓ OK
  Star trail est.:  ~1.5 pixels
  Impact:           LOW
============================================================
```

### 8.2 Optimization Report

```
Parameter Optimization (NPF Rule-based)
============================================================

Shooting Quality Score: 1.00 (EXCELLENT)

Parameter Adjustments:
  • diff_threshold: 8 → 7 (ISO/NPF-based)
  • min_area: 10 → 3 (star trail-based)
  • min_line_score: 80.0 → 30.0 (meteor trail-based)

============================================================
```

---

## 9. Future Enhancements

### 9.1 Implemented in v1.5.x

| Feature | Version | Description |
|---------|---------|-------------|
| Sensor Type Presets | v1.5.0 | Unified sensor configuration |
| Medium Format Support | v1.5.1 | MF44X33, MF54X40 presets |
| Sensor Override Validation | v1.5.2 | Misconfiguration warnings |
| Fisheye Lens Correction | v1.5.3 | Equisolid projection compensation |

See [[Technical Processing Overview v1.5 Additions|Technical Processing Overview v1.5 Additions]] for details.

### 9.2 Planned for Future Versions

- **Camera Model Database**: Automatic sensor detection from camera model
- **Per-Image Adaptation**: Dynamic parameter adjustment for varying conditions
- **Declination Support**: GPS-based accurate star trail estimation
- **Machine Learning Integration**: Learned optimal parameter combinations

---

## 10. Summary

Version 1.4.1 established physics-based parameter optimization through:

1. **EXIF Metadata Extraction**: Multi-strategy approach for RAW file compatibility
2. **NPF Rule Integration**: Scientific exposure time assessment
3. **Star Trail Physics**: Earth rotation-based trail estimation
4. **Meteor Speed Physics**: 3× speed factor for meteor trail prediction
5. **Shooting Quality Score**: Comprehensive condition assessment
6. **Parameter Optimization**: Physics-informed threshold tuning

This scientific foundation enables more accurate and reliable meteor detection across diverse camera systems and shooting conditions.

---

## References

### NPF Rule

1. Michaud, F. (2016). "La Règle NPF." Société Astronomique du Havre. https://sahavre.fr/wp/regle-npf-rule/

2. Michaud, F. (2017). "Les coulisses de la règle NPF." https://sahavre.fr/wp/les-coulisses-de-la-regle-npf/

3. National Parks at Night. "The New Rule for Shooting the Sharpest Stars in the Sky." https://www.nationalparksatnight.com/blog/2019/4/13/new-rule-for-shooting-the-sharpest-stars-in-the-sky

### Astronomical Physics

4. Earth's Sidereal Rotation
   - Sidereal day: 23h 56m 4s
   - Rotation rate: 15°/hour = 0.00417°/second

5. Meteor Physics
   - Entry velocity: 11-72 km/s
   - Typical altitude: 80-120 km
   - Angular velocity varies with trajectory and distance

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]] - Complete algorithm documentation
- [[Technical Processing Overview v1.3 Additions|Technical Processing Overview v1.3 Additions]] - Auto-parameter estimation methodology
- [[Technical Processing Overview v1.5 Additions|Technical Processing Overview v1.5 Additions]] - Sensor presets and fisheye correction

---

## Document Version

| Field | Value |
|-------|-------|
| Document Version | 2.0 |
| Last Updated | 2025-12-20 |
| Software Version | 1.5.13 |
| Predecessor | [[Technical Processing Overview v1.3 Additions]] |
| Successor | [[Technical Processing Overview v1.5 Additions]] |
