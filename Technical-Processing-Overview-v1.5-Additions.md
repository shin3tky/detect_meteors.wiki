# Technical Processing Overview - v1.5 Additions

## Sensor Type Presets and Fisheye Lens Correction (v1.5.x)

This document describes the sensor type preset system (v1.5.0-v1.5.2) and fisheye lens correction (v1.5.3) features.
For the complete technical overview, see [[Technical Processing Overview|Technical Processing Overview]].

## Overview

Version 1.5.x introduces significant improvements in camera configuration and lens optics handling:

1. **Sensor Type Presets (v1.5.0)**: Unified sensor configuration with single `--sensor-type` option
2. **Medium Format Support (v1.5.1)**: Extended support for sensors larger than 35mm Full Frame
3. **Sensor Override Validation (v1.5.2)**: Automatic misconfiguration detection with warnings
4. **Fisheye Lens Correction (v1.5.3)**: Equisolid angle projection compensation for accurate NPF calculation

This marks a **milestone** in usability, reducing configuration complexity while adding support for specialized optics.

---

## 1. Sensor Type Preset System (v1.5.0)

### Purpose

Simplify NPF Rule configuration by consolidating multiple sensor parameters into a single preset selection.

### Problem Addressed

Prior to v1.5.0, accurate NPF calculation required specifying multiple parameters:

```bash
# v1.4.x: Multiple parameters required
python detect_meteors_cli.py --auto-params \
  --sensor-width 17.3 \
  --focal-factor 2.0 \
  --pixel-pitch 3.3
```

This was error-prone and required users to look up sensor specifications.

### Solution: Unified Presets

```bash
# v1.5.0+: Single parameter
python detect_meteors_cli.py --auto-params --sensor-type MFT
```

### Implementation

#### Preset Data Structure

```python
SENSOR_PRESETS = {
    "1INCH": {
        "focal_factor": 2.7,
        "sensor_width": 13.2,
        "pixel_pitch": 2.4,
        "description": "1-inch sensor (Sony RX100, Nikon 1 series)"
    },
    "MFT": {
        "focal_factor": 2.0,
        "sensor_width": 17.3,
        "pixel_pitch": 3.3,
        "description": "Micro Four Thirds (Olympus, Panasonic)"
    },
    "APS-C": {
        "focal_factor": 1.5,
        "sensor_width": 23.5,
        "pixel_pitch": 3.9,
        "description": "APS-C (Sony, Nikon, Fujifilm)"
    },
    "APS-C_CANON": {
        "focal_factor": 1.6,
        "sensor_width": 22.3,
        "pixel_pitch": 4.1,
        "description": "APS-C Canon"
    },
    "APS-H": {
        "focal_factor": 1.3,
        "sensor_width": 27.9,
        "pixel_pitch": 5.7,
        "description": "APS-H (Canon 1D series)"
    },
    "FF": {
        "focal_factor": 1.0,
        "sensor_width": 36.0,
        "pixel_pitch": 4.3,
        "description": "Full Frame 35mm"
    },
    # v1.5.1 additions
    "MF44X33": {
        "focal_factor": 0.79,
        "sensor_width": 43.8,
        "pixel_pitch": 3.76,
        "description": "Medium Format 44x33 (Fujifilm GFX, Hasselblad X)"
    },
    "MF54X40": {
        "focal_factor": 0.64,
        "sensor_width": 53.4,
        "pixel_pitch": 4.6,
        "description": "Medium Format 54x40 (Hasselblad H6D-100c)"
    },
}
```

#### Preset Application Function

```python
def get_sensor_preset(sensor_type: str) -> Optional[Dict]:
    """
    Retrieve sensor preset by type name.
    
    Args:
        sensor_type: Sensor type identifier (case-insensitive)
    
    Returns:
        Preset dictionary or None if not found
    
    Supports aliases:
        - "APSC" → "APS-C"
        - "APSC_CANON" → "APS-C_CANON"
        - "APSH" → "APS-H"
        - "MF44" → "MF44X33"
        - "MF54" → "MF54X40"
    """
    normalized = sensor_type.upper().replace("-", "_")
    
    # Check aliases
    aliases = {
        "APSC": "APS-C",
        "APSC_CANON": "APS-C_CANON",
        "APSH": "APS-H",
        "MF44": "MF44X33",
        "MF54": "MF54X40",
    }
    
    if normalized in aliases:
        normalized = aliases[normalized]
    
    return SENSOR_PRESETS.get(normalized)


def apply_sensor_preset(args) -> Tuple[float, float, float, float, Optional[Dict]]:
    """
    Apply sensor preset values with CLI override support.
    
    Priority (highest to lowest):
        1. Explicit CLI arguments (--sensor-width, --pixel-pitch, etc.)
        2. Sensor preset values (--sensor-type)
        3. System defaults
    
    Returns:
        Tuple of (focal_factor, sensor_width, pixel_pitch, focal_length, preset_dict)
    """
    preset = None
    focal_factor = 1.0
    sensor_width = None
    pixel_pitch = None
    focal_length = args.focal_length
    
    # Load preset if specified
    if args.sensor_type:
        preset = get_sensor_preset(args.sensor_type)
        if preset:
            focal_factor = preset['focal_factor']
            sensor_width = preset['sensor_width']
            pixel_pitch = preset['pixel_pitch']
    
    # Apply CLI overrides (highest priority)
    if args.focal_factor:
        focal_factor = parse_focal_factor(args.focal_factor)
    if args.sensor_width:
        sensor_width = args.sensor_width
    if args.pixel_pitch:
        pixel_pitch = args.pixel_pitch
    
    return focal_factor, sensor_width, pixel_pitch, focal_length, preset
```

### Parameter Override Priority

The system follows a clear priority hierarchy:

```
┌─────────────────────────────────────────────────────────────┐
│  Priority 1: Explicit CLI Arguments                        │
│    --sensor-width 23.5 --pixel-pitch 4.0                   │
├─────────────────────────────────────────────────────────────┤
│  Priority 2: Sensor Preset Values                          │
│    --sensor-type MFT                                       │
├─────────────────────────────────────────────────────────────┤
│  Priority 3: System Defaults                               │
│    (used when no preset or CLI args specified)             │
└─────────────────────────────────────────────────────────────┘
```

**Example**: Override pixel pitch while using preset for other values:

```bash
# MFT preset with custom pixel pitch for high-resolution sensor
python detect_meteors_cli.py --auto-params \
  --sensor-type MFT \
  --pixel-pitch 2.9  # Override: OM-1 has smaller pixels
```

### Listing Available Presets

```bash
python detect_meteors_cli.py --list-sensor-types
```

**Output**:
```
Available Sensor Types:
============================================================
  1INCH       : 1-inch sensor (Sony RX100, Nikon 1 series)
                Crop: 2.7×, Width: 13.2mm, Pitch: 2.4μm
  MFT         : Micro Four Thirds (Olympus, Panasonic)
                Crop: 2.0×, Width: 17.3mm, Pitch: 3.3μm
  APS-C       : APS-C (Sony, Nikon, Fujifilm)
                Crop: 1.5×, Width: 23.5mm, Pitch: 3.9μm
  APS-C_CANON : APS-C Canon
                Crop: 1.6×, Width: 22.3mm, Pitch: 4.1μm
  APS-H       : APS-H (Canon 1D series)
                Crop: 1.3×, Width: 27.9mm, Pitch: 5.7μm
  FF          : Full Frame 35mm
                Crop: 1.0×, Width: 36.0mm, Pitch: 4.3μm
  MF44X33     : Medium Format 44x33 (Fujifilm GFX, Hasselblad X)
                Crop: 0.79×, Width: 43.8mm, Pitch: 3.76μm
  MF54X40     : Medium Format 54x40 (Hasselblad H6D-100c)
                Crop: 0.64×, Width: 53.4mm, Pitch: 4.6μm
============================================================
```

---

## 2. Medium Format Support (v1.5.1)

### Technical Challenge

Medium format sensors are **larger** than the 35mm Full Frame reference, resulting in:

- **Crop factor < 1.0**: Images show wider field of view than 35mm equivalent
- **Negative focal length multiplication**: 50mm lens on MF44X33 = 39.5mm equivalent

### Mathematical Foundation

**Crop Factor Calculation**:

$$\text{Crop Factor} = \frac{d_{35mm}}{d_{sensor}}$$

Where:
- $d_{35mm} = \sqrt{36^2 + 24^2} = 43.27\text{mm}$ (35mm diagonal)
- $d_{sensor}$ = sensor diagonal

**Medium Format Examples**:

| Format | Dimensions | Diagonal | Crop Factor |
|--------|-----------|----------|-------------|
| 35mm FF | 36×24mm | 43.27mm | 1.00 |
| MF44X33 | 43.8×32.9mm | 54.78mm | 0.79 |
| MF54X40 | 53.4×40mm | 66.70mm | 0.64 |

### 35mm Equivalent Focal Length

$$f_{35mm} = f_{actual} \times \text{Crop Factor}$$

**Examples**:
- 80mm on MF44X33: 80 × 0.79 = 63.2mm equivalent
- 80mm on MF54X40: 80 × 0.64 = 51.2mm equivalent

### NPF Rule with Medium Format

The NPF Rule formula remains unchanged:

$$t_{npf} = \frac{35N + 30p}{f_{35mm}}$$

With medium format, the larger sensor and lower crop factor result in:

1. **Longer equivalent focal lengths** for same actual lens
2. **Different pixel pitch** (varies by sensor model)
3. **Potentially longer allowable exposure** due to wider field of view

**Real-World Example**: Fujifilm GFX 100S with 80mm f/1.7

```
Sensor: MF44X33 (43.8×32.9mm)
Pixel pitch: 3.76μm
Actual focal: 80mm
35mm equiv: 80 × 0.79 = 63.2mm
Aperture: f/1.7

NPF = (35 × 1.7 + 30 × 3.76) / 63.2
    = (59.5 + 112.8) / 63.2
    = 172.3 / 63.2
    = 2.73 seconds
```

---

## 3. Sensor Override Validation (v1.5.2)

### Purpose

Detect potential misconfiguration when users override preset values with significantly different parameters.

### Problem Addressed

Users may accidentally select the wrong sensor type or enter incorrect override values:

```bash
# Potential mistake: MFT selected but APS-C sensor width entered
python detect_meteors_cli.py --auto-params \
  --sensor-type MFT \
  --sensor-width 23.5  # This is APS-C, not MFT!
```

### Validation Algorithm

```python
def validate_sensor_overrides(args, preset: Dict) -> List[str]:
    """
    Validate user overrides against preset values.
    
    Warning Thresholds:
        - sensor_width: ±30% deviation
        - pixel_pitch: ±50% deviation
    
    Returns:
        List of warning messages (empty if no warnings)
    """
    warnings = []
    
    if preset is None:
        return warnings  # No preset to validate against
    
    # Check sensor_width deviation
    if args.sensor_width:
        preset_width = preset['sensor_width']
        deviation = abs(args.sensor_width - preset_width) / preset_width
        
        if deviation > 0.30:  # >30% deviation
            warnings.append(
                f"--sensor-width {args.sensor_width}mm deviates "
                f"{deviation*100:.1f}% from --sensor-type {args.sensor_type} "
                f"preset ({preset_width}mm)"
            )
    
    # Check pixel_pitch deviation
    if args.pixel_pitch:
        preset_pitch = preset['pixel_pitch']
        deviation = abs(args.pixel_pitch - preset_pitch) / preset_pitch
        
        if deviation > 0.50:  # >50% deviation
            warnings.append(
                f"--pixel-pitch {args.pixel_pitch}μm deviates "
                f"{deviation*100:.1f}% from --sensor-type {args.sensor_type} "
                f"preset ({preset_pitch}μm)"
            )
    
    return warnings
```

### Threshold Rationale

**Sensor Width (±30%)**:
- Sensor sizes are well-defined physical characteristics
- 30% deviation strongly indicates wrong sensor type selection
- Example: MFT (17.3mm) vs APS-C (23.5mm) = 35.8% difference

**Pixel Pitch (±50%)**:
- Pixel pitch varies more within same sensor format
- High-resolution vs low-resolution variants of same format
- Example: OM-1 (3.3μm) vs E-M1X (3.7μm) = 12% difference (acceptable)
- Example: OM-1 (3.3μm) vs FF default (4.3μm) = 30% difference (acceptable)
- Example: OM-1 (3.3μm) vs wrong preset (7.0μm) = 112% difference (warning)

### Warning Display

```
======================================================================
⚠ Warning: --sensor-width 23.5mm deviates 35.8% from --sensor-type MFT preset (17.3mm)
======================================================================
```

### Design Philosophy

**Non-blocking warnings**: Processing continues normally after displaying warnings. This preserves user flexibility for legitimate use cases:

- Testing different configurations
- Using non-standard sensor modifications
- Compensating for specific optical characteristics

---

## 4. Fisheye Lens Correction (v1.5.3)

### Purpose

Account for the varying effective focal length across fisheye images when calculating NPF Rule recommendations.

### The Fisheye Problem

Fisheye lenses use non-rectilinear projection geometries that cause:

1. **Varying magnification** across the image
2. **Position-dependent effective focal length**
3. **Non-uniform star trail lengths**

Without correction, NPF calculations based on nominal focal length are:
- **Too conservative** for the image center
- **Potentially insufficient** for the image edges

### Projection Geometry

#### Equisolid Angle Projection (Most Common)

The **equisolid angle projection** (等立体角射影) preserves area relationships:

$$r = 2f \sin\left(\frac{\theta}{2}\right)$$

Where:
- $r$ = distance from image center (normalized: 0 at center, 1 at edge)
- $f$ = nominal focal length
- $\theta$ = angle from optical axis (0° at center, up to 90° at edge for 180° diagonal)

#### Derivative Analysis

Taking the derivative to understand magnification:

$$\frac{dr}{d\theta} = f \cos\left(\frac{\theta}{2}\right)$$

This shows that **magnification decreases** toward the image edge:
- At center ($\theta = 0°$): $\frac{dr}{d\theta} = f$ (nominal)
- At edge ($\theta = 90°$): $\frac{dr}{d\theta} = f \cos(45°) \approx 0.707f$

### Effective Focal Length

The **effective focal length** at any position is proportional to the local magnification:

$$f_{eff}(r) = f_{nominal} \times \cos\left(\frac{\theta}{2}\right)$$

Where $\theta$ is derived from the normalized radius:

$$\theta = 2 \arcsin\left(\frac{r}{2}\right) \quad \text{(for equisolid)}$$

#### Implementation

```python
def calculate_fisheye_effective_focal_length(
    nominal_focal_length_mm: float,
    normalized_radius: float,
    projection_model: str = "EQUISOLID"
) -> float:
    """
    Calculate position-dependent effective focal length for fisheye lens.
    
    Args:
        nominal_focal_length_mm: Lens nominal focal length (mm)
        normalized_radius: Position from center (0.0 = center, 1.0 = edge)
        projection_model: Projection type ("EQUISOLID", future: "EQUIDISTANT")
    
    Returns:
        Effective focal length at specified position (mm)
    
    Physics:
        For equisolid angle projection: r = 2f × sin(θ/2)
        Effective focal length = f × cos(θ/2)
        
        At center (r=0, θ=0°): f_eff = f × 1.0 = f
        At edge (r=1, θ=90°): f_eff = f × cos(45°) ≈ 0.707f
    """
    # Clamp radius to valid range
    r = np.clip(normalized_radius, 0.0, 1.0)
    
    if projection_model == "EQUISOLID":
        # For 180° diagonal FOV fisheye:
        # At r=1 (edge), θ=90° → θ/2=45°
        # θ = 2 × arcsin(r/2) for normalized coordinates
        
        # For r in [0,1] mapping to θ in [0°,90°]:
        theta_half = np.arcsin(r / 2.0) * 2.0  # Simplified: θ/2
        
        # More direct: at r=1, we want θ/2 = 45° = π/4
        theta_half = (r * np.pi / 4.0)  # Linear approximation for simplicity
        
        compression_factor = np.cos(theta_half)
        return nominal_focal_length_mm * compression_factor
    
    # Unknown projection: return nominal
    return nominal_focal_length_mm
```

### Edge Focal Length for NPF

For NPF Rule calculations, we use the **edge focal length** (worst case):

```python
def calculate_fisheye_edge_focal_length(
    nominal_focal_length_mm: float,
    projection_model: str = "EQUISOLID"
) -> float:
    """
    Calculate effective focal length at image edge.
    
    This is used for NPF Rule calculation as the worst-case scenario.
    
    For equisolid 180° diagonal:
        Edge focal = nominal × cos(45°) ≈ 0.707 × nominal
    
    Example:
        8mm fisheye → 5.66mm effective at edge
        16mm (35mm equiv.) → 11.3mm effective at edge
    """
    if projection_model == "EQUISOLID":
        # At edge (θ=90°), compression = cos(45°) ≈ 0.707
        return nominal_focal_length_mm * np.cos(np.pi / 4.0)
    
    return nominal_focal_length_mm
```

### Star Trail Length Ratio

Stars at the image edge produce **longer trails** due to lower effective magnification:

$$\text{Trail Ratio}(r) = \frac{f_{nominal}}{f_{eff}(r)} = \frac{1}{\cos(\theta/2)}$$

At the edge ($\theta = 90°$):

$$\text{Trail Ratio}_{edge} = \frac{1}{\cos(45°)} = \sqrt{2} \approx 1.414$$

#### Implementation

```python
def calculate_fisheye_trail_length_ratio(
    normalized_radius: float,
    projection_model: str = "EQUISOLID"
) -> float:
    """
    Calculate star trail length ratio at given position vs center.
    
    Trails are longer at edges because effective focal length is shorter.
    
    Returns:
        Ratio of trail length at position vs center (≥1.0)
    
    Examples:
        r=0.0 (center): ratio = 1.0
        r=0.5 (mid):    ratio ≈ 1.1
        r=1.0 (edge):   ratio ≈ 1.414
    """
    r = np.clip(normalized_radius, 0.0, 1.0)
    
    if projection_model == "EQUISOLID":
        theta_half = r * np.pi / 4.0
        compression_factor = np.cos(theta_half)
        
        # Trail length inversely proportional to effective focal length
        return 1.0 / compression_factor if compression_factor > 0 else 1.0
    
    return 1.0


def get_fisheye_max_trail_ratio(projection_model: str = "EQUISOLID") -> float:
    """
    Get maximum trail length ratio (at image edge).
    
    For equisolid: √2 ≈ 1.414
    """
    return calculate_fisheye_trail_length_ratio(1.0, projection_model)
```

### NPF Metrics Integration

When `--fisheye` is enabled, `calculate_npf_metrics()` uses edge values:

```python
def calculate_npf_metrics(
    focal_length_mm: float,
    aperture: float,
    pixel_pitch_um: float,
    exposure_time_sec: float,
    image_shape: Tuple[int, int],
    fisheye: bool = False,
    fisheye_model: str = "EQUISOLID"
) -> Dict:
    """
    Calculate comprehensive NPF metrics.
    
    When fisheye=True:
        - Uses edge effective focal length for NPF calculation
        - Applies trail length ratio to star trail estimate
        - Returns additional fisheye-specific fields
    """
    metrics = {}
    
    # Store fisheye settings
    metrics['fisheye'] = fisheye
    metrics['fisheye_model'] = fisheye_model if fisheye else None
    
    # Calculate effective focal length
    if fisheye:
        effective_fl = calculate_fisheye_edge_focal_length(
            focal_length_mm, fisheye_model
        )
        trail_ratio = get_fisheye_max_trail_ratio(fisheye_model)
        
        metrics['nominal_focal_length'] = focal_length_mm
        metrics['effective_focal_length'] = effective_fl
        metrics['trail_length_ratio'] = trail_ratio
    else:
        effective_fl = focal_length_mm
        trail_ratio = 1.0
        metrics['effective_focal_length'] = focal_length_mm
        metrics['trail_length_ratio'] = 1.0
    
    # NPF calculation with effective focal length
    npf_time = calculate_npf_rule(effective_fl, aperture, pixel_pitch_um)
    metrics['npf_recommended'] = npf_time
    
    # Star trail with ratio adjustment
    base_trail = estimate_star_trail_length(...)
    metrics['star_trail_px'] = base_trail * trail_ratio
    
    # Compliance evaluation
    metrics['compliance'], metrics['overshoot_factor'] = \
        evaluate_npf_compliance(exposure_time_sec, npf_time)
    
    return metrics
```

### Display Output

```
============================================================
Fisheye Correction
============================================================
  Projection model:   Equisolid Angle Projection
  Nominal focal:      16.0mm (center)
  Effective focal:    11.3mm (edge)
  Trail length ratio: 1.41× (edge vs center)
  NPF calculation:    Based on edge (worst case)
============================================================
```

### Real-World Validation

**Equipment**: OM-D E-M1 Mark II + M.ZUIKO 8mm F1.8 Fisheye PRO

| Metric | Without `--fisheye` | With `--fisheye` |
|--------|---------------------|------------------|
| Focal length used | 16.0mm | 11.3mm (edge) |
| NPF recommended | 10.9s | 15.4s |
| Star trail estimate | ~1.4px | ~1.9px |
| Trail ratio | 1.0× | 1.41× |

**Detection Results**: 308 images → 2 candidates (both confirmed meteors)

The fisheye correction provides more accurate NPF recommendations for the entire image, preventing potential missed detections at image edges where trails would be longer than expected.

---

## 5. Projection Model Infrastructure

### Extensible Design

The implementation prepares for future projection model support:

```python
FISHEYE_PROJECTION_MODELS = {
    "EQUISOLID": {
        "name": "Equisolid Angle Projection",
        "description": "Equal-area projection (r = 2f × sin(θ/2))",
        "formula": "r = 2f × sin(θ/2)",
        "edge_factor": 0.707,  # cos(45°)
    },
    # Future implementations:
    # "EQUIDISTANT": {
    #     "name": "Equidistant Projection",
    #     "description": "Linear angle-to-radius (r = f × θ)",
    #     "formula": "r = f × θ",
    #     "edge_factor": 0.637,  # 2/π
    # },
    # "STEREOGRAPHIC": {
    #     "name": "Stereographic Projection",
    #     "description": "Conformal projection (r = 2f × tan(θ/2))",
    #     "formula": "r = 2f × tan(θ/2)",
    #     "edge_factor": 0.5,  # 1/tan(45°)/2
    # },
}

DEFAULT_FISHEYE_MODEL = "EQUISOLID"
```

### Projection Comparison

| Projection | Formula | Edge Factor | Use Case |
|------------|---------|-------------|----------|
| Equisolid | $r = 2f\sin(\theta/2)$ | 0.707 | Most fisheye lenses |
| Equidistant | $r = f\theta$ | 0.637 | Scientific/mapping |
| Stereographic | $r = 2f\tan(\theta/2)$ | 0.5 | Low distortion |

### Future Enhancement Path

1. **Auto-detection**: Analyze lens EXIF for projection type
2. **Custom profiles**: User-defined lens characteristics
3. **Per-region optimization**: Different thresholds for center vs edge

---

## 6. CLI Integration

### New Options (v1.5.x)

| Option | Version | Description |
|--------|---------|-------------|
| `--sensor-type TYPE` | v1.5.0 | Select sensor preset |
| `--list-sensor-types` | v1.5.0 | Display available presets |
| `--fisheye` | v1.5.3 | Enable fisheye correction |

### Usage Examples

```bash
# Basic usage with sensor preset
python detect_meteors_cli.py --auto-params --sensor-type MFT

# Medium format
python detect_meteors_cli.py --auto-params --sensor-type MF44X33

# Fisheye lens
python detect_meteors_cli.py --auto-params \
  --sensor-type MFT \
  --focal-length 16 \
  --fisheye

# NPF analysis with fisheye
python detect_meteors_cli.py --show-npf \
  --sensor-type MFT \
  --focal-length 16 \
  --fisheye

# Override preset value
python detect_meteors_cli.py --auto-params \
  --sensor-type MFT \
  --pixel-pitch 2.9  # OM-1 specific
```

### Shell Completion

Both bash and zsh completion scripts support all new options:

```bash
# Bash
python detect_meteors_cli.py --sensor-type <TAB>
# Shows: 1INCH MFT APS-C APS-C_CANON APS-H FF MF44X33 MF54X40

python detect_meteors_cli.py --<TAB>
# Includes: --fisheye --sensor-type --list-sensor-types
```

---

## 7. Test Coverage

### New Test Files

| File | Tests | Coverage |
|------|-------|----------|
| `test_sensor_presets_v1x.py` | 42 | Preset values, application, legacy compatibility |
| `test_sensor_validation_v1x.py` | 23 | Override validation, threshold calculations |
| `test_fisheye_v1x.py` | 27 | Focal length, trail ratio, NPF integration |

### Test Categories

**Sensor Presets (42 tests)**:
- Preset structure validation
- Value range verification
- Case-insensitive lookup
- Alias resolution
- Override priority
- Legacy compatibility (CROP_FACTORS, DEFAULT_SENSOR_WIDTHS)

**Sensor Validation (23 tests)**:
- Warning threshold calculations
- Boundary condition testing
- Real-world scenario validation
- Edge cases (None values, zero values)

**Fisheye Correction (27 tests)**:
- Effective focal length at various radii
- Edge focal length calculation
- Trail length ratio progression
- Max trail ratio verification
- NPF metrics integration
- Compliance evaluation with fisheye

### Total Test Count

**v1.5.3**: 228 tests (previously 136 in v1.4.x)

---

## 8. Backward Compatibility

### API Compatibility

All v1.5.x changes are **fully backward compatible**:

| Feature | v1.4.x Command | v1.5.x Status |
|---------|----------------|---------------|
| Manual sensor width | `--sensor-width 17.3` | ✅ Works unchanged |
| Manual pixel pitch | `--pixel-pitch 3.3` | ✅ Works unchanged |
| Focal factor | `--focal-factor MFT` | ✅ Works unchanged |
| Auto params | `--auto-params` | ✅ Works unchanged |

### Legacy Dictionary Compatibility

```python
# These dictionaries are auto-generated from SENSOR_PRESETS
# for backward compatibility with external code

CROP_FACTORS = {
    "MFT": 2.0,
    "APS-C": 1.5,
    "FF": 1.0,
    # ... etc
}

DEFAULT_SENSOR_WIDTHS = {
    "MFT": 17.3,
    "APS-C": 23.5,
    "FF": 36.0,
    # ... etc
}
```

### Migration Path

**Optional upgrade** (recommended):

```bash
# v1.4.x style (still works)
python detect_meteors_cli.py --auto-params --sensor-width 17.3 --focal-factor MFT

# v1.5.x style (simpler)
python detect_meteors_cli.py --auto-params --sensor-type MFT
```

---

## Document Version

- **Version**: 1.0 (v1.5.x additions)
- **Last Updated**: 2025-12-02
- **Software Version**: 1.5.3
- **Main Document**: [[Technical Processing Overview|Technical Processing Overview]]
- **Previous Document**: [[Technical Processing Overview v1.4 Additions|Technical Processing Overview v1.4 Additions]]

---

## References

1. **Fisheye Projection Models**:
   - Kannala, J. & Brandt, S. (2006). "A Generic Camera Model and Calibration Method for Conventional, Wide-Angle, and Fish-Eye Lenses"
   - Hughes, C. et al. (2010). "Equidistant Fish-Eye Calibration and Rectification"

2. **Equisolid Angle Projection**:
   - Formula: $r = 2f \sin(\theta/2)$
   - Equal-area property preserves relative brightness

3. **Medium Format Photography**:
   - Phase One Technical Notes on Crop Factors
   - Hasselblad Sensor Specifications

4. **Previous Documents**:
   - [[Technical Processing Overview|Technical Processing Overview]]
   - [[Technical Processing Overview v1.3 Additions|Technical Processing Overview v1.3 Additions]]
   - [[Technical Processing Overview v1.4 Additions|Technical Processing Overview v1.4 Additions]]
