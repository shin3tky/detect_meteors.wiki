# Technical Processing Overview: Advanced Sensor & Optics Support

[[日本語|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]]



## Sensor Type Presets and Fisheye Lens Correction

### Abstract

Version 1.5 added unified sensor presets, medium-format crop factors, override warnings, and fisheye parameter estimates. These features simplify initial configuration. Preset pitch values are representative; fisheye calculations are code-level approximations rather than calibrated lens corrections. See [[Technical Processing Overview|Technical Processing Overview]] for the processing sequence.

## 1. Introduction

### 1.1 Evolution from v1.4

The metadata-based heuristics require sensor and lens assumptions. Presets group sensor width, crop factor, and representative pitch into one choice; overrides remain available for a specific camera. The lens focal length is still separate because it depends on the installed lens.

### 1.2 Feature Overview

- Sensor presets: set related sensor values together.
- Medium format: support stored crop factors below one.
- Override validation: warn on large differences from a chosen preset.
- Fisheye: adjust NPF and trail proxies using an equisolid-inspired model.

### 1.3 System Architecture

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ --sensor-type -> normalized preset lookup                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Type             | Width mm       | Crop           | Pitch um                          │
│ ------------     | ------------   | ------------   | ------------                      │
│ 1INCH            | 13.2           | 2.7            | 2.4                               │
│ MFT              | 17.3           | 2.0            | 3.7                               │
│ APS-C            | 23.5           | 1.5            | 3.9                               │
│ APS-C_CANON      | 22.3           | 1.6            | 3.2                               │
│ APS-H            | 27.9           | 1.3            | 5.7                               │
│ FF               | 36.0           | 1.0            | 4.3                               │
│ MF44X33          | 43.8           | 0.79           | 3.76                              │
│ MF54X40          | 53.4           | 0.64           | 4.6                               │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ RESOLVE SETTINGS                                                                       │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Individual CLI overrides > preset values                                               │
│ Focal length depends on lens metadata or a separate supplied value                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ VALIDATE OVERRIDES                                                                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Width deviation >30%? -> warn                                                          │
│ Pitch deviation >50%? -> warn                                                          │
│ Intentional overrides remain usable                                                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ OPTIONAL FISHEYE ESTIMATES                                                             │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Equivalent focal x 0.707; stored trail proxy x 1.414                                   │
│ Scalar parameter estimates, not image rectification                                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ NPF METRICS                                                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Selected pitch + focal/aperture/exposure -> recommendation                             │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 1. Sensor configuration and optical assumptions**

**Diagram notes.** Sensor/lens setup. No camera-model database or image rectification is implied.

## 2. Sensor Type Preset System

### 2.1 Problem Statement

Entering sensor width, crop factor, and pitch separately is verbose and makes inconsistent combinations easier. A single format still contains cameras with different pixel pitches, so grouping values cannot replace checking the camera’s specifications.

### 2.2 Solution: Unified Presets

```bash
python detect_meteors_cli.py --auto-params --sensor-type MFT
```

This sets crop factor 2.0, width 17.3 mm, and pitch 3.7 μm unless overridden. It supplies no focal length or aperture.

### 2.3 Preset Data Structure

| Sensor type | Width (mm) | Crop factor | Pixel pitch (μm) |
| --- | --- | --- | --- |
| 1INCH | 13.2 | 2.7 | 2.4 |
| MFT | 17.3 | 2.0 | 3.7 |
| APS-C | 23.5 | 1.5 | 3.9 |
| APS-C_CANON | 22.3 | 1.6 | 3.2 |
| APS-H | 27.9 | 1.3 | 5.7 |
| FF | 36.0 | 1.0 | 4.3 |
| MF44X33 | 43.8 | 0.79 | 3.76 |
| MF54X40 | 53.4 | 0.64 | 4.6 |

Each dictionary contains `focal_factor`, `sensor_width`, `pixel_pitch`, and `description`. These are the current source values. A preset pitch is used directly; specifying sensor width alone does not supersede a pitch already supplied by the preset.

### 2.4 Preset Lookup with Alias Support

`get_sensor_preset()` uppercases names and replaces hyphens and spaces with underscores, then looks up the stored key. Stored aliases include `1INCH`/`1_INCH`, `APSC`/`APS_C`, `APSC_CANON`/`APS_C_CANON`, `APSH`/`APS_H`, `FF`/`FULLFRAME`, `MF44X33`/`MF44_33`, and `MF54X40`/`MF54_40`. Thus `APS-C` works; `MF44` and `MF54` are not supported aliases. Unknown types return `None` and the CLI reports an invalid sensor configuration.

### 2.5 Parameter Override Priority

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PRIORITY 1: individual sensor CLI values                                               │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ --sensor-width / --pixel-pitch / --focal-factor                                        │
│ Supplied values take precedence over the selected preset                               │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PRIORITY 2: selected sensor preset                                                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Fill values not supplied individually                                                  │
│ MFT: width 17.3 mm, pitch 3.7 um, crop 2.0                                             │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PRIORITY 3: unspecified sensor values                                                  │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Remain None until downstream resolution                                                │
│ No preset alone does not force image-based fallback                                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ NPF PIXEL PITCH                                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Supplied or preset pitch? YES -> use it directly                                       │
│ NO -> width + metadata resolution? YES -> compute pitch                                │
│                                   NO -> default 4.0 um                                 │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 2. Overrides, presets, and pixel-pitch resolution**

Individual CLI sensor values take precedence over preset values; without either, values remain unspecified. NPF pitch resolution then uses a supplied pitch, width/resolution calculation, or default 4.0 μm. Missing a preset does not automatically imply empirical fallback if the required NPF metadata is otherwise available. Focal precedence is explicit `--focal-length`, EXIF equivalent focal length, actual EXIF focal length×crop factor, then actual focal length when no factor is available; NPF metrics still specifically require the equivalent field.

### 2.6 Listing Available Presets

```bash
python detect_meteors_cli.py --list-sensor-types --locale ja
```

The displayed values come from `SENSOR_PRESETS`; consult the command for exact labels and aliases rather than treating a historical screenshot as the current list.

## 3. Medium Format Support

### 3.1 Technical Challenge

A sensor larger than 36×24 mm has a diagonal crop factor below one. The actual lens focal length remains unchanged; only the field-of-view comparison changes. An 80 mm lens does not physically become a 63.2 mm lens when used on MF44X33.

### 3.2 Mathematical Foundation

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ DIAGONAL REFERENCE AND EQUIVALENCE                                                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Full frame      36.0 x 24.0 mm      diagonal 43.27 mm                                  │
│ +-----------------------+                                                              │
│ |                       |      c = 43.27 / sensor_diagonal                             │
│ +-----------------------+                                                              │
│                                                                                        │
│ MF44X33         43.8 x 32.9 mm      diagonal 54.78 mm                                  │
│ +-----------------------------+    stored c = 0.79                                     │
│ |                             |                                                        │
│ |                             |                                                        │
│ +-----------------------------+                                                        │
│                                                                                        │
│ MF54X40         53.4 x 40.0 mm      diagonal 66.72 mm                                  │
│ +-----------------------------------+                                                  │
│ |                                   |  geometric c ~0.6485                             │
│ |                                   |  stored c = 0.64                                 │
│ +-----------------------------------+                                                  │
│ Outlines are schematic; diagonal equivalence is not exact horizontal FOV.              │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 3. Sensor diagonals and stored crop factors**

$$
c=\frac{\sqrt{36^2+24^2}}{\sqrt{W_s^2+H_s^2}}.
$$

The reference diagonal is about 43.27 mm. MF44X33 has diagonal about 54.78 mm and c≈0.790. MF54X40 has diagonal about 66.72 mm and c≈0.6485; the code stores 0.64, rather than calculating this value from dimensions. Aspect-ratio differences mean diagonal equivalence is not exact horizontal-FOV equivalence.

### 3.3 35 mm Equivalent Focal Length

$$
f_{35}=f_{\mathrm{actual}}c.
$$

With stored factors, 80 mm gives 63.2 mm equivalent for MF44X33 and 51.2 mm for MF54X40. Metadata may already contain the equivalent value; do not multiply that value again.

### 3.4 NPF Rule with Medium Format

```text
┌────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ OPTICAL INPUTS                         │      │ CODE CONVENTION                        │
├────────────────────────────────────────┤      ├────────────────────────────────────────┤
│ Actual lens: 80 mm                     │      │ MF44X33 crop: 0.79                     │
│ Aperture: f/1.7                        │      │ Equivalent focal: 63.2 mm              │
│ Physical pitch: 3.76 um                │      │ Code: 172.3 / 63.2                     │
│ Numerator: 172.3                       │      │ Recommendation: 2.7263 s               │
└────────────────────────────────────────┘      └────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ USUAL SIMPLIFIED NPF CONVENTION                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Use actual 80 mm with physical pitch -> 172.3 / 80 = 2.1538 s                          │
│ The difference is a convention in the implementation, not a changed lens.              │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 4. Actual versus equivalent focal length in NPF calculations**

For supplied pitch 3.76 μm, f/1.7, and equivalent 63.2 mm, the code calculates `(35×1.7 + 30×3.76)/63.2 = 2.7263 s`. This is an implementation calculation, not a measured sharpness limit. Using actual 80 mm in the usual simplified formula instead gives 2.1538 s. The program passes 35 mm-equivalent focal length and physical pixel pitch to this formula. This is the implementation convention; the usual simplified NPF formula uses actual lens focal length with physical pixel pitch. The values can therefore differ for crop and medium format sensors. Treat the output as a heuristic recommendation, not a calibrated exposure limit.

## 4. Sensor Override Validation

### 4.1 Purpose

Warn when a manual width or pitch differs substantially from the chosen preset. This is a consistency check against representative values, not camera-specification verification.

### 4.2 Problem Scenario

```bash
python detect_meteors_cli.py --auto-params --sensor-type MFT --sensor-width 23.5
```

The width differs by about 35.8% from 17.3 mm and triggers a warning. The value is still used. A supplied preset pitch remains 3.7 μm unless overridden separately.

### 4.3 Validation Algorithm

For each supplied override, deviation is $|v-v_{\mathrm{preset}}|/v_{\mathrm{preset}}$. Sensor width warns when deviation is **greater than**30%; pitch warns when it is **greater than**50%. Exact equality does not trigger the deviation warning. No selected preset means no comparison of this kind.

### 4.4 Threshold Rationale

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ DEVIATION = abs(override - preset) / preset                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Width: > 0.30 -> warning        Pitch: > 0.50 -> warning                               │
│ At exactly 0.30 or 0.50 -> no deviation warning                                        │
│                                                                                        │
│ Example width: MFT 17.3 -> supplied 23.5 mm                                            │
│                (23.5 - 17.3) / 17.3 = 35.8% -> WARN                                    │
│                                                                                        │
│ Example pitch: MFT 3.7 -> supplied 4.0 um                                              │
│                (4.0 - 3.7) / 3.7 = 8.1% -> no warning                                  │
│ Inside a tolerance is not proof of a correct camera specification.                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 5. Deviation thresholds with strict boundary tests**

Width usually varies less within a nominal format than pixel pitch, which also depends on resolution. The chosen 30%/50% tolerances accommodate variation while highlighting large mismatches. A value inside the tolerance can still be wrong, and a legitimate unusual sensor can exceed it.

### 4.5 Warning Display

Warnings identify the option, supplied value, selected sensor type, reference value, and relative deviation. User-facing text can be localized. Refer to `validate_sensor_overrides()` for exact wording and values.

### 4.6 Design Philosophy

Deviation warnings allow processing to continue with an intentional override. Separate CLI validation can reject invalid sensor names or out-of-range values. A nonblocking deviation warning should not be confused with acceptance of every possible configuration.

## 5. Fisheye Lens Correction

### 5.1 The Fisheye Problem

```text
┌────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ RECTILINEAR                            │      │ EQUISOLID FISHEYE                      │
├────────────────────────────────────────┤      ├────────────────────────────────────────┤
│ r = f x tan(theta)                     │      │ r = 2f x sin(theta/2)                  │
│                                        │      │                                        │
│ Angular grid:                          │      │ Angular grid:                          │
│ | | | | | | | |                        │      │    .--------.                          │
│ ||||| near center                      │      │   /    |     \                         │
│ spacing changes at edge                │      │  ( ----+----  )                        │
│                                        │      │   \    |     /                         │
│ Local scale varies                     │      │    .--------.                          │
│ even without fisheye                   │      │                                        │
│                                        │      │ Radial and tangential                  │
│                                        │      │ scales differ                          │
└────────────────────────────────────────┘      └────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ DIAGRAMS ARE SCHEMATIC                                                                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ A single scalar cannot capture every position and motion direction.                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 6. Projection changes local angular scale**

Fisheye projection changes the mapping from sky angle to pixel displacement across the field. Even rectilinear projection has varying local angular scale; it is not uniform everywhere. A single scalar cannot generally describe radial and tangential motion across a fisheye image.

### 5.2 Equisolid Angle Projection

$$
r=2 f\sin(\theta/2),\qquad \frac{dr}{d\theta}=f\cos(\theta/2).
$$

r and f have the same length unit; θ is an angle in radians, not normalized radius. At θ=90°, radial angular scale is 0.707 f. Equal-area projection concerns solid angle to image area; it does not by itself guarantee uniform recorded brightness.

### 5.3 Effective Focal Length

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ CODE APPROXIMATION: theta = q x 90 degrees; nominal f = 16 mm                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Radius q       | theta deg      | cos(theta/2)       | f_eff mm                        │
│ 0.00           | 0.0            | 1.000              | 16.00                           │
│ 0.25           | 22.5           | 0.981              | 15.69                           │
│ 0.50           | 45.0           | 0.924              | 14.78                           │
│ 0.75           | 67.5           | 0.831              | 13.30                           │
│ 1.00           | 90.0           | 0.707              | 11.31                           │
│                                                                                        │
│ Field cross-section:                                                                   │
│ edge       middle       center       middle       edge                                 │
│ 11.31 ---- 14.78 ------- 16.00 ------- 14.78 ---- 11.31 mm                             │
│                                                                                        │
│ Exact equisolid inversion: theta = 2 x asin(q x sin(45 deg))                           │
│ The code uses the linear angular approximation, not this inverse.                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 7. The implemented focal-scale profile**

The code treats `f×cos(θ/2)` as an effective radial focal scale. With normalized radius q, it approximates `θ=q×π/2`. For q=0,0.25,0.5,0.75,1 and nominal 16 mm, values are 16.00,15.69,14.78,13.30,11.31 mm. Exact equisolid geometry with 180° coverage would instead give `θ=2×asin(q×sin(π/4))`; the code does not use this inverse mapping.

### 5.4 Implementation

```python
import math

def effective_focal(nominal_mm, normalized_radius):
    q = max(0.0, min(1.0, normalized_radius))
    return nominal_mm * math.cos(q * math.pi / 4.0)
```

This excerpt reproduces the supported EQUISOLID branch. The production helper returns nominal focal length for other model strings. The edge helper calls it at normalized radius 1.0. It does not warp any image.

### 5.5 Star Trail Length Ratio

```text
┌────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ RADIAL MOTION                          │      │ TANGENTIAL MOTION                      │
├────────────────────────────────────────┤      ├────────────────────────────────────────┤
│ Center + ----> edge                    │      │          ^                             │
│ dr/dtheta                              │      │          |  at fixed theta             │
│ = f x cos(theta/2)                     │      │ r / sin(theta)                         │
│ At 90 deg: 0.707 f                     │      │ = f / cos(theta/2)                     │
│ Smaller radial scale                   │      │ At 90 deg: 1.414 f                     │
└────────────────────────────────────────┘      └────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ IMPLEMENTED TRAIL PROXY MULTIPLIER                                                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ k(q) = 1 / cos(q x pi/4), edge k = 1.414                                               │
│ This multiplier is applied without calculating a motion direction/Jacobian.            │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 8. Radial motion, tangential motion, and the stored multiplier**

The stored code multiplier is

$$
k(q)=1/\cos(q\pi/4),
$$

reaching $\sqrt{2}$ at q=1. This must not be justified by saying that lower radial magnification physically creates longer radial trails. Radial pixel displacement for the same angular increment actually follows $dr/d\theta$ and decreases here. Tangential angular scale is $r/\sin\theta=f/\cos(\theta/2)$, so direction matters. The code does not calculate motion direction or a projection Jacobian.

### 5.6 NPF Metrics Integration

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ FISHEYE NPF METRICS                                                                    │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Equivalent focal x 0.707 -> recommended time x 1.414                                   │
│ Ordinary star_trail_px x 1.414 -> adjusted metric                                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ LINE-SCORE OPTIMIZER: focal + exposure + width available?                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ YES -> recompute ordinary 3 x star proxy -> x 0.6                                      │
│        Does not use the fisheye-adjusted star_trail_px                                 │
│ NO  -> if star_trail_px exists, use adjusted metric x 3 x 0.6                          │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ FINAL FACTORS AND LIMITS                                                               │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Apply focal/exposure factors -> clip [30,200]                                          │
│ The fisheye metric does not automatically reach every threshold branch                 │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 9. Fisheye affects metrics and line-score branches differently**

With `--fisheye`, `calculate_npf_metrics(exif_data, sensor_width_mm=None, pixel_pitch_um=None, fisheye=False, fisheye_model="EQUISOLID")` replaces equivalent focal length by 0.707×nominal for the NPF calculation and multiplies its ordinary star-trail proxy by 1.414. Thus recommended time increases by 1.414. Metric keys include `npf_recommended_sec`, `effective_focal_length`, and `trail_length_ratio`. The line-score optimizer’s full-metadata branch recomputes an ordinary trail proxy, so it does not use this adjusted star-trail metric.

### 5.7 Real-World Validation

For an illustrative 8 mm actual MFT lens with 16 mm equivalent, f/1.8, and explicit pitch 3.7 μm: the code gives `(63+111)/16=10.875 s`, or 15.380 s with the edge factor. Any star-trail proxy is multiplied by 1.414. This verifies the arithmetic, not field-wide accuracy. A count such as “308 files, two candidates” cannot establish recall without complete labels, settings, and provenance.

### 5.8 Display Output

The fisheye display reports projection model, nominal/effective focal lengths, and trail multiplier. Interpret the labels as implemented estimates, including their assumptions. For equisolid projection, $r=2f\sin(\theta/2)$ and the radial angular scale is $dr/d\theta=f\cos(\theta/2)$. Here $r$ is a physical image radius and $\theta$ is measured in radians. The code approximates $\theta$ as a linear function of normalized radius and applies an inverse-cosine trail multiplier. This multiplier describes the code, not a physical proof that edge trails are longer: radial scale actually decreases toward the edge, and tangential scale differs. The option adjusts parameter estimates; it does not rectify the image or calibrate the lens.

## 6. Projection Model Infrastructure

### 6.1 Extensible Design

The model table and helper signatures allow future extensions, but only EQUISOLID is currently implemented. Unsupported model strings fall back to nominal focal length or multiplier 1.0; they are not implemented calibrated alternatives.

### 6.2 Projection Comparison

| Projection | Radius | Radial scale at θ=90° / f |
| --- | --- | --- |
| Equisolid | $2f\sin(\theta/2)$ | 0.707 |
| Equidistant | $f\theta$ | 1.0 |
| Stereographic | $2f\tan(\theta/2)$ | 2.0 |

The latter two rows describe ideal projection formulas, not supported modes. Radius-based edge ratios and radial derivatives are different quantities and must not be substituted for one another.

### 6.3 Future Enhancement Path

Lens profiles, actual field coverage, calibrated radial/tangential motion, and region-specific parameter estimates would improve the model. Lens EXIF alone may not uniquely identify projection or calibration.

## 7. CLI Integration

### 7.1 New Options

`--sensor-type TYPE` selects a preset; `--list-sensor-types` lists them; `--fisheye` enables the supported estimate adjustment; `--show-npf` reports metrics and exits. `--focal-length` is explicitly a35 mm-equivalent value.

### 7.2 Usage Examples

```bash
python detect_meteors_cli.py --auto-params --sensor-type MF44X33
python detect_meteors_cli.py --auto-params --sensor-type MFT --focal-length 16 --fisheye
python detect_meteors_cli.py --show-npf --sensor-type MFT --focal-length 16 --fisheye
python detect_meteors_cli.py --auto-params --sensor-type MFT --pixel-pitch 3.3
```

16 mm equivalent corresponds to 8 mm actual at crop factor 2. The 3.3 μm override is an illustrative custom value, not a claim about an OM-1 specification. Input files still need the required aperture/exposure metadata for NPF processing.

### 7.3 Shell Completion

Repository bash and zsh completion scripts list sensor types and these options. Use the scripts corresponding to the checkout; completion suggestions do not replace validation by the CLI.

## 8. Test Coverage

### 8.1 New Test Files

- `tests/test_sensor_presets_v1x.py`: lookup, application, legacy dictionaries.
- `tests/test_sensor_validation_v1x.py`: deviations and boundaries.
- `tests/test_fisheye_v1x.py`: focal factors, multipliers, NPF integration.
- `tests/test_sensor_npf_integration_v1x.py`: combined parameter behavior.

### 8.2 Test Categories

Tests check stored values, normalization, overrides, warning thresholds, numerical helper outputs, and integration. Passing them confirms expected code behavior; it does not validate the optics against measured star trajectories.

### 8.3 Total Test Count

Test counts change as the repository evolves. Use the runner’s collected count for the checked-out version instead of an undated historical total. The relevant source files above define the scope.

## 9. Backward Compatibility

### 9.1 API Compatibility

Manual `--sensor-width`, `--pixel-pitch`, and `--focal-factor` options remain available alongside `--sensor-type`. The presence of these options does not imply that every historical Python plugin API remains unchanged.

### 9.2 Legacy Dictionary Compatibility

`CROP_FACTORS` and `DEFAULT_SENSOR_WIDTHS` are generated from the stored preset keys. Their key conventions follow `SENSOR_PRESETS`, including underscore aliases.

### 9.3 Migration Path

```bash
python detect_meteors_cli.py --auto-params --sensor-width 17.3 --focal-factor MFT
python detect_meteors_cli.py --auto-params --sensor-type MFT
```

These commands are not guaranteed numerically equivalent: the second also supplies pitch 3.7 μm, while the first can compute pitch from resolution or use a fallback. Compare resolved parameters when migrating.

## 10. Summary

Presets group representative sensor values, medium-format factors support wider formats, and deviation warnings help spot large mismatches. Fisheye estimates adjust scalar recommendations but are neither image rectification nor a validated field-wide optical model.

## References

### Fisheye Optics

- Kannala & Brandt (2006), “A Generic Camera Model and Calibration Method for Conventional, Wide-Angle, and Fish-Eye Lenses,” [DOI](https://doi.org/10.1109/TPAMI.2006.153).
- [ASPRS 2006: Precise Calibration of Fisheye Lens Camera System](https://www.asprs.org/a/publications/proceedings/reno2006/0072.pdf).

### Equisolid Angle Projection

The projection and its radial derivative are given in section 5.2; the distinction between radial and tangential scales is explained in section 5.5.

### Medium Format Photography

The preset table is implementation data, not a substitute for a manufacturer’s model-specific sensor specifications. Source: [meteor_core/schema.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/schema.py).

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Physics‐Based Optimization (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]

- [meteor_core/utils.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/utils.py)

## Document Version

Reviewed edition:2026-10-06, software 1.6.10.

Predecessor: [[Physics‐Based Optimization (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]

Successor: [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]

---

Last reviewed: 2026-10-06 · Software version: 1.6.10
