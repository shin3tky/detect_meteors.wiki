# Technical Processing Overview: Physics-Based Optimization (NPF Rule)

[[日本語|Technical Processing Overview Physics‐Based Optimization (NPF Rule) (日本語)]]

Reviewed against v1.6.10 (source: `7625b0a`). Version numbers attached to features describe their introduction, not the current API contract.

## NPF Rule-based Scientific Optimization

### Abstract

Version 1.4 added shooting metadata and NPF-inspired estimates to the image-based system. The implementation combines an exposure recommendation, approximate stellar motion, and threshold heuristics. Some coefficients are empirical tuning choices, rather than consequences of meteor physics. This page documents the calculations, units, defaults, and limits. See [[Technical Processing Overview|Technical Processing Overview]] for the pipeline.

## 1. Introduction

### 1.1 Evolution from Empirical to Physics-Based Optimization

Image statistics capture actual frame differences but do not explicitly describe an optical setup. Metadata supplies focal length, aperture, exposure, and ISO. The NPF branch uses these values to propose initial settings. In the CLI, a nonzero `npf_recommended_sec` selects this branch; otherwise estimation falls back to image samples. `has_complete_data` is a separate completeness indicator, not the branch condition.

### 1.2 NPF Rule Foundation

Frédéric Michaud’s NPF rule estimates exposure duration for limiting visible star trailing on an untracked camera. It is not a meteor classifier or a universal sharpness limit. The simplified form used here omits several scene-dependent effects. [Original NPF reference](https://sahavre.fr/wp/regle-npf-rule/).

### 1.3 System Architecture

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ RAW metadata + supplied sensor/lens values                                             │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Equivalent focal length f, aperture N, exposure t                                      │
│ Pixel pitch p: supplied / width-resolution / default                                   │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ TWO CALCULATIONS FROM THE SAME SETUP                                                   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ NPF: (35N + 30p) / f -> exposure recommendation                                        │
│      t / recommendation -> overshoot                                                   │
│ Star proxy: rotation x exposure x metadata pixels per degree                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ HEURISTIC PARAMETER SELECTION                                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ diff_threshold: base 5 + ISO/exposure/overshoot -> [3, 25]                             │
│ min_area: trail proxy + focal/overshoot -> [3, 50]                                     │
│ min_line_score: 3 x trail proxy x 0.6 + factors -> [30, 200]                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ INTERPRETATION                                                                         │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ 3 x is a tuning proxy, not a measured speed ratio                                      │
│ Code uses equivalent focal length; usual NPF uses actual focal                         │
│ Keep explicit CLI threshold tokens; otherwise allow estimation                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 1. NPF-informed setup and threshold heuristics**

**Diagram notes.** Metadata-based parameter setup. Star-trail estimation is computed from focal length, exposure, and resolution; it is not derived from NPF compliance alone.

## 2. EXIF Metadata Extraction

### 2.1 Purpose

`extract_exif_metadata()` returns whatever metadata can be read. Expected extraction failures are logged, and missing values remain `None`. File-format support and available tags depend on the RAW file, rawpy/LibRaw, and Pillow.

### 2.2 Supported Metadata

| Field | Meaning / unit |
| --- | --- |
| `focal_length` | Actual lens focal length (mm) |
| `focal_length_35mm` | 35 mm-equivalent focal length (mm) |
| `iso` | ISO value |
| `exposure_time` | Exposure duration (s) |
| `f_number` | Aperture f-number |
| `camera_make`, `camera_model`, `lens_model` | Descriptive strings |
| `image_width`, `image_height` | Dimensions from metadata or RAW geometry (px) |

### 2.3 Multi-Strategy Extraction

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ START: missing fields are None                                                         │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Pillow unavailable? -> return missing fields                                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. Embedded JPEG thumbnail                                                             │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ rawpy.extract_thumb -> Pillow -> EXIF                                                  │
│ Retain values successfully extracted                                                   │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. Conditional direct read                                                             │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Actual focal_length still missing?                                                     │
│   YES -> Pillow opens RAW and reads EXIF                                               │
│   NO  -> skip this strategy                                                            │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 3. Conditional dimension read                                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ image_width or image_height still missing?                                             │
│   YES -> rawpy raw_width / raw_height                                                  │
│   NO  -> retain existing dimensions                                                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PARTIAL METADATA                                                                       │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Missing ISO / aperture / exposure remain None                                          │
│ No invented shooting defaults; dimensions may be thumbnail size                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 2. EXIF strategy chain: conditional fallbacks**

1. Read EXIF from an embedded JPEG thumbnail if Pillow is available.
2. Try `PIL.Image.open()` on the RAW file if actual focal length is still missing.
3. Read rawpy `sizes.raw_width/raw_height` if either dimension is still missing.

These are conditional fallbacks, not a general merge of every available source. Existing values are retained. The dimension fallback can also fail; thumbnail EXIF dimensions are not necessarily full RAW dimensions. With no Pillow, the extractor returns missing fields without trying rawpy dimensions.

### 2.4 EXIF Tag Mapping

| Field | Tag / ID | Conversion |
| --- | --- | --- |
| focal_length | FocalLength / 37386 | Ratio → float |
| focal_length_35 mm | FocalLengthIn 35 mmFilm / 41989 | float |
| iso | ISOSpeedRatings or PhotographicSensitivity / 34855 | int; first item for a sequence |
| exposure_time | ExposureTime / 33434 | Ratio → float |
| f_number | FNumber / 33437 | Ratio → float |
| camera_make / camera_model | Make / 271; Model / 272 | Stripped string |
| lens_model | LensModel / 42036; fallback LensSpecification | Stripped string |

### 2.5 Fallback Defaults

The extractor does not fill missing ISO with 1600, exposure with 10 s, or aperture with f/2.8. NPF metrics require `focal_length_35mm`, `f_number`, and `exposure_time`. Pixel pitch is taken from an explicit/preset value, calculated from sensor width and metadata width, or defaulted to 4.0 μm. Missing image width prevents a star-trail estimate and sets `has_complete_data=False`, but may still allow an NPF recommendation. Missing ISO simply skips ISO-based adjustments.

## 3. NPF Rule Integration

### 3.1 Scientific Foundation

Apparent stellar motion comes from Earth’s rotation; its visibility depends on optical blur, pixel sampling, focal length, direction, and acceptable image sharpness. NPF supplies a simplified exposure heuristic. Its coefficients should not be presented as a validated universal 1–2-pixel criterion or as detector-accuracy guarantees.

### 3.2 NPF Formula

$$
t_{\mathrm{npf}}=\frac{35N+30 p}{f}.
$$

N is f-number, p is physical pixel pitch (μm), and f is focal length (mm). The program passes 35 mm-equivalent focal length and physical pixel pitch to this formula. This is the implementation convention; the usual simplified NPF formula uses actual lens focal length with physical pixel pitch. The values can therefore differ for crop and medium format sensors. Treat the output as a heuristic recommendation, not a calibrated exposure limit.

### 3.3 Implementation

```python
from meteor_core.utils import calculate_pixel_pitch, calculate_npf_rule

pitch = calculate_pixel_pitch(17.3, 5240)
recommended = calculate_npf_rule(24.0, 2.8, pitch)
```

Pixel pitch is `(sensor_width_mm × 1000) / image_width_px`. The NPF function returns 0 for nonpositive focal length, aperture, or pitch. In metrics, a fisheye estimate substitutes the edge effective focal length. Values depend on whether dimensions describe the RAW mosaic or another image.

### 3.4 NPF Compliance Evaluation

Let $o=t_{\mathrm{exposure}}/t_{\mathrm{npf}}$. `evaluate_npf_compliance()` reports OK for $o\le1$, WARNING for $1<o\le1.5$, CRITICAL for $o>1.5$, and UNKNOWN if the recommendation is nonpositive. These are program labels, not calibrated probabilities of visible blur or a separate MODERATE compliance state.

### 3.5 Real-World Example

For an illustrative 17.3 mm-wide sensor with metadata width 5240 px, pitch is 3.3015 μm. Supplying **24 mm equivalent**, f/2.8, and 5 s gives `(98 + 99.0458) / 24 = 8.2102 s`, overshoot 0.609, and OK. On an MFT crop factor of 2.0, 24 mm equivalent corresponds to a 12 mm actual lens. A 24 mm actual lens would supply 48 mm equivalent and produce about 4.105 s in this implementation. Explicitly using calculated pitch differs from the MFT preset pitch 3.7 μm.

## 4. Star Trail Physics

### 4.1 Physical Model

The implementation approximates the sidereal rate as 15°/hour, or 0.0041667°/s. A sidereal day is about 23 h 56 min, so this rounded rate is slightly below the exact value. A cosine of declination models reduced angular motion near the celestial poles.

### 4.2 Trail Length Calculation

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ ANGULAR MOTION DURING EXPOSURE                                                         │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Stellar rate = 15 / 3600 degrees per second                                            │
│ Motion = rate x exposure seconds x cos(declination)                                    │
│        * ----> *  (schematic stellar displacement)                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ WHOLE-FIELD ANGULAR SCALE                                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ FOV = degrees(2 x atan(36 / (2 x equivalent focal)))                                   │
│ pixels_per_degree = metadata image width / FOV                                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ TRAIL PROXY                                                                            │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ angular motion x pixels_per_degree -> metadata pixels                                  │
│ 24 mm equiv, 5 s, width 5240 -> about 1.4804 px                                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ RESOLUTION DISTINCTION                                                                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ If metadata width is full resolution: binned displacement ~0.7402 px                   │
│ NPF threshold code still receives the original metadata-width proxy                    │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 3. Rotation to a metadata-resolution trail proxy**

$$
FOV=\frac{180}{\pi}\,2\arctan\frac{36}{2 f_{35}},\qquad L_star=\frac{15}{3600}t\cos\delta\,\frac{W}{FOV}.
$$

FOV is in degrees, t in seconds, W in metadata pixels, and δ in degrees before conversion to radians. The whole-field pixels-per-degree value is an approximation: rectilinear projection has position-dependent local scale, and diagonal-equivalent focal length does not exactly preserve horizontal FOV for different aspect ratios.

### 4.3 Implementation

```python
from meteor_core.utils import estimate_star_trail_length

trail = estimate_star_trail_length(24.0, 5.0, 5240, declination_deg=0.0)
```

Nonpositive focal length, exposure, or width returns 0. Metrics calls use the default equatorial declination. The computed value uses metadata width; it is not automatically divided by the binning factor before the NPF threshold functions consume it.

### 4.4 Declination Effects

Cosine factors are 1.000 at 0°, 0.866 at 30°, 0.707 at 45°, 0.500 at 60°, and zero at 90°. “Circumpolar” does not mean motionless; only the exact pole has zero motion in this approximation. GPS position alone cannot determine the camera’s pointing direction or the field’s declination.

### 4.5 Calculation Example

At 24 mm equivalent, 5 s, and 5240 px width: angular movement is 0.020833°, horizontal FOV is 73.740°, scale is 71.061 px/°, and trail proxy is 1.4804 px. If this width really represents the full-resolution image, the same displacement at 2×2 binned resolution is about 0.7402 px. The metrics value remains the full-width proxy.

## 5. Meteor Speed Physics

### 5.1 Physical Comparison

Stellar motion in these images is apparent motion caused by rotation; a meteor is an atmospheric luminous event. Its angular speed depends on transverse velocity and slant range, and its trail spans the luminous duration rather than necessarily the whole exposure. A fixed meteor/star speed ratio cannot describe these differences.

### 5.2 Angular Velocity Analysis

An instantaneous small-angle approximation is

$$
\omega_{\mathrm{meteor}}\simeq \frac{v_\perp}{d}\frac{180}{\pi} {\mathrm{deg/s}}.
$$

Use transverse velocity $v_\perp$, not total speed unless motion is perpendicular to the sightline. As a hypothetical example, 40 km/s transverse motion at 200 km gives 11.46°/s, about 2750 times the implemented stellar rate. This illustrates why a 3× velocity interpretation is incorrect.

### 5.3 Implementation

`estimate_meteor_trail_length(focal_length_mm, exposure_time_sec, image_width_px, meteor_speed_factor=3.0)` returns the star-trail estimate times the supplied factor. The historical parameter name is retained in code. This is a threshold proxy; no meteor range, trajectory, or luminous duration is measured.

### 5.4 Why 3× Factor

Three is the chosen default multiplier for a sensitivity-oriented initial threshold. The repository does not establish it as a universal speed ratio, a geometry-independent estimator, or an externally validated meteor-length model. It should be evaluated on labeled data for each intended setup.

## 6. Shooting Quality Assessment

### 6.1 Purpose

A compact heuristic score summarizes NPF overshoot, ISO, and equivalent focal length. It is not an objective measure of sky quality, optical quality, or detection accuracy. Missing factors are skipped and can make the result appear more favorable.

### 6.2 Scoring Algorithm

Multiply the applicable factors, starting at 1.0. NPF factor uses overshoot alone: ≤1.0→1.0, ≤1.5→0.8, ≤2.5→0.5, otherwise 0.3. ISO factor, if present: ≤1600→1.0, ≤3200→0.9, ≤6400→0.7, otherwise 0.5. Equivalent focal factor, if present: ≤24→1.0, ≤35→0.95, ≤50→0.85, otherwise 0.7.

### 6.3 Factor Weights and Rationale

The factors favor shorter exposure relative to the NPF recommendation, lower ISO, and wider fields. ISO is an amplifier setting rather than a direct universal noise measure; actual noise depends on sensor and exposure. This multiplicative scheme is a design heuristic, not a calibrated statistical weighting model.

### 6.4 Score Interpretation

EXCELLENT: score ≥0.8; GOOD: 0.6≤score<0.8; FAIR: 0.4≤score<0.6; POOR: score<0.4. Labels suggest reviewing the setup; they do not predict recall or false-positive rates.

### 6.5 Real-World Examples

Using illustrative supplied overshoots: 0.61 with ISO1600 and 24 mm equivalent gives 1.0; 1.8 with ISO6400 and 50 mm equivalent gives `0.5×0.7×0.85=0.2975` (POOR); 1.2 with ISO3200 and 18 mm equivalent gives `0.8×0.9×1.0=0.72` (GOOD). Overshoots are inputs to these examples; they cannot be inferred from camera format and aperture alone without pixel pitch.

## 7. Physics-Informed Parameter Optimization

### 7.1 diff_threshold Optimization

Start at 5.0. Add $2log_2(\max(ISO,100)/800)$ when ISO is present; add $log_2(t/15)$ when $t>15$ s; add $1.5(o-1.5)$ when $o>1.5$. Clamp to [3, 25], then use Python `round()` and convert to int. This is a separate metadata heuristic, not an adjustment to the sampled percentile threshold. ISO1600, 5 s, and o=0.61 gives 7.

### 7.2 min_area Optimization

Start at 10. If a nonzero star-trail proxy exists, start instead at `max(3, int(0.5×trail))`. Focal adjustment: f<20→`max(3, int(area×0.7))`; 20≤f<35→`max(4, int(area×0.85))`; f>70→`int(area×1.3)`. Overshoot: o>2→`int(area×1.2)`; o<0.8→`max(3, int(area×0.8))`. Finally clamp to [3, 50]. The intermediate floors and integer truncation matter. Multiplying a length to propose an area is a heuristic, not a dimensional physical derivation.

### 7.3 min_line_score Optimization

Start at 80. When focal length, exposure, and metadata width exist, call the ordinary 3× star-trail proxy and multiply by 0.6. Otherwise use `star_trail_px×3×0.6` if that metric exists. Focal factors: f<20→0.7; 20≤f<35→0.85; f>70→1.2. Exposure factors: t<5→0.8; t>20→1.1. Clamp to [30, 200].

In the first branch, the function recomputes the ordinary trail proxy and does not use the fisheye-adjusted `star_trail_px`; the fisheye multiplier affects only the fallback branch. Metadata width may be full resolution while detection is binned. These implementation details constrain the physical interpretation.

## 8. Output and Reporting

### 8.1 NPF Analysis Display

`--show-npf` reads the first input file, reports extracted values and available NPF metrics, then exits. It does not invent missing shooting values. For the calculated-pitch example: pitch≈3.30 μm, recommendation≈8.21 s, actual 5 s, overshoot≈0.61, star-trail proxy≈1.48 metadata pixels. Output labels are localized with `--locale ja`.

### 8.2 Optimization Report

The report lists the heuristic quality score and parameter changes. In the example with equivalent 24 mm, ISO1600, 5 s, pitch≈3.30 μm, and width 5240, defaults 8/10/80 become 7/3/30. Explicit CLI threshold values are retained individually. Values set only in a configuration file are not marked as explicit CLI thresholds by the auto-parameter flags and can be replaced. Current preservation checks look for separate option tokens: use `--diff-threshold 8`. The `--diff-threshold=8` form is not recognized by these auto-parameter preservation flags.

## 9. Future Enhancements

### 9.1 Implemented in v1.5.x

Sensor presets, sub-1.0 crop factors, override warnings, and fisheye estimate adjustments are described in [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]].

### 9.2 Planned for Future Versions

Possible improvements include camera-specific sensor data, per-image adaptation, pointing/plate-solving-based declination, physically calibrated lens projections, and learned parameter selection. These are directions for evaluation, not a promise of scheduled implementation.

## 10. Summary

Metadata makes parameter setup explicit. NPF and approximate star motion provide useful proxies, while ISO, area, and 3× trail factors remain heuristics. Missing metadata, resolution conventions, focal-length conventions, and fisheye approximations must be considered when interpreting recommended thresholds.

## References

### NPF Rule

- [Michaud — La Règle NPF](https://sahavre.fr/wp/regle-npf-rule/)
- [Michaud — Les coulisses de la règle NPF](https://sahavre.fr/wp/les-coulisses-de-la-regle-npf/)

### Astronomical Physics

The stellar and hypothetical meteor calculations are defined in sections 4–5. They should not be treated as measured distributions of meteor speed or altitude. Source implementation: [meteor_core/utils.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/utils.py).

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]

- [meteor_core/image_io.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/image_io.py)
- [detect_meteors_cli.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/detect_meteors_cli.py)

---

Last reviewed: 2026-10-06 · Software version: 1.6.10
