# Technical Processing Overview - v1.5 Additions

## Sensor Type Presets and Fisheye Lens Correction

### Abstract

Version 1.5.x introduced significant improvements in camera configuration and specialized optics handling. This document describes the unified sensor type preset system (v1.5.0), medium format support with sub-1.0 crop factors (v1.5.1), sensor override validation (v1.5.2), and fisheye lens correction using equisolid angle projection (v1.5.3). These enhancements reduce configuration complexity while extending support to professional medium format cameras and specialized wide-angle optics.

For the complete system architecture, see [[Technical Processing Overview|Technical Processing Overview]].

---

## 1. Introduction

### 1.1 Evolution from v1.4

Version 1.4.1 established physics-based parameter optimization through NPF Rule integration. However, accurate NPF calculation still required users to specify multiple sensor parameters manually. Version 1.5.x addresses this through unified presets and specialized optics support.

### 1.2 Version History

| Version | Feature | Impact |
|---------|---------|--------|
| v1.5.0 | Sensor Type Presets | Single-parameter camera configuration |
| v1.5.1 | Medium Format Support | Crop factors < 1.0 for large sensors |
| v1.5.2 | Override Validation | Misconfiguration detection and warnings |
| v1.5.3 | Fisheye Correction | Position-dependent focal length compensation |

### 1.3 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                  SENSOR CONFIGURATION SYSTEM (v1.5.x)                       │
└─────────────────────────────────────────────────────────────────────────────┘

                          ┌─────────────────────────┐
                          │   --sensor-type MFT     │
                          └────────────┬────────────┘
                                       │
                                       ▼
  ┌────────────────────────────────────────────────────────────────────────┐
  │                      SENSOR PRESET LOOKUP (v1.5.0)                     │
  │  ┌─────────────────────────────────────────────────────────────────┐   │
  │  │  SENSOR_PRESETS = {                                             │   │
  │  │    "1INCH":     { crop: 2.7,  width: 13.2mm, pitch: 2.4μm }     │   │
  │  │    "MFT":       { crop: 2.0,  width: 17.3mm, pitch: 3.3μm }     │   │
  │  │    "APS-C":     { crop: 1.5,  width: 23.5mm, pitch: 3.9μm }     │   │
  │  │    "APS-C_CANON":{ crop: 1.6, width: 22.3mm, pitch: 4.1μm }     │   │
  │  │    "APS-H":     { crop: 1.3,  width: 27.9mm, pitch: 5.7μm }     │   │
  │  │    "FF":        { crop: 1.0,  width: 36.0mm, pitch: 4.3μm }     │   │
  │  │    "MF44X33":   { crop: 0.79, width: 43.8mm, pitch: 3.76μm }    │◀──┼─ v1.5.1
  │  │    "MF54X40":   { crop: 0.64, width: 53.4mm, pitch: 4.6μm }     │   │
  │  │  }                                                              │   │
  │  └─────────────────────────────────────────────────────────────────┘   │
  └──────────────────────────────────┬─────────────────────────────────────┘
                                     │
           ┌─────────────────────────┼─────────────────────────┐
           │                         │                         │
           ▼                         ▼                         ▼
  ┌─────────────────┐    ┌─────────────────────┐    ┌─────────────────────┐
  │ CLI Overrides   │    │ Override Validation │    │ Fisheye Correction  │
  │ (Priority 1)    │    │ (v1.5.2)            │    │ (v1.5.3)            │
  ├─────────────────┤    ├─────────────────────┤    ├─────────────────────┤
  │ --sensor-width  │    │ sensor_width: ±30%  │    │ --fisheye flag      │
  │ --pixel-pitch   │    │ pixel_pitch: ±50%   │    │                     │
  │ --focal-factor  │    │                     │    │ f_eff = f × cos(θ/2)│
  │                 │    │ ⚠ Warning if        │    │                     │
  │ Overrides       │    │   deviation exceeds │    │ Uses edge focal for │
  │ preset values   │    │   threshold         │    │ NPF calculation     │
  └────────┬────────┘    └──────────┬──────────┘    └──────────┬──────────┘
           │                        │                          │
           └────────────────────────┼──────────────────────────┘
                                    │
                                    ▼
                    ┌───────────────────────────────┐
                    │   NPF Rule Calculation        │
                    │   (with corrected parameters) │
                    └───────────────────────────────┘
```

---

## 2. Sensor Type Preset System (v1.5.0)

### 2.1 Problem Statement

Prior to v1.5.0, accurate NPF calculation required specifying multiple parameters:

```bash
# v1.4.x: Error-prone multi-parameter configuration
python detect_meteors_cli.py --auto-params \
  --sensor-width 17.3 \
  --focal-factor 2.0 \
  --pixel-pitch 3.3
```

This approach had several drawbacks:
- Required users to look up sensor specifications
- Error-prone (easy to mix up values between cameras)
- No validation of parameter consistency
- Verbose command lines

### 2.2 Solution: Unified Presets

```bash
# v1.5.0+: Single parameter replaces all sensor configuration
python detect_meteors_cli.py --auto-params --sensor-type MFT
```

### 2.3 Preset Data Structure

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
    # v1.5.1 additions (medium format)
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

### 2.4 Preset Lookup with Alias Support

```python
def get_sensor_preset(sensor_type: str) -> Optional[Dict]:
    """
    Retrieve sensor preset by type name.
    
    Supports case-insensitive lookup and common aliases.
    """
    normalized = sensor_type.upper().replace("-", "_")
    
    # Alias mapping for user convenience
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
```

### 2.5 Parameter Override Priority

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        PARAMETER PRIORITY HIERARCHY                        │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ PRIORITY 1: Explicit CLI Arguments (Highest)                        │   │
│  │   --sensor-width 23.5 --pixel-pitch 4.0                             │   │
│  │   • Always takes precedence over preset values                      │   │
│  │   • Enables fine-tuning for specific camera models                  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                             │
│                              ▼                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ PRIORITY 2: Sensor Preset Values                                    │   │
│  │   --sensor-type MFT                                                 │   │
│  │   • Used when CLI args not specified                                │   │
│  │   • Provides validated, consistent parameter sets                   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                             │
│                              ▼                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ PRIORITY 3: System Defaults (Lowest)                                │   │
│  │   • Used when no preset or CLI args specified                       │   │
│  │   • Falls back to v1.3.1 image-based estimation                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

### 2.6 Listing Available Presets

```bash
python detect_meteors_cli.py --list-sensor-types
```

**Output:**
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

## 3. Medium Format Support (v1.5.1)

### 3.1 Technical Challenge

Medium format sensors are **larger** than the 35mm full-frame reference, resulting in:

- **Crop factor < 1.0**: Wider field of view than 35mm equivalent
- **Reverse focal length multiplication**: Lenses appear "wider" than their nominal value

### 3.2 Mathematical Foundation

**Crop Factor Calculation:**

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        CROP FACTOR FORMULA                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│                           d_35mm                                            │
│  Crop Factor  =  ─────────────────                                          │
│                          d_sensor                                           │
│                                                                             │
│  Where:                                                                     │
│    d_35mm = √(36² + 24²) = 43.27mm  (35mm diagonal)                         │
│    d_sensor = sensor diagonal                                               │
│                                                                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│   Sensor Format     Dimensions      Diagonal     Crop Factor                │
│   ─────────────────────────────────────────────────────────                 │
│   35mm Full Frame   36×24mm         43.27mm      1.00                       │
│   MF44X33           43.8×32.9mm     54.78mm      0.79                       │
│   MF54X40           53.4×40mm       66.70mm      0.64                       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 3.3 35mm Equivalent Focal Length

For medium format (crop factor < 1.0):

```
f_35mm_equivalent = f_actual × crop_factor
```

**Examples:**
- 80mm on MF44X33: 80 × 0.79 = 63.2mm equivalent
- 80mm on MF54X40: 80 × 0.64 = 51.2mm equivalent

### 3.4 NPF Rule with Medium Format

The NPF formula remains unchanged, but the 35mm equivalent focal length is lower:

```
t_npf = (35 × N + 30 × p) / f_35mm
```

**Real-World Example: Fujifilm GFX 100S with 80mm f/1.7**

```
Given:
  Sensor: MF44X33 (43.8×32.9mm)
  Pixel pitch: 3.76μm
  Actual focal: 80mm
  35mm equiv: 80 × 0.79 = 63.2mm
  Aperture: f/1.7

NPF Calculation:
  numerator = (35 × 1.7) + (30 × 3.76)
            = 59.5 + 112.8
            = 172.3
  
  t_npf = 172.3 / 63.2 = 2.73 seconds

Result:
  Maximum exposure before star trailing: 2.73s
```

---

## 4. Sensor Override Validation (v1.5.2)

### 4.1 Purpose

Detect potential misconfiguration when users override preset values with significantly different parameters.

### 4.2 Problem Scenario

```bash
# Common mistake: Wrong sensor type selected
python detect_meteors_cli.py --auto-params \
  --sensor-type MFT \
  --sensor-width 23.5  # This is APS-C width, not MFT!
```

Without validation, this would silently produce incorrect NPF calculations.

### 4.3 Validation Algorithm

```python
def validate_sensor_overrides(args, preset: Dict) -> List[str]:
    """
    Validate user overrides against preset values.
    
    Warning Thresholds:
        - sensor_width: ±30% deviation triggers warning
        - pixel_pitch: ±50% deviation triggers warning
    
    Returns:
        List of warning messages (empty if no issues)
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

### 4.4 Threshold Rationale

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      VALIDATION THRESHOLD RATIONALE                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  SENSOR WIDTH (±30% threshold)                                              │
│  ─────────────────────────────                                              │
│    • Sensor sizes are fixed physical characteristics                        │
│    • 30% deviation strongly indicates wrong sensor type                     │
│    • Example: MFT (17.3mm) vs APS-C (23.5mm) = 35.8% difference → WARNING   │
│                                                                             │
│  PIXEL PITCH (±50% threshold)                                               │
│  ────────────────────────────                                               │
│    • Pixel pitch varies more within same sensor format                      │
│    • High-resolution vs standard resolution variants                        │
│                                                                             │
│    Examples (within same format - no warning):                              │
│      OM-1 (3.3μm) vs E-M1X (3.7μm) = 12% difference ✓                       │
│      OM-1 (3.3μm) vs FF default (4.3μm) = 30% difference ✓                  │
│                                                                             │
│    Example (wrong format - warning):                                        │
│      OM-1 (3.3μm) vs wrong preset (7.0μm) = 112% difference → WARNING       │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 4.5 Warning Display

```
======================================================================
⚠ Warning: --sensor-width 23.5mm deviates 35.8% from 
           --sensor-type MFT preset (17.3mm)
======================================================================
```

### 4.6 Design Philosophy

**Non-blocking warnings**: Processing continues after displaying warnings. This preserves flexibility for legitimate use cases:

- Testing different configurations
- Using non-standard sensor modifications
- Compensating for specific optical characteristics
- Research and experimentation

---

## 5. Fisheye Lens Correction (v1.5.3)

### 5.1 The Fisheye Problem

Fisheye lenses use non-rectilinear projection geometries, causing:

1. **Varying magnification** across the image
2. **Position-dependent effective focal length**
3. **Non-uniform star trail lengths**

Without correction, NPF calculations based on nominal focal length are:
- **Too conservative** for the image center
- **Potentially insufficient** for the image edges

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        FISHEYE PROJECTION PROBLEM                          │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│            Rectilinear Lens                    Fisheye Lens                │
│         ┌─────────────────────┐           ┌─────────────────────┐          │
│         │                     │           │         ╭─╮         │          │
│         │  ═══════════════    │           │     ╭───╯ ╰───╮     │          │
│         │  ═══════════════    │           │   ╭─╯         ╰─╮   │          │
│         │  ═══════════════    │           │  ╭╯             ╰╮  │          │
│         │  ═══════════════    │           │  │               │  │          │
│         │                     │           │  ╰╮             ╭╯  │          │
│         └─────────────────────┘           └─────────────────────┘          │
│                                                                            │
│         Uniform magnification              Decreasing magnification        │
│         across entire frame                toward edges                    │
│                                                                            │
│         f_eff = f_nominal                  f_eff = f × cos(θ/2)            │
│         (everywhere)                       (position-dependent)            │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Equisolid Angle Projection

The **equisolid angle projection** (等立体角射影) is the most common fisheye projection model. It preserves area relationships:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    EQUISOLID ANGLE PROJECTION                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Projection Formula:                                                        │
│                                                                             │
│        r = 2f × sin(θ/2)                                                    │
│                                                                             │
│  Where:                                                                     │
│    r = distance from image center (normalized: 0 at center, 1 at edge)      │
│    f = nominal focal length                                                 │
│    θ = angle from optical axis (0° at center, 90° at edge for 180° FOV)     │
│                                                                             │
│  Magnification (derivative):                                                │
│                                                                             │
│        dr/dθ = f × cos(θ/2)                                                 │
│                                                                             │
│  At center (θ = 0°):   dr/dθ = f × 1.0 = f        (nominal magnification)   │
│  At edge (θ = 90°):    dr/dθ = f × 0.707 ≈ 0.707f (reduced magnification)   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.3 Effective Focal Length

The effective focal length at any image position:

```
f_eff(r) = f_nominal × cos(θ/2)
```

```
┌────────────────────────────────────────────────────────────────────────────┐
│                 EFFECTIVE FOCAL LENGTH VS POSITION                         │
├────────────────────────────────────────────────────────────────────────────┤
│                                                                            │
│  Position        θ          cos(θ/2)      f_eff (16mm nominal)             │
│  ────────────────────────────────────────────────────────────              │
│  Center (r=0)    0°         1.000         16.0mm                           │
│  r=0.25          22.5°      0.981         15.7mm                           │
│  r=0.50          45°        0.924         14.8mm                           │
│  r=0.75          67.5°      0.831         13.3mm                           │
│  Edge (r=1)      90°        0.707         11.3mm                           │
│                                                                            │
│                    Image Cross-Section                                     │
│                                                                            │
│        f_eff:   11.3   13.3   14.8   16.0   14.8   13.3   11.3             │
│                  │      │      │      │      │      │      │               │
│                  ▼      ▼      ▼      ▼      ▼      ▼      ▼               │
│        ┌─────────────────────────────────────────────────────┐             │
│        │  edge       mid              center                 │             │
│        └─────────────────────────────────────────────────────┘             │
│                                                                            │
└────────────────────────────────────────────────────────────────────────────┘
```

### 5.4 Implementation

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
        normalized_radius: Position from center (0.0=center, 1.0=edge)
        projection_model: Projection type ("EQUISOLID")
    
    Returns:
        Effective focal length at specified position (mm)
    """
    r = np.clip(normalized_radius, 0.0, 1.0)
    
    if projection_model == "EQUISOLID":
        # At r=1 (edge), θ=90° → θ/2=45°
        theta_half = r * np.pi / 4.0
        compression_factor = np.cos(theta_half)
        return nominal_focal_length_mm * compression_factor
    
    return nominal_focal_length_mm


def calculate_fisheye_edge_focal_length(
    nominal_focal_length_mm: float,
    projection_model: str = "EQUISOLID"
) -> float:
    """
    Calculate effective focal length at image edge (worst case for NPF).
    
    For equisolid 180° diagonal:
        Edge focal = nominal × cos(45°) ≈ 0.707 × nominal
    
    Examples:
        8mm fisheye → 5.66mm effective at edge
        16mm (35mm equiv.) → 11.3mm effective at edge
    """
    if projection_model == "EQUISOLID":
        return nominal_focal_length_mm * np.cos(np.pi / 4.0)
    
    return nominal_focal_length_mm
```

### 5.5 Star Trail Length Ratio

Stars at image edges produce **longer trails** due to lower effective magnification:

```
Trail Ratio(r) = f_nominal / f_eff(r) = 1 / cos(θ/2)
```

At the edge (θ = 90°):
```
Trail Ratio_edge = 1 / cos(45°) = √2 ≈ 1.414
```

```python
def calculate_fisheye_trail_length_ratio(
    normalized_radius: float,
    projection_model: str = "EQUISOLID"
) -> float:
    """
    Calculate star trail length ratio at position vs center.
    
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
        return 1.0 / compression_factor if compression_factor > 0 else 1.0
    
    return 1.0
```

### 5.6 NPF Metrics Integration

When `--fisheye` is enabled, NPF calculations use edge (worst-case) values:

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
    Calculate comprehensive NPF metrics with optional fisheye correction.
    """
    metrics = {}
    metrics['fisheye'] = fisheye
    metrics['fisheye_model'] = fisheye_model if fisheye else None
    
    if fisheye:
        # Use edge focal length for worst-case NPF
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
    
    return metrics
```

### 5.7 Real-World Validation

**Equipment**: OM-D E-M1 Mark II + M.ZUIKO 8mm F1.8 Fisheye PRO

| Metric | Without `--fisheye` | With `--fisheye` |
|--------|---------------------|------------------|
| Focal length used | 16.0mm | 11.3mm (edge) |
| NPF recommended | 10.9s | 15.4s |
| Star trail estimate | ~1.4px | ~1.9px |
| Trail ratio | 1.0× | 1.41× |

**Detection Results**: 308 images → 2 candidates (both confirmed meteors)

The fisheye correction provides more accurate NPF recommendations for the entire image, preventing potential missed detections at edges.

### 5.8 Display Output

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

---

## 6. Projection Model Infrastructure

### 6.1 Extensible Design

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
    #     "formula": "r = f × θ",
    #     "edge_factor": 0.637,  # 2/π
    # },
    # "STEREOGRAPHIC": {
    #     "name": "Stereographic Projection",
    #     "formula": "r = 2f × tan(θ/2)",
    #     "edge_factor": 0.5,
    # },
}

DEFAULT_FISHEYE_MODEL = "EQUISOLID"
```

### 6.2 Projection Comparison

| Projection | Formula | Edge Factor | Typical Use Case |
|------------|---------|-------------|------------------|
| Equisolid | r = 2f×sin(θ/2) | 0.707 | Most fisheye lenses |
| Equidistant | r = f×θ | 0.637 | Scientific/mapping |
| Stereographic | r = 2f×tan(θ/2) | 0.5 | Low distortion preference |

### 6.3 Future Enhancement Path

1. **Auto-detection**: Analyze lens EXIF for projection type
2. **Custom profiles**: User-defined lens characteristics
3. **Per-region optimization**: Different thresholds for center vs edge

---

## 7. CLI Integration

### 7.1 New Options (v1.5.x)

| Option | Version | Description |
|--------|---------|-------------|
| `--sensor-type TYPE` | v1.5.0 | Select sensor preset |
| `--list-sensor-types` | v1.5.0 | Display available presets |
| `--fisheye` | v1.5.3 | Enable fisheye correction |

### 7.2 Usage Examples

```bash
# Basic usage with sensor preset
python detect_meteors_cli.py --auto-params --sensor-type MFT

# Medium format camera
python detect_meteors_cli.py --auto-params --sensor-type MF44X33

# Fisheye lens on MFT
python detect_meteors_cli.py --auto-params \
  --sensor-type MFT \
  --focal-length 16 \
  --fisheye

# NPF analysis with fisheye
python detect_meteors_cli.py --show-npf \
  --sensor-type MFT \
  --focal-length 16 \
  --fisheye

# Override preset value for specific camera model
python detect_meteors_cli.py --auto-params \
  --sensor-type MFT \
  --pixel-pitch 2.9  # OM-1 specific
```

### 7.3 Shell Completion

Both bash and zsh completion scripts support all new options:

```bash
# Bash completion
python detect_meteors_cli.py --sensor-type <TAB>
# Shows: 1INCH MFT APS-C APS-C_CANON APS-H FF MF44X33 MF54X40

python detect_meteors_cli.py --<TAB>
# Includes: --fisheye --sensor-type --list-sensor-types
```

---

## 8. Test Coverage

### 8.1 New Test Files

| File | Tests | Coverage Area |
|------|-------|---------------|
| `test_sensor_presets_v1x.py` | 42 | Preset values, application, legacy compatibility |
| `test_sensor_validation_v1x.py` | 23 | Override validation, threshold calculations |
| `test_fisheye_v1x.py` | 27 | Focal length, trail ratio, NPF integration |

### 8.2 Test Categories

**Sensor Presets (42 tests):**
- Preset structure validation
- Value range verification
- Case-insensitive lookup
- Alias resolution
- Override priority
- Legacy compatibility (CROP_FACTORS, DEFAULT_SENSOR_WIDTHS)

**Sensor Validation (23 tests):**
- Warning threshold calculations
- Boundary condition testing
- Real-world scenario validation
- Edge cases (None values, zero values)

**Fisheye Correction (27 tests):**
- Effective focal length at various radii
- Edge focal length calculation
- Trail length ratio progression
- Max trail ratio verification
- NPF metrics integration
- Compliance evaluation with fisheye

### 8.3 Total Test Count

**v1.5.13**: 228 tests (previously 136 in v1.4.x)

---

## 9. Backward Compatibility

### 9.1 API Compatibility

All v1.5.x changes are **fully backward compatible**:

| Feature | v1.4.x Command | v1.5.x Status |
|---------|----------------|---------------|
| Manual sensor width | `--sensor-width 17.3` | ✅ Works unchanged |
| Manual pixel pitch | `--pixel-pitch 3.3` | ✅ Works unchanged |
| Focal factor | `--focal-factor MFT` | ✅ Works unchanged |
| Auto params | `--auto-params` | ✅ Works unchanged |

### 9.2 Legacy Dictionary Compatibility

```python
# Auto-generated from SENSOR_PRESETS for backward compatibility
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

### 9.3 Migration Path

**Optional upgrade (recommended):**

```bash
# v1.4.x style (still works)
python detect_meteors_cli.py --auto-params --sensor-width 17.3 --focal-factor MFT

# v1.5.x style (simpler, recommended)
python detect_meteors_cli.py --auto-params --sensor-type MFT
```

---

## 10. Summary

Version 1.5.x introduced four major enhancements:

1. **Sensor Type Presets (v1.5.0)**: Unified camera configuration through single `--sensor-type` parameter, eliminating error-prone multi-parameter specification

2. **Medium Format Support (v1.5.1)**: Extended support to professional medium format cameras with crop factors < 1.0 (MF44X33, MF54X40)

3. **Sensor Override Validation (v1.5.2)**: Automatic detection of potential misconfiguration with threshold-based warnings (±30% for sensor width, ±50% for pixel pitch)

4. **Fisheye Lens Correction (v1.5.3)**: Position-dependent focal length compensation using equisolid angle projection, ensuring accurate NPF calculations across the entire image including edges

These enhancements significantly improve usability while extending support to specialized professional equipment.

---

## References

### Fisheye Optics

1. Kannala, J. & Brandt, S. S. (2006). "A Generic Camera Model and Calibration Method for Conventional, Wide-Angle, and Fish-Eye Lenses." *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 28(8), 1335-1340.

2. Hughes, C. et al. (2010). "Equidistant Fish-Eye Calibration and Rectification by Vanishing Point Extraction." *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 32(12), 2289-2296.

### Equisolid Angle Projection

3. Equisolid Angle Projection Formula: r = 2f × sin(θ/2)
   - Equal-area property preserves relative brightness
   - Most common projection for consumer fisheye lenses

### Medium Format Photography

4. Phase One Technical Notes on Crop Factors
5. Hasselblad Sensor Specifications
6. Fujifilm GFX System Technical Documentation

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]] — Complete algorithm documentation
- [[Technical Processing Overview v1.3 Additions|Technical Processing Overview v1.3 Additions]] — Auto-parameter estimation methodology
- [[Technical Processing Overview v1.4 Additions|Technical Processing Overview v1.4 Additions]] — NPF Rule and EXIF metadata integration

---

## Document Version

| Field | Value |
|-------|-------|
| Document Version | 2.0 |
| Last Updated | 2025-12-20 |
| Software Version | 1.5.13 |
| Predecessor | [[Technical Processing Overview v1.4 Additions]] |
| Successor | [[Technical Processing Overview v1.5 Architecture Additions]] |
