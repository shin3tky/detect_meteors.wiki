# Technical Processing Overview: Advanced Sensor & Optics Support

[[日本語|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]]

Terminology and notation follow the [[Technical Terminology|Technical Terminology]] page. Code identifiers and existing page URLs retain their spelling.

Figures are schematic illustrations. The numbered notes specify the operations, exact values and applicable conditions.

## Sensor Type Presets and Fisheye Parameter-Estimate Adjustment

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

![Figure 1. Sensor configuration and optical assumptions](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-06.png)

**Figure 1. Sensor configuration and optical assumptions**

**1 — Presets.** Normalized `--sensor-type` selects stored width, crop and pitch values; exact preset values are listed in the page's sensor table.

**2 — Resolution.** Individual CLI overrides take precedence. Lens focal length comes from metadata or a separately supplied value.

**3 — Validation.** Warn for width deviation >30% or pitch deviation >50%; intentional overrides remain usable.

**4 — Optics and NPF.** Optional fisheye estimates multiply equivalent focal length by 0.707 and the stored trail proxy by 1.414. These are scalar estimates, not image rectification. Pitch, focal length, aperture and exposure feed NPF metrics.

**Diagram notes.** Sensor/lens setup. No camera-model database or image rectification is implied.

## 2. Sensor Type Preset System

### 2.1 Problem Statement

Entering sensor width, crop factor, and pitch separately is verbose and makes inconsistent combinations easier. A single format still contains cameras with different pixel pitches, so grouping values cannot replace checking the camera’s specifications.

### 2.2 Solution: Unified Presets

```bash
uv run detect-meteors --auto-params --sensor-type MFT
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

![Figure 2. Overrides, presets, and pixel-pitch resolution](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-07.png)

**Figure 2. Overrides, presets, and pixel-pitch resolution**

**1 — Individual overrides.** `--sensor-width`, `--pixel-pitch` and `--focal-factor` take precedence.

**2 — Preset.** Fill values not supplied individually; MFT gives 17.3 mm, 3.7 μm and crop 2.0.

**3 — Unspecified.** Leave missing values as `None` until downstream resolution; absence of a preset alone does not force the image-based fallback.

**4 — NPF pitch.** Use supplied/preset pitch directly; otherwise compute it from width and metadata resolution when possible, then fall back to 4.0 μm.

Individual CLI sensor values take precedence over preset values; without either, values remain unspecified. NPF pitch resolution then uses a supplied pitch, width/resolution calculation, or default 4.0 μm. Missing a preset does not automatically imply empirical fallback if the required NPF metadata is otherwise available. Focal precedence is explicit `--focal-length`, EXIF equivalent focal length, actual EXIF focal length×crop factor, then actual focal length when no factor is available; NPF metrics still specifically require the equivalent field.

### 2.6 Listing Available Presets

```bash
uv run detect-meteors --list-sensor-types --locale ja
```

The displayed values come from `SENSOR_PRESETS`; consult the command for exact labels and aliases rather than treating a historical screenshot as the current list.

## 3. Medium Format Support

### 3.1 Technical Challenge

A sensor larger than 36×24 mm has a diagonal crop factor below one. The actual lens focal length remains unchanged; only the field-of-view comparison changes. An 80 mm lens does not physically become a 63.2 mm lens when used on MF44X33.

### 3.2 Mathematical Foundation

![Figure 3. Sensor diagonals and stored crop factors](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-08.png)

**Figure 3. Sensor diagonals and stored crop factors**

**1 — Reference.** Full frame is 36.0×24.0 mm, diagonal 43.27 mm; diagonal equivalence uses `c = 43.27 / sensor_diagonal`.

**2 — MF44X33.** 43.8×32.9 mm, diagonal 54.78 mm; stored crop factor 0.79.

**3 — MF54X40.** 53.4×40.0 mm, diagonal 66.72 mm; geometric crop ≈0.6485, stored crop 0.64. Diagonal equivalence does not ensure exact horizontal-field equivalence.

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

![Figure 4. Actual versus equivalent focal length in NPF calculations](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-09.png)

**Figure 4. Actual versus equivalent focal length in NPF calculations**

**1 — Code convention.** An 80 mm lens, f/1.7, 3.76 μm pitch and MF44X33 crop 0.79 produce a numerator of 172.3 and equivalent focal length 63.2 mm: `172.3 / 63.2 = 2.7263 s`.

**2 — Usual simplified convention.** Actual focal length with physical pitch gives `172.3 / 80 = 2.1538 s`. The lens is unchanged; the difference comes from the calculation convention.

For supplied pitch 3.76 μm, f/1.7, and equivalent 63.2 mm, the code calculates `(35×1.7 + 30×3.76)/63.2 = 2.7263 s`. This is an implementation calculation, not a measured sharpness limit. Using actual 80 mm in the usual simplified formula instead gives 2.1538 s. The program passes 35 mm-equivalent focal length and physical pixel pitch to this formula. This is the implementation convention; the usual simplified NPF formula uses actual lens focal length with physical pixel pitch. The values can therefore differ for crop and medium format sensors. Treat the output as a heuristic recommendation, not a calibrated exposure limit.

## 4. Sensor Override Validation

### 4.1 Purpose

Warn when a manual width or pitch differs substantially from the chosen preset. This is a consistency check against representative values, not camera-specification verification.

### 4.2 Problem Scenario

```bash
uv run detect-meteors --auto-params --sensor-type MFT --sensor-width 23.5
```

The width differs by about 35.8% from 17.3 mm and triggers a warning. The value is still used. A supplied preset pitch remains 3.7 μm unless overridden separately.

### 4.3 Validation Algorithm

For each supplied override, deviation is $|v-v_{\mathrm{preset}}|/v_{\mathrm{preset}}$. Sensor width warns when deviation is **greater than** 30%; pitch warns when it is **greater than** 50%. Exact equality does not trigger the deviation warning. No selected preset means no comparison of this kind.

### 4.4 Threshold Rationale

![Figure 5. Deviation thresholds with strict boundary tests](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-10.png)

**Figure 5. Deviation thresholds with strict boundary tests**

**1 — Width.** `abs(override - preset) / preset > 0.30` triggers a warning; exact equality does not.

**2 — Pitch.** The corresponding strict boundary is >0.50; exact equality does not trigger a warning.

**3 — Examples.** Width 17.3→23.5 mm deviates 35.8% and warns; pitch 3.7→4.0 μm deviates 8.1% and does not. Being inside tolerance is not proof of a correct camera specification.

Width usually varies less within a nominal format than pixel pitch, which also depends on resolution. The chosen 30%/50% tolerances accommodate variation while highlighting large mismatches. A value inside the tolerance can still be wrong, and a legitimate unusual sensor can exceed it.

### 4.5 Warning Display

Warnings identify the option, supplied value, selected sensor type, reference value, and relative deviation. User-facing text can be localized. Refer to `validate_sensor_overrides()` for exact wording and values.

### 4.6 Design Philosophy

Deviation warnings allow processing to continue with an intentional override. Separate CLI validation can reject invalid sensor names or out-of-range values. A nonblocking deviation warning should not be confused with acceptance of every possible configuration.

## 5. Fisheye Parameter-Estimate Adjustment

### 5.1 The Fisheye Problem

![Figure 6. Projection changes local angular scale](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-11.png)

**Figure 6. Projection changes local angular scale**

**1 — Rectilinear.** `r = f tan(theta)`; local angular scale varies even without fisheye projection.

**2 — Equisolid fisheye.** `r = 2f sin(theta/2)`; radial and tangential scales differ. These are schematic projections: one scalar cannot describe every field position and motion direction.

Fisheye projection changes the mapping from sky angle to pixel displacement across the field. Even rectilinear projection has varying local angular scale; it is not uniform everywhere. A single scalar cannot generally describe radial and tangential motion across a fisheye image.

### 5.2 Equisolid Angle Projection

$$
r=2 f\sin(\theta/2),\qquad \frac{dr}{d\theta}=f\cos(\theta/2).
$$

r and f have the same length unit; θ is an angle in radians, not normalized radius. At θ=90°, radial angular scale is 0.707 f. Equal-area projection concerns solid angle to image area; it does not by itself guarantee uniform recorded brightness.

### 5.3 Effective Focal Length

![Figure 7. The implemented focal-scale profile](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-12.png)

**Figure 7. The implemented focal-scale profile**

**1 — Implemented profile.** The approximation is `theta = q × 90°` and `f_eff = 16 cos(theta/2)` mm. At q = 0, 0.25, 0.50, 0.75, 1.00, values are 16.00, 15.69, 14.78, 13.30, 11.31 mm respectively.

**2 — Field cross-section.** The profile is symmetric about the center. The exact equisolid inverse is `theta = 2 asin(q sin(45°))`; the code uses the linear-angle approximation instead.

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

![Figure 8. Radial motion, tangential motion, and the stored multiplier](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-13.png)

**Figure 8. Radial motion, tangential motion, and the stored multiplier**

**1 — Radial motion.** `dr/dtheta = f cos(theta/2)`; at 90°, the scale is 0.707f.

**2 — Tangential motion.** `r / sin(theta) = f / cos(theta/2)`; at 90°, the scale is 1.414f.

**3 — Stored multiplier.** The code uses `k(q) = 1 / cos(q × pi/4)`, reaching 1.414 at the edge, without calculating a motion direction or Jacobian.

The stored code multiplier is

$$
k(q)=1/\cos(q\pi/4),
$$

reaching $\sqrt{2}$ at q=1. This must not be justified by saying that lower radial magnification physically creates longer radial trails. Radial pixel displacement for the same angular increment actually follows $dr/d\theta$ and decreases here. Tangential angular scale is $r/\sin\theta=f/\cos(\theta/2)$, so direction matters. The code does not calculate motion direction or a projection Jacobian.

### 5.6 NPF Metrics Integration

![Figure 9. Fisheye affects metrics and Hough segment-length score branches differently](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-14.png)

**Figure 9. Fisheye affects metrics and Hough segment-length score branches differently**

**1 — Fisheye metrics.** Equivalent focal ×0.707 increases recommended time ×1.414; ordinary `star_trail_px` is adjusted ×1.414.

**2 — Hough segment-length score branches.** When focal length, exposure and width are available, recompute the ordinary star proxy and multiply by `3 × 0.6`; this branch does not use adjusted `star_trail_px`. Otherwise use the stored adjusted metric when available.

**3 — Final threshold.** Apply focal/exposure factors and clip to [30,200]. A fisheye-adjusted metric does not automatically reach every threshold branch.

With `--fisheye`, `calculate_npf_metrics(exif_data, sensor_width_mm=None, pixel_pitch_um=None, fisheye=False, fisheye_model="EQUISOLID")` replaces equivalent focal length by 0.707×nominal for the NPF calculation and multiplies its ordinary star-trail proxy by 1.414. Thus recommended time increases by 1.414. Metric keys include `npf_recommended_sec`, `effective_focal_length`, and `trail_length_ratio`. The Hough segment-length score estimator’s full-metadata branch recomputes an ordinary trail proxy, so it does not use this adjusted star-trail metric.

### 5.7 Numerical Example and Evaluation Limits

For an illustrative 8 mm actual MFT lens with 16 mm equivalent, f/1.8, and explicit pitch 3.7 μm: the code gives `(63+111)/16=10.875 s`, or 15.380 s with the edge factor. Any star-trail proxy is multiplied by 1.414. This verifies the arithmetic, not field-wide accuracy. A count such as “308 files, two candidates” cannot establish recall without complete labels, settings, and provenance.

### 5.8 Display Output

The fisheye display reports projection model, nominal/effective focal lengths, and trail multiplier. Interpret the labels as implemented estimates, including their assumptions. For equisolid projection, $r=2f\sin(\theta/2)$ and the radial angular scale is $dr/d\theta=f\cos(\theta/2)$. Here $r$ is a physical image radius and $\theta$ is measured in radians. The code approximates $\theta$ as a linear function of normalized radius and applies an reciprocal-cosine trail multiplier. This multiplier describes the code, not a physical proof that edge trails are longer: radial scale actually decreases toward the edge, and tangential scale differs. The option adjusts parameter estimates; it does not rectify the image or calibrate the lens.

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

`--sensor-type TYPE` selects a preset; `--list-sensor-types` lists them; `--fisheye` enables the supported estimate adjustment; `--show-npf` reports metrics and exits. `--focal-length` is explicitly a 35 mm-equivalent value.

### 7.2 Usage Examples

```bash
uv run detect-meteors --auto-params --sensor-type MF44X33
uv run detect-meteors --auto-params --sensor-type MFT --focal-length 16 --fisheye
uv run detect-meteors --show-npf --sensor-type MFT --focal-length 16 --fisheye
uv run detect-meteors --auto-params --sensor-type MFT --pixel-pitch 3.3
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
uv run detect-meteors --auto-params --sensor-width 17.3 --focal-factor MFT
uv run detect-meteors --auto-params --sensor-type MFT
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

The preset table is implementation data, not a substitute for a manufacturer’s model-specific sensor specifications. Source: [meteor_core/schema.py](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/schema.py).

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]

- [meteor_core/utils.py](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/utils.py)

## Document Version

Reviewed edition: 2026-11-07, software 1.6.11.

Predecessor: [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]

Successor: [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]

---

Last reviewed: 2026-11-07 · Software version: 1.6.11
