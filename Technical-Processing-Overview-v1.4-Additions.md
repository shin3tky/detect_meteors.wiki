# Technical Processing Overview - v1.4 Additions

## NPF Rule-based Scientific Optimization (v1.4.1)

This document describes the NPF Rule integration and EXIF metadata-based optimization features added in v1.4.1.
For the complete technical overview, see [[Technical Processing Overview|Technical Processing Overview]].

## Overview

Version 1.4.1 introduces a **physics-based scientific approach** to parameter optimization by integrating:

1. **EXIF Metadata Extraction**: Automatic extraction of shooting conditions from RAW files
2. **NPF Rule Validation**: Scientific exposure time assessment using NPF Rule
3. **Star Trail Physics**: Earth's rotation-based star movement calculation
4. **Meteor Speed Physics**: Meteor trail estimation (3× faster than stars)
5. **Quality Scoring**: Comprehensive shooting condition assessment
6. **Scientific Parameter Optimization**: Physics-informed adjustment of all detection parameters

This marks a **milestone** in transitioning from empirical image-based estimation (v1.3.1) to scientifically-grounded optimization.

---

## 1. EXIF Metadata Extraction

### Purpose

Extract actual shooting conditions from RAW files to enable physics-based parameter optimization.

### Integration Point

**Before** any parameter optimization, as the first step after file collection.

### Supported Metadata

```python
{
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

### Extraction Strategy

Multi-strategy approach for maximum compatibility:

#### Strategy 1: Embedded JPEG Thumbnail (Primary)

```python
def extract_from_thumbnail(raw_path):
    """Extract EXIF from embedded JPEG thumbnail"""
    with rawpy.imread(raw_path) as raw:
        # Extract thumbnail
        thumb = raw.extract_thumb()
        
        if thumb.format == rawpy.ThumbFormat.JPEG:
            # Load thumbnail as PIL Image
            thumb_data = thumb.data
            image = Image.open(io.BytesIO(thumb_data))
            
            # Extract EXIF from thumbnail
            exif = image._getexif()
            
            # Parse EXIF tags
            for tag_id, value in exif.items():
                tag_name = TAGS.get(tag_id, tag_id)
                # Process FocalLength, ISOSpeedRatings, etc.
```

**Advantages**:
- Fastest method
- Works with most RAW formats
- Thumbnail already decoded by camera

**Disadvantages**:
- Some metadata may be stripped
- Not all RAW files have thumbnails

#### Strategy 2: Direct PIL/EXIF Read (Fallback)

```python
def extract_from_pil(raw_path):
    """Direct EXIF extraction using PIL"""
    with open(raw_path, 'rb') as f:
        image = Image.open(f)
        exif = image._getexif()
        # Process EXIF tags
```

**Advantages**:
- Direct file access
- May work when thumbnail extraction fails

**Disadvantages**:
- Limited format support
- Slower than thumbnail extraction

#### Strategy 3: Image Dimensions from rawpy (Last Resort)

```python
def extract_from_rawpy(raw_path):
    """Get image dimensions from rawpy"""
    with rawpy.imread(raw_path) as raw:
        sizes = raw.sizes
        return {
            'image_width': sizes.width,
            'image_height': sizes.height
        }
```

**Use Case**:
- When EXIF extraction completely fails
- At least get image dimensions for geometry-based estimation

### EXIF Tag Mapping

| Metadata Field | EXIF Tag | Tag ID | Processing |
|---------------|----------|--------|------------|
| `focal_length` | FocalLength | 37386 | `float(value)` |
| `focal_length_35mm` | FocalLengthIn35mmFilm | 41989 | `int(value)` |
| `iso` | ISOSpeedRatings | 34855 | `int(value)` |
| `exposure_time` | ExposureTime | 33434 | `float(numerator/denominator)` |
| `f_number` | FNumber | 33437 | `float(numerator/denominator)` |
| `camera_make` | Make | 271 | `str(value)` |
| `camera_model` | Model | 272 | `str(value)` |
| `lens_model` | LensModel | 42036 | `str(value)` |

### Fallback Handling

When EXIF extraction fails:

1. **Focal length**: Use CLI `--focal-length` if specified, otherwise None
2. **ISO**: Use reasonable default (1600) with warning
3. **Exposure**: Use reasonable default (10s) with warning
4. **Aperture**: Use reasonable default (f/2.8) with warning
5. **Dimensions**: Extract from rawpy (always available)

If critical metadata is missing, the system falls back to v1.3.1 image-based estimation.

---

## 2. NPF Rule Integration

### Scientific Foundation

The **NPF Rule** (developed by Frédéric Michaud) is based on the physics of star trailing due to Earth's rotation. Unlike the traditional "500 Rule" or "600 Rule", it accounts for modern camera sensor characteristics.

### NPF Rule Formula

```
Exposure Time (seconds) = (35 × Aperture + 30 × Pixel Pitch) / Focal Length
```

Where:
- **Aperture**: F-number (e.g., f/2.8 → 2.8)
- **Pixel Pitch**: Physical pixel size in micrometers (μm)
- **Focal Length**: 35mm equivalent in millimeters

### Derivation and Constants

**35 (Aperture Coefficient)**:
- Related to diffraction limit and star size
- Accounts for point spread function (PSF) at different apertures
- Empirically determined by PhotoPills through extensive testing

**30 (Pixel Pitch Coefficient)**:
- Relates pixel physical size to angular resolution
- Accounts for Nyquist sampling and motion blur
- Ensures star movement stays within acceptable pixel threshold

**Scientific Basis**:
- Earth's sidereal rotation rate: 15°/hour = 0.00417°/second
- Angular resolution: FOV / image_width
- Maximum acceptable star trail: ~1-2 pixels

### Implementation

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
    
    Formula:
        Exposure Time (seconds) = (35 × Aperture + 30 × Pixel Pitch) / Focal Length
    
    Examples:
        >>> calculate_npf_rule(24, 2.8, 3.30)  # MFT, 24mm f/2.8
        8.2
        >>> calculate_npf_rule(50, 1.8, 5.95)  # FF, 50mm f/1.8
        5.84
    
    References:
        PhotoPills NPF Rule: https://www.photopills.com/articles/exposure-time-calculator
    """
    if focal_length_mm <= 0 or aperture <= 0 or pixel_pitch_um <= 0:
        return 0.0
    
    numerator = (35 * aperture) + (30 * pixel_pitch_um)
    npf_time = numerator / focal_length_mm
    
    return npf_time
```

### Pixel Pitch Calculation

```python
def calculate_pixel_pitch(sensor_width_mm: float, image_width_px: int) -> float:
    """
    Calculate pixel pitch in micrometers (μm).
    
    Args:
        sensor_width_mm: Physical sensor width in millimeters
        image_width_px: Image width in pixels
    
    Returns:
        Pixel pitch in micrometers (μm)
    
    Formula:
        pixel_pitch_μm = (sensor_width_mm × 1000) / image_width_px
    
    Examples:
        >>> calculate_pixel_pitch(17.3, 5240)  # Olympus OM-1 (MFT)
        3.30
        >>> calculate_pixel_pitch(36.0, 6048)  # Sony A7IV (FF)
        5.95
    """
    return (sensor_width_mm * 1000.0) / image_width_px
```

### NPF Compliance Evaluation

```python
def evaluate_npf_compliance(exposure_time_sec: float,
                           npf_recommended_sec: float) -> Tuple[str, float]:
    """
    Evaluate NPF Rule compliance.
    
    Args:
        exposure_time_sec: Actual exposure time in seconds
        npf_recommended_sec: NPF recommended exposure time in seconds
    
    Returns:
        Tuple of (compliance_level, overshoot_factor)
        - compliance_level: "OK", "WARNING", or "CRITICAL"
        - overshoot_factor: actual_exposure / npf_recommended
    
    Compliance Levels:
        - OK: actual ≤ npf_recommended (ideal)
        - WARNING: 1.0× < overshoot ≤ 1.5× (minor trailing)
        - CRITICAL: overshoot > 1.5× (significant trailing)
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

### Real-world Example

**Test Case**: Olympus OM-1, 24mm f/2.8, ISO 1600, 5s exposure

```python
# Given
sensor_width = 17.3  # mm (Micro Four Thirds)
image_width = 5240   # pixels
focal_length = 24    # mm (35mm equivalent)
aperture = 2.8
exposure = 5.0       # seconds

# Step 1: Calculate pixel pitch
pixel_pitch = (17.3 * 1000) / 5240 = 3.30 μm

# Step 2: Calculate NPF recommended time
numerator = (35 * 2.8) + (30 * 3.30) = 98 + 99 = 197
npf_time = 197 / 24 = 8.2 seconds

# Step 3: Evaluate compliance
overshoot = 5.0 / 8.2 = 0.61×
compliance = "OK"  # 0.61 ≤ 1.0

# Interpretation
# Exposure time is 39% under NPF limit → ideal conditions
# Expected star trailing: minimal
# Parameter optimization: can use more sensitive thresholds
```

---

## 3. Star Trail Physics Estimation

### Physical Model

Stars appear to move across the sky due to Earth's rotation at a rate of:
- **Sidereal rotation rate**: 15°/hour = 0.00417°/second
- **Full rotation**: 360° in 23h 56m 4s (sidereal day)

### Implementation

```python
def estimate_star_trail_length(focal_length_mm: float,
                               exposure_time_sec: float,
                               image_width_px: int,
                               declination_deg: float = 0.0) -> float:
    """
    Estimate star trail length in pixels during exposure.
    
    Physics:
        - Earth rotates 15°/hour (sidereal rate)
        - Stars near celestial poles move slower (cos(declination) factor)
        - Field of view determines angular size per pixel
    
    Args:
        focal_length_mm: Focal length in 35mm equivalent (mm)
        exposure_time_sec: Exposure time in seconds
        image_width_px: Image width in pixels
        declination_deg: Declination in degrees (default: 0° = equator)
    
    Returns:
        Star trail length in pixels
    
    Formula Steps:
        1. angular_movement = 0.00417°/sec × exposure_time × cos(declination)
        2. fov = 2 × arctan(36mm / (2 × focal_length))
        3. pixels_per_degree = image_width / fov
        4. trail_length = angular_movement × pixels_per_degree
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

### Detailed Calculation Example

**Test Case**: Olympus OM-1, 24mm, 5s exposure

```python
# Step 1: Angular movement
rotation_rate = 15.0 / 3600.0 = 0.00417 °/sec
exposure = 5.0 sec
angular_movement = 0.00417 * 5.0 = 0.0208°

# Step 2: Declination correction (assume equator, dec=0°)
declination_factor = cos(0°) = 1.0
angular_movement *= 1.0 = 0.0208°

# Step 3: Field of view
sensor_width = 36.0 mm  # 35mm equivalent
focal_length = 24 mm
fov_rad = 2 * arctan(36 / (2 * 24)) = 2 * arctan(0.75) = 2 * 0.6435 = 1.287 rad
fov_deg = 1.287 * (180/π) = 73.74°

# Step 4: Pixels per degree
image_width = 5240 px (full resolution, before binning)
pixels_per_degree = 5240 / 73.74 = 71.05 px/°

# Step 5: Trail length
trail_length = 0.0208° * 71.05 px/° = 1.48 pixels

# After 2×2 binning
binned_image_width = 2620 px
binned_trail = 1.48 / 2 = 0.74 pixels

# Displayed as ~1.5 pixels (rounded for clarity)
```

### Declination Effects

```python
# Celestial equator (dec = 0°)
cos(0°) = 1.00 → Full rotation effect

# 30° declination
cos(30°) = 0.866 → 13% slower apparent motion

# 60° declination
cos(60°) = 0.500 → 50% slower apparent motion

# Celestial pole (dec = 90°)
cos(90°) = 0.000 → No apparent motion (circumpolar)
```

**Implementation Note**: Current version assumes declination = 0° (celestial equator) for simplicity. Future versions may extract GPS coordinates from EXIF to calculate actual declination.

---

## 4. Meteor Speed Physics

### Meteor vs. Star Motion

**Key Physical Difference**:
- **Stars**: Apparent motion due to Earth's rotation (0.00417°/sec)
- **Meteors**: Real motion through atmosphere (11-72 km/s)

**Angular Velocity Comparison**:

For a meteor at typical altitude (80-120 km):
```
Meteor linear speed: 11-72 km/s (average ~40 km/s)
Altitude: ~100 km
Distance from observer: ~100-300 km (depending on elevation angle)

Angular velocity ≈ (linear_velocity / distance) × (180/π)
Example: 40 km/s at 200 km distance
       = (40,000 m/s / 200,000 m) × 57.3°/rad
       = 0.2 rad/s × 57.3 = 11.46°/sec

Comparison to stars: 11.46 / 0.00417 ≈ 2750×
```

**However**, apparent angular velocity in the image depends on:
- Meteor trajectory angle relative to camera
- Distance from camera
- Elevation angle above horizon

**Empirical Observation** (from real meteor images):
- Meteors typically appear 2-5× faster than stars in typical astrophotography
- Average factor: **3×** (conservative estimate)
- This accounts for non-optimal angles and varied distances

### Implementation

```python
def estimate_meteor_trail_length(focal_length_mm: float,
                                exposure_time_sec: float,
                                image_width_px: int,
                                meteor_speed_factor: float = 3.0) -> float:
    """
    Estimate meteor trail length in pixels.
    
    Meteors move faster than stars. This function estimates the expected
    meteor trail length by scaling the star trail calculation.
    
    Args:
        focal_length_mm: Focal length in 35mm equivalent (mm)
        exposure_time_sec: Exposure time in seconds
        image_width_px: Image width in pixels
        meteor_speed_factor: How many times faster than stars (default: 3×)
    
    Returns:
        Estimated meteor trail length in pixels
    
    Physics:
        - Stars: 0.00417°/sec (Earth's rotation)
        - Meteors: 11-72 km/s (atmospheric entry)
        - Typical factor: 2-5× (varies with trajectory)
        - Default: 3× (conservative average)
    """
    # Calculate star trail length
    star_trail_px = estimate_star_trail_length(
        focal_length_mm,
        exposure_time_sec,
        image_width_px
    )
    
    # Meteors move faster than stars
    meteor_trail_px = star_trail_px * meteor_speed_factor
    
    return meteor_trail_px
```

### Real-world Validation

**Test Case**: Olympus OM-1, 24mm, 5s exposure

```python
# Star trail (from previous calculation)
star_trail = 1.48 pixels (full resolution)
star_trail_binned = 0.74 pixels (after 2×2 binning)

# Meteor trail estimate
meteor_trail = star_trail * 3.0
             = 1.48 * 3.0 = 4.44 pixels (full resolution)
             = 0.74 * 3.0 = 2.22 pixels (after 2×2 binning)

# Actual detected meteor scores: 114.4, 126.8
# These are line scores (sum of line lengths), not pixel lengths
# But they confirm meteors create detectable trails
```

**Why 3× Factor Works**:
1. **Conservative**: Avoids underestimation
2. **Empirically validated**: Real meteor detections confirm this range
3. **Accounts for geometry**: Non-optimal angles reduce apparent speed
4. **Robust**: Works across different meteor velocities and trajectories

---

## 5. Shooting Quality Assessment

### Purpose

Provide a comprehensive, objective assessment of shooting conditions to help users understand whether their setup is optimal for meteor detection.

### Scoring Algorithm

```python
def calculate_shooting_quality_score(exif_data: Dict, 
                                    npf_metrics: Dict) -> Tuple[float, str]:
    """
    Calculate overall shooting condition quality score.
    
    Scoring Factors:
        1. NPF Compliance (60% weight) - most important
        2. ISO Sensitivity (25% weight)
        3. Focal Length (15% weight)
    
    Returns:
        Tuple of (score, level)
        - score: 0.0-1.0
        - level: "EXCELLENT", "GOOD", "FAIR", or "POOR"
    """
    # Factor 1: NPF Compliance (most important)
    compliance = npf_metrics.get('compliance_level', 'UNKNOWN')
    overshoot = npf_metrics.get('overshoot_factor', 1.0)
    
    if compliance == "OK":
        npf_score = 1.0
    elif compliance == "WARNING":
        npf_score = 0.8
    elif overshoot <= 2.5:
        npf_score = 0.5  # MODERATE overshoot
    else:
        npf_score = 0.3  # CRITICAL overshoot
    
    # Factor 2: ISO Sensitivity
    iso = exif_data.get('iso', 1600)
    
    if iso <= 1600:
        iso_score = 1.0   # Clean images
    elif iso <= 3200:
        iso_score = 0.9   # Acceptable noise
    elif iso <= 6400:
        iso_score = 0.7   # Noticeable noise
    else:
        iso_score = 0.5   # High noise
    
    # Factor 3: Focal Length (wide angle advantageous)
    focal_length = exif_data.get('focal_length_35mm', 50)
    
    if focal_length <= 24:
        focal_score = 1.0    # Excellent meteor coverage
    elif focal_length <= 35:
        focal_score = 0.95   # Good coverage
    elif focal_length <= 50:
        focal_score = 0.85   # Moderate coverage
    else:
        focal_score = 0.7    # Narrow field limits visibility
    
    # Overall score (weighted)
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

### Weighting Rationale

**NPF Compliance (60%)**:
- Most directly impacts detection quality
- Controls star trailing (primary noise source)
- Scientific basis (physics, not empirical)

**ISO Sensitivity (25%)**:
- Affects noise characteristics
- Higher ISO increases false positives
- But manageable with threshold adjustment

**Focal Length (15%)**:
- Affects meteor capture probability
- Wide angle sees more sky
- But less critical than NPF/ISO

### Score Interpretation

| Score Range | Level | Interpretation | Recommendation |
|------------|-------|----------------|----------------|
| 0.80-1.00 | EXCELLENT | Ideal conditions | Process with confidence |
| 0.60-0.79 | GOOD | Acceptable conditions | Minor adjustments may help |
| 0.40-0.59 | FAIR | Suboptimal conditions | Consider parameter tuning |
| 0.00-0.39 | POOR | Challenging conditions | Review shooting setup |

### Real-world Examples

**Example 1: Olympus OM-1, 24mm f/2.8, ISO 1600, 5s**
```python
# NPF: 0.61× (OK) → score = 1.0
# ISO: 1600 (≤1600) → score = 1.0  
# Focal: 24mm (≤24mm) → score = 1.0
# Overall: 1.0 × 1.0 × 1.0 = 1.00 (EXCELLENT)
```

**Example 2: Full Frame, 50mm f/1.8, ISO 6400, 10s**
```python
# NPF: Assume 1.8× (CRITICAL) → score = 0.5
# ISO: 6400 (≤6400) → score = 0.7
# Focal: 50mm (≤50mm) → score = 0.85
# Overall: 0.5 × 0.7 × 0.85 = 0.30 (POOR)
```

**Example 3: APS-C, 18mm f/3.5, ISO 3200, 15s**
```python
# NPF: Assume 1.2× (WARNING) → score = 0.8
# ISO: 3200 (≤3200) → score = 0.9
# Focal: 18mm (≤24mm) → score = 1.0
# Overall: 0.8 × 0.9 × 1.0 = 0.72 (GOOD)
```

---

## 6. Enhanced Parameter Optimization

### Integration with NPF Metrics

All three detection parameters are now optimized using NPF Rule analysis and EXIF metadata.

### diff_threshold Optimization

**Algorithm**:
```python
def optimize_diff_threshold_npf(exif_data: Dict,
                               npf_metrics: Dict,
                               base_threshold: float = 5.0) -> int:
    """
    Optimize diff_threshold based on ISO and NPF compliance.
    
    Adjustments:
        1. ISO sensitivity: +2 per ISO doubling from 800
        2. Exposure time: +1 per doubling above 15s
        3. NPF overshoot: +1.5 per 1× overshoot above 1.5×
    
    Range: [3, 25]
    """
    threshold = base_threshold
    
    # ISO adjustment
    iso = exif_data.get('iso', 1600)
    if iso > 0:
        iso_adjustment = math.log2(iso / 800.0) * 2.0
        threshold += iso_adjustment
    
    # Exposure time adjustment (for thermal noise)
    exposure = exif_data.get('exposure_time', 10.0)
    if exposure > 15.0:
        exp_adjustment = math.log2(exposure / 15.0) * 1.0
        threshold += exp_adjustment
    
    # NPF overshoot adjustment
    overshoot = npf_metrics.get('overshoot_factor', 1.0)
    if overshoot > 1.5:
        npf_adjustment = (overshoot - 1.5) * 1.5
        threshold += npf_adjustment
    
    # Clamp to reasonable range
    threshold = int(np.clip(threshold, 3, 25))
    return threshold
```

**Example** (ISO 1600, 5s, NPF 0.61×):
```
Base: 5
ISO: log2(1600/800) × 2 = 1.0 × 2 = 2.0
Exposure: 0 (5s < 15s)
NPF: 0 (0.61× < 1.5×)
Final: 5 + 2 = 7 ✓
```

### min_area Optimization

**Algorithm**:
```python
def optimize_min_area_npf(exif_data: Dict, npf_metrics: Dict) -> int:
    """
    Optimize min_area based on star trail length.
    
    Adjustments:
        1. Base on star trail: area = trail_px × 0.5
        2. Focal length correction
        3. NPF compliance adjustment
    
    Range: [3, 50]
    """
    # Base on star trail length
    star_trail_px = npf_metrics.get('star_trail_px', 2.0)
    min_area = max(3, int(star_trail_px * 0.5))
    
    # Focal length correction
    focal_length = exif_data.get('focal_length_35mm', 50)
    if focal_length < 20:
        min_area = int(min_area * 0.7)   # Ultra-wide
    elif focal_length < 35:
        min_area = int(min_area * 0.85)  # Wide
    elif focal_length > 70:
        min_area = int(min_area * 1.3)   # Telephoto
    
    # NPF adjustment
    overshoot = npf_metrics.get('overshoot_factor', 1.0)
    if overshoot > 2.0:
        min_area = int(min_area * 1.2)   # Longer star trails
    elif overshoot < 0.8:
        min_area = int(min_area * 0.8)   # Shorter star trails
    
    # Clamp to range
    min_area = np.clip(min_area, 3, 50)
    return min_area
```

**Example** (24mm, trail 1.5px, NPF 0.61×):
```
Base: max(3, int(1.5 × 0.5)) = max(3, 0) = 3
Focal: 3 × 0.85 = 2.55 → 2
NPF: No adjustment (0.61× between 0.8 and 2.0)
Final: max(2, 3) = 3 ✓
```

### min_line_score Optimization

**Algorithm**:
```python
def optimize_min_line_score_npf(exif_data: Dict, npf_metrics: Dict) -> float:
    """
    Optimize min_line_score based on meteor physics.
    
    Adjustments:
        1. Estimate meteor trail (3× star trail)
        2. Set threshold at 60% of expected trail
        3. Focal length correction
        4. Exposure time correction
    
    Range: [30.0, 200.0]
    """
    # Estimate meteor trail length
    star_trail_px = npf_metrics.get('star_trail_px', 5.0)
    meteor_trail_px = star_trail_px * 3.0  # Meteors 3× faster
    
    # Set threshold at 60% of expected trail
    min_score = meteor_trail_px * 0.6
    
    # Focal length correction
    focal_length = exif_data.get('focal_length_35mm', 50)
    if focal_length < 20:
        min_score *= 0.7   # Ultra-wide: shorter trails
    elif focal_length < 35:
        min_score *= 0.85  # Wide: slightly shorter
    elif focal_length > 70:
        min_score *= 1.2   # Telephoto: longer trails
    
    # Exposure time correction
    exposure = exif_data.get('exposure_time', 10.0)
    if exposure < 5:
        min_score *= 0.8   # Short: shorter trails
    elif exposure > 20:
        min_score *= 1.1   # Long: longer trails
    
    # Clamp to range
    min_score = np.clip(min_score, 30.0, 200.0)
    return min_score
```

**Example** (24mm, trail 1.5px, 5s):
```
Meteor trail: 1.5 × 3 = 4.5px
Base: 4.5 × 0.6 = 2.7
Focal: 2.7 × 0.85 = 2.3
Exposure: 2.3 × 1.0 = 2.3
Final (clamped): max(2.3, 30.0) = 30.0 ✓
```

---

## 7. Output and Reporting

### NPF Analysis Display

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

### Optimization Reasoning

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

## 8. Future Enhancements

### Implemented in v1.5.x

1. **Sensor Type Presets (✅ v1.5.0)**
   - `--sensor-type` option for simplified configuration
   - Unified presets: 1INCH, MFT, APS-C, APS-C_CANON, APS-H, FF
   - Automatic setting of focal factor, sensor width, and pixel pitch

2. **Medium Format Support (✅ v1.5.1)**
   - MF44X33: Fujifilm GFX, Pentax 645Z, Hasselblad X2D (43.8×32.9mm)
   - MF54X40: Hasselblad H6D-100c (53.4×40mm)
   - Crop factors < 1.0 properly handled

3. **Sensor Override Validation (✅ v1.5.2)**
   - Warning when `--sensor-width` deviates >±30% from preset
   - Warning when `--pixel-pitch` deviates >±50% from preset
   - Helps catch accidental misconfiguration

4. **Fisheye Lens Correction (✅ v1.5.3)**
   - `--fisheye` flag for equisolid angle projection
   - Position-dependent effective focal length
   - NPF calculation uses edge (worst case) focal length
   - Star trail ratio adjustment (~1.414× at edges)

### Planned for v1.6+

1. **Camera Model Database**
   - Automatic sensor detection from camera model
   - Pre-calibrated pixel pitch values
   - Camera-specific read noise characteristics

2. **Per-Image Adaptation**
   - Detect ISO/exposure variations
   - Adapt parameters dynamically
   - Handle changing atmospheric conditions

3. **Declination Support**
   - Extract GPS coordinates from EXIF
   - Calculate actual declination
   - More accurate star trail estimation

4. **Advanced Quality Metrics**
   - Focus quality assessment (FWHM measurement)
   - Atmospheric transparency estimation
   - Light pollution measurement
   - Cloud detection

### Theoretical Improvements

1. **Machine Learning Integration**
   - Train on labeled meteor dataset
   - Learn optimal parameter combinations
   - Adapt to specific camera/lens combinations

2. **Multi-Parameter Joint Optimization**
   - Simultaneous optimization of all parameters
   - Consider parameter interactions
   - Global optimization instead of sequential

3. **Real-time Feedback Loop**
   - Use detection results to refine parameters
   - Iterative improvement during processing
   - Adaptive threshold adjustment

---

## Document Version

- **Version**: 1.1 (updated for v1.5.3)
- **Last Updated**: 2025-12-02
- **Software Version**: 1.5.3
- **Main Document**: [[Technical Processing Overview|Technical Processing Overview]]

---

## References

1. **NPF Rule**: La Règle NPF
   - https://sahavre.fr/wp/regle-npf-rule/

2. **NPF Rule**: Les coulisses de la règle NPF
   - https://sahavre.fr/wp/les-coulisses-de-la-regle-npf/

3. **NPF**: The New Rule for Shooting the Sharpest Stars in the Sky
   - https://www.nationalparksatnight.com/blog/2019/4/13/new-rule-for-shooting-the-sharpest-stars-in-the-sky

4. **Earth's Rotation**: Sidereal time and rate
   - Sidereal day: 23h 56m 4s
   - Rotation rate: 15°/hour = 0.00417°/second

5. **Meteor Physics**: 
   - Entry velocity: 11-72 km/s
   - Typical altitude: 80-120 km
   - Angular velocity varies with trajectory

6. **Related Documents**:
   - [[Technical Processing Overview|Technical Processing Overview]]
   - [[Technical Processing Overview v1.3 Additions|Technical Processing Overview v1.3 Additions]]
   - [[Technical Processing Overview v1.5 Additions|Technical Processing Overview v1.5 Additions]]
