# Technical Processing Overview: Meteor Detection Algorithm

[[日本語|Technical Processing Overview (日本語)]]

Terminology and notation follow the [[Technical Terminology|Technical Terminology]] page. Code identifiers and existing page URLs retain their spelling.

Figures are schematic illustrations. The numbered notes specify the operations, exact values and applicable conditions.

## Abstract

Detect Meteors extracts candidate frames from sequential RAW photographs using absolute frame differences, binary masks, morphological opening, Hough line segments, and contour geometry. This page explains the default detector and its parameter-estimation paths. It documents algorithm behavior and assumptions; it does not establish recall, precision, or astronomical identification of meteors.

## 1. Introduction

### 1.1 Problem Statement

Meteor trails must be distinguished from stars, hot pixels, cosmic-ray artifacts, satellites, aircraft, and changing foreground or clouds. Trails are often approximately straight, but this feature is not unique to meteors. A short event commonly appears in one exposure; events spanning an exposure boundary and persistent trains are exceptions.

### 1.2 Approach

Absolute differencing highlights pixels that change between adjacent frames. Identical stationary backgrounds cancel; unregistered star motion, atmospheric changes, and camera movement remain. The detector identifies candidate structure in the difference mask, and the pipeline saves the current file for review. A previous-frame event may therefore also flag the following pair.

### 1.3 Document Scope

The processing sequence comes from the default `HoughDetector`; alternative detector plugins can implement other algorithms. Historical additions remain grouped by their introduction: empirical estimation (v1.3), NPF/EXIF (v1.4), and sensor/fisheye support (v1.5). Current contracts and hook behavior are covered in the architecture pages.

- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]
- [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]
- [[Hook System Architecture|Technical Processing Overview Hook System Architecture]]

## 2. System Architecture Overview

### 2.1 Processing Pipeline

![Figure 1. Eight stages of the default detector](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-01.png)

**Figure 1. Eight stages of the default detector**

**1 — Loading.** Average each 2×2 RAW mosaic block into one single-channel `uint16` pixel; the analysis image has one quarter as many pixels.

**2 — Difference.** Take the absolute difference of adjacent images. Unchanged stars cancel; moving stars and trails from either image can remain because the sign is lost.

**3 — Threshold.** Values above `diff_threshold` become 255; other values become 0 in a `uint8` mask.

**4 — ROI.** Take the pixelwise AND of the binary mask and the polygonal sky ROI mask to suppress pixels outside ROI.

**5 — Opening.** A 3×3 square structuring element removes isolated structures. Thick structures can survive; long but narrow trails can disappear.

**6 — Lines.** `HoughLinesP` returns segments. The image-wide Hough segment-length score is the sum of their lengths; overlapping segments may contribute more than once.

**7 — Contours.** For a contour with `A > min_area`, use a minimum-area enclosing rectangle. Compute `R = long_side / max(short_side, 1)` and skip zero-sided rectangles.

**8 — Decision.** Require `S >= min_line_score` over the whole mask AND at least one contour satisfying `A > min_area` and `R > min_aspect_ratio`. Save the current RAW and candidate debug image for human review. Lines are not assigned to that contour.

**Diagram notes.** Default processing sequence. All spatial thresholds refer to the analysis image after binning, unless the parameter-estimation function explicitly uses metadata resolution.

### 2.2 Parameter Estimation Architecture

![Figure 2. Alternative parameter-estimation paths](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-44.png)

**Figure 2. Alternative parameter-estimation paths**

**1 — Startup.** `--auto-params` extracts initial metadata and calculates NPF metrics.

**2 — Branch.** Nonzero `npf_recommended_sec` selects NPF/metadata heuristics; otherwise use sampled differences, bright-region contours and image diagonal. `has_complete_data` is a separate diagnostic indicator.

**3 — Starting parameters.** Empirical ranges: difference [3,18], area floor 10 with clip [8,50], Hough segment-length score [40,150]. NPF ranges: [3,25], [3,50], [30,200]. Preserve individual CLI thresholds; do not re-estimate automatically per frame.

**Diagram notes.** Alternative estimation paths. The CLI derives a parameter set at startup from the first file and/or initial samples. It does not combine every estimator or adapt to each frame automatically.

## 3. Core Algorithms

### 3.1 RAW Image Loading and Binning

`load_and_bin_raw_fast()` reads `raw.raw_image` and computes

$$
P_b(i,j)=\left\lfloor\frac{P(2 i,2 j)+P(2 i,2 j+1)+P(2 i+1,2 j)+P(2 i+1,2 j+1)}{4}\right\rfloor.
$$

Sliced views avoid copying the source quadrants, but a `uint32` accumulator and a `uint16` output are allocated. Binning yields one-quarter as many pixels as the full mosaic. The SNR factor of two is an ideal result for independent equal-variance noise and equal signal, not a general promise for CFA trails. No demosaicing, black-level subtraction, or color calibration occurs in this function. Odd mosaic dimensions are not explicitly cropped before the slices are added.

### 3.2 Temporal Differencing

`cv2.absdiff()` computes

$$
D(x,y)=|I_t(x,y)-I_{t-1}(x,y)|
$$

without unsigned-subtraction wraparound. A stationary star with unchanged intensity gives a small difference; moving stars and transient trails can give large differences. Satellites and aircraft can also create linear features. No sign or direction of motion is retained.

### 3.3 Binarization and Threshold Selection

```math
M(x,y)=\begin{cases}
255 & D(x,y)>\tau \\ 0 & \text{otherwise.}
\end{cases}
```

The mask is cast to `uint8`, then combined with the ROI mask by pixelwise AND. A lower threshold retains faint changes and more noise; a higher threshold rejects more noise but can lose faint meteors. The image-based estimator takes the minimum of integer `P98`, `mean + 1.5σ`, and `3 × median`, then clamps to [3, 18]. The NPF path instead calculates a metadata-based threshold in [3, 25]. See [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]].

### 3.4 Morphological Noise Reduction

$$
A\circ B=(A\ominus B)\oplus B.
$$

The 3×3 square structuring element removes isolated points and other structures unable to contain the structuring element. It can also erase thin meteor trails or change larger contours. Its size is an implementation choice, not a demonstrated optimum.

### 3.5 Hough Line Transform

Lines can be represented as

$$
\rho=x\cos\theta+y\sin\theta.
$$

The detector applies `HoughLinesP` directly to the binary mask, without a separate Canny edge step. Parameters control vote threshold, minimum segment length, and maximum gap. If the foreground-pixel count is less than `min_line_length`, line-segment detection returns early. The score is

$$
S=\sum_i\sqrt{(x_{2,i}-x_{1,i})^2+(y_{2,i}-y_{1,i})^2}.
$$

This sum includes every returned segment in the ROI. It is not a unique trail length or a meteor probability.

### 3.6 Contour Analysis and Geometric Candidate Selection

`findContours(mask, RETR_EXTERNAL, CHAIN_APPROX_SIMPLE)` extracts outer contours. `contourArea` measures polygon area, not the number of foreground pixels. For each contour with $A>A_{min}$, `minAreaRect` supplies side lengths of the minimum-area enclosing rectangle. Zero-sided rectangles are skipped; otherwise

$$
R=\frac{\max(w,h)}{\max(\min(w,h),1)}.
$$

Candidate logic is

$$
S\ge S_{min}\land\exists c:(A_c>A_{min}\land R_c>R_{min}).
$$

The Hough segment-length score is computed over the entire filtered ROI mask. A frame pair is a candidate when this score meets its threshold and at least one contour passes both area and aspect-ratio tests. The line segments need not belong to that contour. Equality is accepted for Hough segment-length score, but rejected for area and aspect ratio. The default $R_{min}=3.0$ is a filter setting, not a universal boundary between stars and meteors.

### 3.7 Separating Measurement from Candidate Decisions (v1.6.11)

`HoughDetector.analyze(context)` stores the processed mask, Hough segments and their total length, and the area and minimum-area enclosing rectangle of every external contour in `HoughAnalysis`. `HoughAnalysis.evaluate()` applies the area, aspect-ratio, and Hough segment-length score thresholds to those measurements. `detect(context)` calls both stages and returns the existing `DetectionResult`. The `BaseDetector` abstract interface is unchanged.

Changing only decision thresholds reuses measurements. Changing the difference threshold, Hough parameters, ROI, or input preprocessing requires fresh measurements. The strict/inclusive inequalities and image-wide scoring convention are preserved. Normal detection renders debug images for candidates; analysis can also visualize rejected results.

For commands and search limits, see [[Missed-Meteor Analysis and Parameter Tuning|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]].

### 3.8 Buffer Reuse and Contour Evaluation (v1.6.12)

RAW binning writes the floor-divided block sums directly into the `uint16` output. Hough preprocessing reuses buffers for thresholding, ROI masking, and opening, with a conversion to `uint8` when needed. Candidate evaluation computes the accepted contour indices and maximum eligible aspect ratio in one pass. The area and aspect ratio still require strict `>`, and the whole-mask line score uses `>=`. [Hough evaluation](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/detectors/hough_analysis.py)

## 4. Metadata-Informed Parameter Estimation (v1.4+)

### 4.1 NPF Rule Integration

$$
t_{\mathrm{npf}}=(35N+30 p)/f.
$$

The program passes 35 mm-equivalent focal length and physical pixel pitch to this formula. This is the implementation convention; the usual simplified NPF formula uses actual lens focal length with physical pixel pitch. The values can therefore differ for crop and medium format sensors. Treat the output as a heuristic recommendation, not a calibrated exposure limit.

The Hough segment-length score heuristic uses a 3× star-trail proxy followed by a 0.6 multiplier, focal/exposure adjustments, and limits. Meteor angular velocity depends on transverse velocity and range; luminous duration differs from exposure duration. The 3× factor is therefore not a physical velocity model. See [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]].

### 4.2 EXIF Metadata Extraction

![Figure 3. Conditional EXIF extraction](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-32.png)

**Figure 3. Conditional EXIF extraction**

**1 — Missing fields.** Start with `None`; if Pillow is unavailable, return missing fields.

**2 — Thumbnail.** `rawpy.extract_thumb` and Pillow read embedded JPEG EXIF and retain successfully extracted values.

**3 — Conditional direct read.** Open RAW with Pillow only when actual `focal_length` is still missing; otherwise skip this strategy.

**4 — Dimensions.** Read rawpy `raw_width`/`raw_height` only if image dimensions remain missing. Missing ISO/aperture/exposure stay `None`; retained dimensions can be thumbnail-sized. Missing exposure settings are not filled with defaults.

Extraction attempts embedded JPEG EXIF first. It tries direct PIL reading if actual focal length remains missing, then rawpy dimensions if dimensions remain missing. Missing fields stay `None`; the extractor does not invent aperture, ISO, or exposure values. Thumbnail dimensions may differ from the mosaic dimensions. See [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]].

## 5. Sensor Configuration System (v1.5+)

### 5.1 Sensor Type Presets

```bash
uv run detect-meteors --auto-params --sensor-type MFT
```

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

Individual sensor overrides take precedence. Pixel-pitch presets are representative and do not identify a camera model. A supplied preset pitch also takes precedence over pitch computed from width and resolution.

### 5.2 Medium Format Support

The diagonal crop factor is approximately $43.27/d_{\mathrm{sensor}}$. MF44X33 (43.8×32.9 mm) uses 0.79; MF54X40 (53.4×40 mm) uses the stored rounded value 0.64. Diagonal equivalence is only an approximation for horizontal FOV when aspect ratios differ. The NPF implementation uses equivalent focal length; see the convention above.

### 5.3 Fisheye Parameter-Estimate Adjustment

For equisolid projection, $r=2f\sin(\theta/2)$ and the radial angular scale is $dr/d\theta=f\cos(\theta/2)$. Here $`r`$ is a physical image radius and $`\theta`$ is measured in radians. The code approximates $\theta$ as a linear function of normalized radius and applies an reciprocal-cosine trail multiplier. This multiplier describes the code, not a physical proof that edge trails are longer: radial scale actually decreases toward the edge, and tangential scale differs. The option adjusts parameter estimates; it does not rectify the image or calibrate the lens.

With `--fisheye`, the implemented edge focal factor is `cos(π/4) ≈ 0.707`, and the stored trail multiplier is its reciprocal, about 1.414. NPF recommended time increases by that reciprocal. Calling this a validated worst-case correction across the field would be misleading. See [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]].

## 6. Runtime and Memory Efficiency

### 6.1 Parallel Batch Processing

![Figure 4. Parallel work and result ordering](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-46.png)

**Figure 4. Parallel work and result ordering**

**1 — Schedule.** The main process groups adjacent pairs into submitted batches.

**2 — Workers.** Each worker loads both images and detects each pair in its batch.

**3 — Completion.** B can arrive before A. The main process records output/progress, sorts within each batch, then runs the batch hook.

**4 — Final analysis.** Sort this invocation's results across batches and run `on_all_detections_sorted`. Annotations happen after saving.

`ProcessPoolExecutor` processes batches containing adjacent pairs. The current batch function loads both images for each pair. Multiple processes avoid a single Python interpreter’s GIL restriction, but I/O, decoding, transfer, and memory availability affect throughput. No fixed speedup is established.

### 6.2 Memory Usage

Binning reduces subsequent image sizes. Slices use views, the morphological structuring element is reused, and the Hough stage can return early for sparse masks. These do not eliminate allocations: decoding retains a full RAW buffer, differencing and morphology create image-sized arrays, and estimation can aggregate many ROI pixels. Optional automatic batch sizing estimates a suitable batch from available memory.

### 6.3 Computational Complexity

Let N be the full RAW pixel count and n≈N/4 the binned count. Binning, differencing, thresholding, and a fixed-size morphological structuring element require work proportional to their pixel counts. RAW decoding cost depends on format and codec. Hough work depends on foreground points, accumulator resolution, and segment tracing; contour storage depends on boundary complexity. The default path uses O(N) total image-buffer storage, with constants varying by stage. Claims of O(1) morphology space or O(√N) contour space are not supported by this implementation.

## 7. Limitations and Future Directions

### 7.1 Current Limitations

Satellites and aircraft can meet the same geometric tests. Clouds, star movement, changing exposure, and foreground motion can produce false candidates. Opening and thresholding can lose faint or narrow trails. Frame-wide Hough segment-length score is not associated with a specific contour. The optional `aircraft_trail` hook annotates geometric continuity in v1.6.10; it does not reject candidates and cannot safely exclude an entire mixed meteor/aircraft image.

### 7.2 Future Enhancements

Possible work includes labeled-data evaluation, learned classifiers, background-dependent thresholds, registration, and GPU implementations. Recall, precision, and speedup targets need measured datasets and hardware-specific benchmarks. No target accuracy or acceleration factor is established by this implementation.

## 8. Conclusion

The default algorithm shortlists transient, elongated structures using simple image operations. Automatic parameters reduce initial setup while retaining manual control. Understanding differencing, image-wide Hough segment-length scoring, and metadata conventions is necessary to interpret results and extend the system.

## References

### Computer Vision

- [OpenCV Hough transform tutorial](https://docs.opencv.org/4.x/d9/db0/tutorial_hough_lines.html)
- [OpenCV structural analysis and shape descriptors](https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html)
- Suzuki & Abe (1985), “Topological Structural Analysis of Digitized Binary Images by Border Following,” DOI: [10.1016/0734-189X(85)90016-7](https://doi.org/10.1016/0734-189X(85)90016-7)
- Duda & Hart (1972), “Use of the Hough Transformation to Detect Lines and Curves in Pictures,” DOI: [10.1145/361237.361242](https://doi.org/10.1145/361237.361242)
- Haralick, Sternberg & Zhuang (1987), “Image Analysis Using Mathematical Morphology,” DOI: [10.1109/TPAMI.1987.4767941](https://doi.org/10.1109/TPAMI.1987.4767941)

### Astronomical Applications

For application-specific evidence, distinguish algorithm unit tests from labeled-image evaluation. [The aircraft sample validation report](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/aircraft_sample_validation.md) describes a small repository sample; it is not a general accuracy benchmark.

### Astrophotography

- [NPF Rule — Société Astronomique du Havre](https://sahavre.fr/wp/regle-npf-rule/)
- Kannala & Brandt (2006), “A Generic Camera Model and Calibration Method for Conventional, Wide-Angle, and Fish-Eye Lenses,” DOI: [10.1109/TPAMI.2006.153](https://doi.org/10.1109/TPAMI.2006.153)

### Related Documents

- [[System Architecture & Philosophy|System Architecture & Philosophy]]
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]
- [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]
- [[Hook System Architecture|Technical Processing Overview Hook System Architecture]]

- [meteor_core/detectors/hough_default.py](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/detectors/hough_default.py)
- [meteor_core/image_io.py](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/image_io.py)
- [meteor_core/pipeline.py](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/pipeline.py)

## Version History

| Version | Features |
| --- | --- |
| 1.2.x | Temporal differencing and difference-threshold estimation |
| 1.3.x | Area and Hough segment-length score estimation |
| 1.4.x | EXIF and NPF-based heuristics |
| 1.5.0–1.5.3 | Sensor presets, medium format, fisheye estimates |
| 1.5.6–1.5.13 | Plugins, ABCs, registries, diagnostics, i18n |
| 1.6.0–1.6.1 | uv/Ruff, versioned dataclass contracts |
| 1.6.4–1.6.6 | Output lifecycle methods, pipeline configuration and hooks |
| 1.6.7–1.6.8 | Roadmap and supported Python clarification; ty and type fixes |
| 1.6.10 | Sorted hooks and aircraft annotations (1.6.9 skipped) |
| 1.6.11 | Missed-meteor analysis, budget-constrained parameter search, analysis/session export, save-error propagation fix |
| 1.6.12 | Versioned pipeline files, consistent worker plugin selection, detector error recovery, and hook return validation |
| 1.6.13 | Automated distribution builds and post-publication verification, plus NumPy and development tool updates |

---

Last reviewed: 2026-11-16 · Software version: 1.6.13
