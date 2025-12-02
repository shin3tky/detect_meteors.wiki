# Technical Processing Overview - v1.3 Additions

## Auto-Parameter Estimation Extensions (v1.3.1)

This document describes the new auto-parameter estimation features added in v1.3.1.
For the complete technical overview, see [[Technical Processing Overview|Technical Processing Overview]].

### Automatic min_area Estimation

**Purpose**: Estimate optimal minimum contour area from star size distribution

**Integration Point**: After diff_threshold estimation, before main processing

#### Algorithm (v1.3.1)

```python
def estimate_min_area_from_samples(files, roi_mask, diff_threshold, sample_size=3):
    # 1. Load sample images
    samples = [load_and_bin_raw_fast(files[i]) for i in range(sample_size)]
    
    # 2. Detect stars using bright pixel threshold
    for img in samples:
        roi_pixels = img[roi_mask == 255]
        threshold = np.percentile(roi_pixels, 98)  # Top 2% brightness
        _, star_mask = cv2.threshold(img, int(threshold), 255, cv2.THRESH_BINARY)
        
        # 3. Find and filter star contours
        contours, _ = cv2.findContours(star_mask, cv2.RETR_EXTERNAL, ...)
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if 2.0 <= area <= 100.0:  # Filter noise and artifacts
                all_star_areas.append(area)
    
    # 4. Calculate robust statistic
    p75 = np.percentile(all_star_areas, 75)
    
    # 5. Estimate min_area
    estimated = int(p75 * 2.0)
    estimated = max(estimated, DEFAULT_MIN_AREA)  # Ensure minimum
    estimated = np.clip(estimated, 8, 50)
    
    return estimated
```

#### Key Design Decisions

**98th Percentile Threshold**:
- Selects only the brightest 2% of pixels
- Excludes most noise and faint background
- Focuses on actual stars

**Size Filtering (2-100 pixels²)**:
```
< 2 pixels²:   Single-pixel noise, hot pixels
2-100 pixels²: Actual stars (typical range)
> 100 pixels²: Large artifacts (clouds, light leaks, defects)
```

**75th Percentile × 2.0 Formula**:
- More robust than median (less affected by smallest stars)
- Factor of 2.0 ensures meteors (motion-blurred) are larger than point sources
- Validated with real data: 75th %ile = 5.0 → estimated = 10 ✓

**Minimum Default**:
- `max(estimated, 10)` ensures at least default value
- Prevents underestimation in low-star-count scenarios

#### Statistical Validation

Real-world test case (Olympus OM-1, 24mm, ISO 1600):

```
Sample size: 3 images
Stars detected: 266 (after filtering)

Distribution:
  Median:    3.0 pixels²
  Mean:      4.8 pixels²
  75th %ile: 5.0 pixels²
  90th %ile: 10.0 pixels²

Estimation:
  Formula: 75th %ile × 2.0 = 5.0 × 2.0 = 10.0
  With minimum: max(10.0, 10) = 10
  Final: clip(10, 8, 50) = 10 ✓

Result: Detected 2/2 actual meteors
```

### Automatic min_line_score Estimation

**Purpose**: Estimate optimal minimum line length score from image geometry and focal length

**Integration Point**: After min_area estimation, before main processing

#### Algorithm (v1.3.1)

```python
def estimate_min_line_score_from_image(image_shape, focal_length_mm=None):
    # 1. Calculate image diagonal
    height, width = image_shape
    diagonal = sqrt(width**2 + height**2)
    
    # 2. Apply base coefficient
    base_score = diagonal * 0.025  # 2.5% of diagonal
    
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

#### Mathematical Foundation

**Image Geometry Relationship**:
```
Diagonal = sqrt(width² + height²)

For typical images:
- 2620×1956: diagonal = 3270 pixels
- 4000×3000: diagonal = 5000 pixels
- 6000×4000: diagonal = 7211 pixels
```

**Base Coefficient Derivation**:

From real meteor data:
```
Olympus OM-1: 2620×1956 pixels
Diagonal: 3270 pixels
Actual meteor scores: 114.4, 126.8
Default threshold: 80.0

Percentage: 80.0 / 3270 = 2.45%
Rounded for stability: 2.5%

Validation:
2.5% × 3270 = 81.7 ≈ 80.0 ✓
```

**Why 2.5% works**:
- Meteors typically traverse 2-5% of image diagonal
- Lower bound catches fainter/shorter meteors
- Higher threshold would miss real detections

#### Focal Length Physics

**Field of View Relationship**:
```
Horizontal FOV ≈ 2 × arctan(sensor_width / (2 × focal_length))

Examples (full-frame 35mm sensor):
- 14mm: ~104° FOV (ultra-wide)
- 24mm: ~74° FOV (wide)
- 35mm: ~54° FOV (standard)
- 50mm: ~40° FOV (normal)
- 85mm: ~24° FOV (telephoto)
```

**Meteor Trail Length in Pixels**:

For a meteor with fixed angular velocity (deg/sec):
```
Wide-angle (14mm):
  - Large FOV → meteor crosses smaller fraction of frame
  - Shorter pixel trail relative to image size
  
Telephoto (50mm):
  - Narrow FOV → meteor crosses larger fraction of frame
  - Longer pixel trail relative to image size
```

**Adjustment Factor**:
```python
focal_factor = focal_length_mm / 50.0

# Examples:
14mm: 14/50 = 0.28 (reduce threshold for short trails)
24mm: 24/50 = 0.48 (moderate reduction)
35mm: 35/50 = 0.70 (slight reduction)
50mm: 50/50 = 1.00 (baseline)
85mm: 85/50 = 1.70 (increase threshold)
```

#### Real-World Validation

**Test Case**: Olympus OM-1, 24mm, ISO 1600

Without focal length:
```
Diagonal: 3270 pixels
base_score = 3270 × 0.025 = 81.7
Actual meteor scores: 114.4, 126.8
Result: 2/2 detected ✓
Margin: ~40% above threshold
```

With focal length (24mm):
```
Diagonal: 3270 pixels
base_score = 3270 × 0.025 = 81.7
focal_factor = 24/50 = 0.48
adjusted_score = 81.7 × 0.48 = 39.2 → clamped to 40.0
Actual meteor scores: 114.4, 126.8
Result: 2/2 detected ✓
Margin: ~185% above threshold (extra safety)
```

#### Clamp Range Rationale

**Lower Bound (40.0)**:
- Ensures minimum sensitivity
- Catches shortest detectable meteors
- Based on empirical lower limit from test data

**Upper Bound (150.0)**:
- Prevents excessive threshold for long focal lengths
- Maintains reasonable detection sensitivity
- Validated with telephoto lens scenarios

### Focal Length Support

**Command-line Usage**:
```bash
python detect_meteors_cli.py --auto-params --focal-length 24
```

**Effect**:
- Modifies only `min_line_score` estimation
- Other parameters (diff_threshold, min_area) unaffected
- Optional: Works with or without focal length specified

**Expected Behavior by Lens Type**:

| Lens Type | Focal Length | Adjustment | Typical Score | Use Case |
|-----------|-------------|------------|---------------|----------|
| Ultra-wide | 8-14mm | 0.16-0.28× | 40 (min) | All-sky cameras |
| Wide-angle | 16-24mm | 0.32-0.48× | 40-50 | Meteor showers |
| Standard | 28-35mm | 0.56-0.70× | 55-70 | General purpose |
| Normal | 50mm | 1.00× | 80-100 | Baseline |
| Telephoto | 85-135mm | 1.70-2.70× | 135-150 (max) | Targeted obs. |

### Future Enhancements: EXIF Metadata Integration

**Current Limitation**: Focal length must be manually specified via `--focal-length`

**Planned Enhancement (v1.4+)**: Automatic extraction from RAW file EXIF

#### EXIF Reading Implementation

```python
import exifread

def extract_camera_metadata(raw_filepath):
    """Extract focal length, ISO, and exposure from RAW EXIF"""
    try:
        with open(raw_filepath, 'rb') as f:
            tags = exifread.process_file(f, details=False)
        
        # Focal length
        focal_length = None
        if 'EXIF FocalLength' in tags:
            focal_ratio = tags['EXIF FocalLength']
            focal_length = float(focal_ratio.values[0])
        
        # ISO
        iso = None
        if 'EXIF ISOSpeedRatings' in tags:
            iso = int(tags['EXIF ISOSpeedRatings'].values[0])
        
        # Exposure time
        exposure = None
        if 'EXIF ExposureTime' in tags:
            exposure_ratio = tags['EXIF ExposureTime']
            exposure = float(exposure_ratio.values[0])
        
        return {
            'focal_length_mm': focal_length,
            'iso': iso,
            'exposure_seconds': exposure
        }
    except Exception as e:
        print(f"Warning: Could not read EXIF from {raw_filepath}: {e}")
        return {}
```

#### Advanced Parameter Optimization

With full EXIF metadata, future versions could implement:

**ISO-Dependent Thresholds**:
```python
if metadata['iso'] <= 1600:
    diff_threshold_multiplier = 0.8  # Lower for less noise
elif metadata['iso'] >= 6400:
    diff_threshold_multiplier = 1.2  # Higher for more noise
```

**Exposure Time Adjustments**:
```python
if metadata['exposure_seconds'] > 10:
    min_area_multiplier = 1.2  # Longer exposure = more star trailing
```

**Aperture Considerations**:
```python
if metadata['f_number'] > 2.8:
    min_area_multiplier = 0.9  # Smaller aperture = smaller stars
```

**Sensor-Specific Calibration**:
```python
camera_profiles = {
    'Olympus OM1': {
        'read_noise_adu': 3.5,
        'pixel_size_um': 3.43,
    },
    'Sony A7S III': {
        'read_noise_adu': 2.1,
        'pixel_size_um': 8.4,
    }
}
```

#### Multi-Parameter Joint Optimization

**Concept**: Optimize all parameters simultaneously based on complete camera metadata

```python
def optimize_all_parameters(metadata, sample_images):
    # Extract metadata
    iso = metadata['iso']
    focal_length = metadata['focal_length_mm']
    exposure = metadata['exposure_seconds']
    
    # ISO-based diff_threshold adjustment
    base_diff = estimate_diff_threshold(sample_images)
    iso_factor = calculate_iso_factor(iso)  # e.g., 0.8 for low ISO
    diff_threshold = int(base_diff * iso_factor)
    
    # Exposure-based min_area adjustment
    base_area = estimate_min_area(sample_images)
    exposure_factor = calculate_exposure_factor(exposure)
    min_area = int(base_area * exposure_factor)
    
    # Focal length-based min_line_score
    min_line_score = estimate_min_line_score(
        image_shape,
        focal_length,
        iso=iso,  # May affect trail brightness
        exposure=exposure  # May affect trail length
    )
    
    return {
        'diff_threshold': diff_threshold,
        'min_area': min_area,
        'min_line_score': min_line_score
    }
```

#### Benefits of EXIF Integration

1. **Zero configuration**: No manual parameter specification needed
2. **Optimal per-image**: Parameters adapt to each image's shooting conditions
3. **Consistency validation**: Warn if camera settings change mid-session
4. **Batch compatibility**: Handle multiple cameras/lenses in same folder
5. **Research metadata**: Record exact capture conditions in results

**Note**: EXIF metadata integration was fully implemented in v1.4.1. See [[Technical Processing Overview v1.4 Additions|Technical Processing Overview v1.4 Additions]] for the complete implementation details.

---

## Document Version

- **Version**: 1.2 (updated for v1.5.3)
- **Last Updated**: 2025-12-02
- **Software Version**: 1.5.3
- **Main Document**: [[Technical Processing Overview|Technical Processing Overview]]
- **Next Documents**: 
  - [[Technical Processing Overview v1.4 Additions|Technical Processing Overview v1.4 Additions]]
  - [[Technical Processing Overview v1.5 Additions|Technical Processing Overview v1.5 Additions]]
