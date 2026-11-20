# Preprocessing and Detection Algorithms for Meteor Trails in Consecutive Night-Sky Photographs

**A comparative study with Detect Meteors 2.0.1**

*Technical report · November 20, 2026*

[[日本語|Meteor Detection Algorithm Comparison (日本語)]]

## Abstract

Meteor detection in consecutive night-sky exposures must distinguish frame selection from trail localization. We compared five pipelines on a common adjacent-frame difference. The pipelines used probabilistic Hough, connected-component analysis, a Line Segment Detector (LSD) preceded by either Difference of Gaussians (DoG) or white top-hat filtering, and windowed Radon projection. We subsequently examined how RANSAC refitting, difference polarity, and continuous axis support affected the connected-component pipeline. On 11 bundled pairs, DoG–LSD covered 84.3% of the annotated short trail, compared with 79.4% for the Radon detector and 63.4% for Hough. The final region configuration retained all five annotated trails in the two development sequences. On 75 previously unused pairs from the same night and framing as the bundled sequence, the fixed region configuration selected 4 frames versus 66 for Hough. Hough flagged the frame containing the sole annotated faint, short meteor. Neither method localized its trail. Median end-to-end times on this interval were 43.929 s for Hough and 74.831 s for the region detector. These results quantify review workload and identify failure mechanisms. The small number of annotated meteors and the relationship between the acquisition intervals limit estimates of how the detectors would perform on other nights.

**Keywords** — meteor trails, frame differencing, mathematical morphology, line detection, Radon transform, connected components, RANSAC

## 1. Introduction

A meteor may occupy only a small fraction of a long exposure and appear as a narrow trail whose brightness varies along its length. The same exposure can contain moving stars, aircraft, satellites, clouds, illuminated foreground structures, and sensor defects. Several of these sources leave elongated residuals in consecutive images. The detection problem therefore has two levels. The first is to localize a plausible trail in pixel coordinates. The second is to decide whether the current exposure should be saved for review. The same candidate decision can follow from signals in different parts of the image, so both outcomes must be evaluated.

This report examines three questions. How do spatial filters change the pixels available to a line or region detector? Under what conditions does line refitting recover a trail missed by the initial region model? How much candidate reduction is retained after the settings are fixed and applied to previously unused frames? The study uses raw frames, logged detector outputs, and geometric annotations. It also provides elementary implementations that can be run on a cropped RAW pair without the production pipeline.

## 2. Image formation and preprocessing

### 2.1 Acquisition model and coordinate conventions

Let $I_t(\mathbf x)$ denote the binned RAW sample at pixel $\mathbf x=(x,y)$ in exposure $t$. An additive local model is

```math
I_t(\mathbf x)=B_t(\mathbf x)+M_t(\mathbf x)+U_t(\mathbf x)+\epsilon_t(\mathbf x),
```

where $B_t$ is the slowly varying background, $M_t$ the meteor contribution, $U_t$ other time-varying objects and illumination, and $\epsilon_t$ measurement noise. For a locally shift-invariant point spread function $h$, the meteor signal can be approximated by

```math
M_t(\mathbf x)=\int_{s\in E_t} a(s)\,h\bigl(\mathbf x-\mathbf p(s)\bigr)\,ds.
```

Here $E_t$ is the exposure interval, $\mathbf p(s)$ is the projected path, and $a(s)$ is the instantaneous brightness. A nominally straight path may contain a bright core, a faint tail, and gaps after thresholding. The visually apparent endpoint, the extent of a fitted axis, and the longest interval with continuous pixel support are consequently different quantities.

The RAW loader averages each $2\times2$ block of mosaic samples and truncates the output to an integer. Its output is a single `uint16` plane. Digital numbers (DN) refer to this representation. Pixel coordinates increase to the right and downward and are measured after binning. The experiments use neither spatial registration nor intensity normalization. The $2\times2$ operation reduces the number of samples sent to the detectors by a factor of four. It also changes the apparent width of a trail, and the color-filter mosaic can couple that width and apparent brightness to the trail's position within a bin. A threshold stated in binned pixels therefore depends on the acquisition and processing scale. [[RAW processing and the baseline detector|Technical Processing Overview]].

### 2.2 Adjacent-frame subtraction, polarity, and temporal background estimation

The signed increment, absolute residual, and binary foreground are

```math
S_t=I_t-I_{t-1},\qquad D_t=|S_t|,\qquad
F_t(\mathbf x)=\mathbf 1\{D_t(\mathbf x)>\tau\}\,\mathbf 1\{\mathbf x\in\Omega\},
```

where $\Omega$ is the region of interest. Signed subtraction is performed in a sufficiently wide signed type. A direct unsigned subtraction could turn negative values into large positive values through wraparound or clip them to zero, depending on the operation. OpenCV's `absdiff` is suitable for producing $D_t$ from two unsigned RAW planes.

A source present only in exposure $t$ contributes positively to $S_t$ and negatively to $S_{t+1}$. Both contributions become positive in $D$. A detector that uses only $D$ can therefore flag the exposure after the event as well. Conversely, an evolving background can generate both polarities without a new luminous source. For example, if a stellar image moves by a small displacement $\boldsymbol\delta$, then $B(\mathbf x-\boldsymbol\delta)-B(\mathbf x)\simeq-\boldsymbol\delta^{\mathsf T}\nabla B(\mathbf x)$. Cloud boundaries and foreground edges can likewise produce structured residuals.

Conditioned on a fixed scene and independent equal-variance readout noise in successive frames, the noise variance in $S_t$ is $2\sigma_\epsilon^2$. The shared exposure also induces dependence between adjacent residuals. In the same simplified noise model, $\operatorname{Cov}(\epsilon_t-\epsilon_{t-1},\epsilon_{t+1}-\epsilon_t)=-\sigma_\epsilon^2$. This calculation concerns the signed noise before subsequent processing. It illustrates why adjacent image pairs cannot generally be treated as independent replicates.

A temporal median instead estimates a background from the preceding $m$ exposures,

```math
\widehat B_t(\mathbf x)=\operatorname{median}_{1\le j\le m} I_{t-j}(\mathbf x).
```

At a fixed pixel, fewer than half of the samples can be replaced by arbitrarily large values without forcing the median arbitrarily high. A short-lived meteor can thus leave the estimate largely unaffected. The same longer window makes the estimate slower to follow changing cloud illumination and turns stellar motion or registration error into a structured residual. A spatial median operates on a neighborhood within one exposure. It suppresses impulse-like outliers but can also erase a thin trail occupying a minority of each neighborhood. Neither median-based alternative was benchmarked here. The two-sided image $I_t-\max(I_{t-1},I_{t+1})$ was used for visual annotation. The measured detectors used two adjacent exposures as input. [OpenCV image-filtering reference][ocv-filter].

### 2.3 Difference of Gaussians

For a normalized two-dimensional Gaussian $G_\sigma$, the DoG response in this study is

```math
R_{\mathrm{DoG}}=(G_{\sigma_1}-G_{\sigma_2})*D_t,\qquad
G_\sigma(\mathbf x)=\frac{1}{2\pi\sigma^2}\exp\!\left(-\frac{\|\mathbf x\|^2}{2\sigma^2}\right),
\qquad (\sigma_1,\sigma_2)=(1,3)\ \mathrm{px}.
```

The fine Gaussian preserves more detail than the coarse Gaussian. Subtracting them cancels constant intensity and attenuates slowly changing background. The fine Gaussian also attenuates very high frequencies. Under the angular-frequency Fourier convention, the transfer function is

```math
H(\boldsymbol\omega)=
e^{-\sigma_1^2\|\boldsymbol\omega\|^2/2}
-e^{-\sigma_2^2\|\boldsymbol\omega\|^2/2}.
```

It vanishes at zero frequency and tends to zero at high frequency. The scales determine which widths are emphasized. DoG has no preferred direction, and a compact star residual with an appropriate width can respond strongly. Line geometry is recovered in the subsequent stage.

When $\sigma_2=k\sigma_1$ and $k$ is close to one, the identity $\partial G_\sigma/\partial\sigma=\sigma\nabla^2G_\sigma$ gives $G_\sigma-G_{k\sigma}\simeq-(k-1)\sigma^2\nabla^2G_\sigma$. The experiment used $k=3$ as a band-pass setting. The approximation explains the connection to the scale-normalized Laplacian, while the actual discrete response is the difference of two OpenCV Gaussian blurs. The prototype applies this operation **after** taking the absolute value. Taking an absolute value changes the sign structure of the residual, so filtering the signed image and then taking the absolute value would produce a different input. [Lowe (2004)][lowe], [OpenCV image-filtering reference][ocv-filter].

### 2.4 Morphological opening and white top-hat filtering

For a flat structuring element $K$, grayscale erosion takes a local minimum and dilation takes a local maximum. Their composition defines opening,

```math
(D\ominus K)(\mathbf x)=\min_{\mathbf k\in K}D(\mathbf x+\mathbf k), \qquad
(D\oplus K)(\mathbf x)=\max_{\mathbf k\in K}D(\mathbf x-\mathbf k),\qquad
D\circ K=(D\ominus K)\oplus K.
```

The white top-hat response is $R_{\mathrm{TH}}=D-(D\circ K)$. With the $9\times9$ elliptical element used here, a wide smooth structure can survive the opening, whereas a narrow bright ridge tends to appear in the subtraction. This is a geometric criterion based on the extent of the structuring element. The response depends on width, local shape, and how ridges are attached to their surroundings. Bright points, cloud boundaries, and narrow foreground residuals can survive in the same response image as a meteor trail.

The Hough baseline instead opens the binary foreground with a $3\times3$ square. This operation removes isolated foreground pixels and structures that cannot contain a translated copy of the square. A narrow diagonal or tapering meteor can therefore lose visible endpoint support even when its apparent length exceeds the later Hough length threshold. The two LSD variants instead receive the positive intensity response quantized as $`Q(R)=\lfloor255\,\operatorname{clip}(R,0,70)/70\rfloor`$. In the first bundled pair, the 99.9th percentiles of the DoG and top-hat responses were 27.6 and 66.0 DN. We rounded the larger value up to 70 DN and used it for both filters on all pairs. The fixed cap makes the response-to-code scale consistent across frames and maps all larger responses to the maximum code. Quantization maps responses within each code interval to the same value. [OpenCV morphological filtering reference][ocv-filter].

![Figure 1. Actual RAW crop, signed and absolute residuals, opened Hough input, DoG response, and white top-hat response for the bundled short meteor](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-preprocessing.png)

**Figure 1. Preprocessing for `_C140343.ORF` → `_C140344.ORF`.** All panels show the same binned pixels. Orange and blue encode positive and negative increments in B. Panels C, E, and F use the same 0–70 DN display range, with negative values clipped to zero in E. Panel D shows the binary mask above 9 DN after the $3\times3$ opening.

## 3. Geometric detection and decision rules

### 3.1 Probabilistic Hough transform and contour analysis

A straight line has the normal form $\rho=x\cos\theta+y\sin\theta$. In a basic accumulator, every foreground point casts a vote for the corresponding distance bin at each sampled angle. A discrete version is

```math
A(j,k)=\sum_i\mathbf 1\!\left\{
Q_\rho(x_i\cos\theta_j+y_i\sin\theta_j)=k
\right\}.
```

Points on the same ideal line agree on $\rho$ at its normal angle. This allows separated fragments to reinforce each other. Pixel quantization, the angle grid, and the distance bins can spread votes across neighboring cells. Finer bins improve the nominal parameter resolution, while also increasing sensitivity to perturbations and the cost of dense voting. Because the input is binary, every retained foreground pixel is treated as evidence of the same strength.

The baseline calls `cv2.HoughLinesP` on the opened mask. The parameters are 1 px in distance, $1^\circ$ in angle, 10 votes, a minimum segment length of 15 px, and a maximum gap of 5 px. The implementation computes the image-wide score $`S_{\mathrm H}=\sum_j\|\mathbf b_j-\mathbf a_j\|_2`$ from all returned endpoint pairs. Overlapping detections can both contribute. Independently, an external contour must have area greater than 3 and a nondegenerate minimum-area bounding rectangle with aspect ratio greater than 3. The frame is selected when such a contour exists and $`S_{\mathrm H}\ge30`$. A contour and the segments contributing to the score can lie in different locations. This design explains how a frame containing a faint meteor can enter the candidate set even when the returned segments give the trail zero coverage. [Duda and Hart (1972)][duda], [OpenCV feature-detection reference][ocv-hough].

### 3.2 Line Segment Detector and transverse contrast

LSD uses local image orientation. If $\nabla Q$ is the gradient of its quantized input, a level-line tangent is perpendicular to $\nabla Q$. Along one edge of a straight ridge, nearby pixels tend to have similar tangent directions. The method grows regions from pixels with compatible directions and fits finite rectangular support to such regions. This recovers endpoints in image coordinates, including subpixel coordinates, while requiring enough local orientation coherence to form a region. One bright ridge can yield segments along its two flanks, and a weak or interrupted flank can produce only a partial segment.

In the original *a contrario* framework, an oriented rectangle with $n$ test pixels and $k$ aligned pixels can be assigned an expected number of false alarms of the form

```math
\mathrm{NFA}=N_{\text{tests}}\Pr\{\operatorname{Bin}(n,p_0)\ge k\},
```

where $p_0$ is the angular agreement probability under the null model. The binomial tail expresses how unusual the alignment is under independently and uniformly distributed directions. The null model is a device for validating straight support. In astronomical images with correlated noise and structured foregrounds, its NFA does not represent the probability that a segment is a meteor. The measured prototype used OpenCV's `LSD_REFINE_STD`. The advanced refinement mode that reports NFA was outside this comparison. [Grompone von Gioi et al. (2012)][lsd], [OpenCV feature-detection reference][ocv-hough].

The post-detection measure uses the **original absolute residual**. Along a putative axis, a three-pixel central band $\mathcal C$ follows the segment, and two bands $\mathcal B$ sample the local background at perpendicular offsets of 6–8 px. The score is

```math
C=\operatorname{median}_{\mathbf x\in\mathcal C}D_t(\mathbf x)
-\operatorname{median}_{\mathbf x\in\mathcal B}D_t(\mathbf x).
```

Taking medians reduces the effect of a small number of very bright samples. The two sides help compare the axis with its immediate environment. A displaced edge estimate, contamination of the side bands, or a genuine signal confined to a short part of the segment can lower $C$. A segment was accepted when its length was at least 15 px, its samples stayed inside the ROI, and $C\ge15$ DN. Subpixel endpoints were retained for scoring. The DoG and top-hat variants shared these acceptance rules, so their measured differences can be traced to the input response and the line segments it produced.

### 3.3 Windowed discrete Radon transform

For a scalar image $f$, a Radon projection integrates along the line with normal angle $\theta$ and distance $\rho$,

```math
\mathcal R f(\theta,\rho)=\int_{\mathbb R}
 f(\rho\cos\theta-s\sin\theta,\ \rho\sin\theta+s\cos\theta)\,ds.
```

In a discrete rotate-and-sum implementation, a line becomes approximately horizontal at the appropriate rotation. The row sum is then large where the aligned signal crosses that row. Whereas Hough accumulates votes from thresholded point locations, this prototype sums nonnegative response weights. Distributed positive residuals can reinforce one another even when they would be weak as separate binary detections. A bright interfering feature can also dominate the sum. For a line template of $m$ equal weights over independent noise with variance $\sigma^2$, the variance of the sum is $m\sigma^2$. Comparing sums over different effective support lengths can thus favor longer integrations. The measured implementation uses local projections and a later contrast check. A PSF-broadened matched filter under a specified noise model is a related astronomical approach. [Kak and Slaney (1988)][kak], [Nir et al. (2018)][nir].

The implementation subtracts 6 DN from DoG and clips to 0–70 DN. It ranks $256\times256$ tiles by summed response, keeps up to eight, and pads each by 32 px to mitigate tile-boundary truncation. Each window is rotated through $0^\circ$ to $178^\circ$ in $2^\circ$ steps. The code sums adjacent rows in groups of three to reduce sensitivity to pixelization and keeps up to six local peaks per window. A peak specifies an offset and orientation. To recover finite endpoints, the implementation identifies columns in the three-row band with response at least 6 DN, bridges gaps of up to three columns, keeps the two longest support intervals, and applies the inverse rotation. These intervals then receive the same length, ROI, and contrast checks as LSD.

The search is bounded by 720 projections and 96 proposed segments per pair. In the bundled experiment the expanded windows covered 13.9–14.8% of the image area after overlap was removed. Window selection is consequential. A faint meteor in a low-energy tile never enters the projection stage, while a trail crossing two selected windows may be reconstructed as multiple segments. Coverage is therefore measured from the union of the compatible intervals, irrespective of how many windows produced them.

### 3.4 Connected components and orthogonal line fitting

The region detector forms 8-connected components from $D_t>9$. Eight-connectivity preserves chains of diagonal pixels that four-connectivity could split. It can also join a trail to a nearby residual through a corner contact. The measured pipeline retains components with at least 24 pixels and an axis-aligned bounding-box diagonal of at least 15 px for further measurement. These criteria discard very small components before any fitted geometry is available.

Let $\mathbf p_1,\ldots,\mathbf p_N$ be the pixel centers in a component and $\bar{\mathbf p}$ their centroid. The orthogonal least-squares axis through the centroid with unit direction $\mathbf u$ minimizes the squared perpendicular distances. With $\Sigma=N^{-1}\sum_i(\mathbf p_i-\bar{\mathbf p})(\mathbf p_i-\bar{\mathbf p})^{\mathsf T}$, the loss per pixel is

```math
\frac1N\sum_i\|(I-\mathbf u\mathbf u^{\mathsf T})(\mathbf p_i-\bar{\mathbf p})\|^2
=\operatorname{tr}(\Sigma)-\mathbf u^{\mathsf T}\Sigma\mathbf u.
```

The minimizer is the eigenvector associated with the largest eigenvalue of $\Sigma$. The implementation obtains the line with `cv2.fitLine` and `DIST_L2`. It projects the component onto the fitted direction and its normal to obtain spans $L$ and $W$, computes $r=L/\max(W,1)$, and measures the transverse contrast over supported locations. The ordinary decision requires $L\ge15$ px, $r\ge3$, and $C\ge15$ DN. A far-off-axis group of pixels can increase $W$ or rotate the fit. This is the main reason to consider a robust line refit rather than changing the meaning of the component shape criteria. [OpenCV structural analysis reference][ocv-shape].

### 3.5 Bounded RANSAC refitting and uninterrupted support

RANSAC draws distinct pixel pairs from a rejected component. Each pair defines an axis. The detector counts support within 2 px and breaks equal-inlier ties using the smaller sum of perpendicular inlier distances. Hypotheses use at most 1,024 sampled points and up to 64 trials. The winning hypothesis is checked against the full component. Its support is refitted by orthogonal least squares, and the set of pixels within 2 px of the refined axis is evaluated again. The refined support must contain at least 24 pixels and at least 20% of the component.

If $m$ of $N$ available points belong to the desired structure, one draw of two distinct points gives two inliers with probability $m(m-1)/(N(N-1))$. Given a fixed pool, the probability of drawing at least one such pair in $T$ independent trials is

```math
1-\left(1-\frac{m(m-1)}{N(N-1)}\right)^T.
```

For large $N$ this is approximately $1-(1-w^2)^T$, where $w=m/N$. The expression describes drawing a useful sample. A competing structure can still win, and sampling cannot recover pixels outside the original component. [Fischler and Bolles (1981)][ransac].

The prototype applies RANSAC to a limited number of rejected components. Area alone favors widespread foreground changes. The final priority combines area $A$, ordinary-fit contrast $C$, and ordinary-fit aspect ratio $r$,

```math
q=\log(1+A/24)\,\operatorname{clip}(C/15,0,1)\,\min(r/3,1).
```

The logarithm compresses the range of area values, and the other factors saturate at the respective ordinary thresholds. An undefined contrast receives zero contrast weight. The 64 highest-priority eligible components are considered. This budget makes ranking a source of misses before any RANSAC hypothesis is generated.

The full fitted extent $L$ is the distance between extreme projections of the inliers. A large $L$ can result from two separated groups with little support between them. To measure continuity, pixels within 1.5 px of the axis are projected and rounded into one-pixel longitudinal bins. The detector splits the occupied bins at gaps and measures the longest contiguous support interval $\ell_{\max}$. The final configuration uses a refitted-axis contrast threshold of 9 DN and $\ell_{\max}\ge45$ px. The ordinary fit continues to use its own 15 DN contrast threshold. The restriction applies to refits, where isolated portions of a broader component can otherwise form a long but sparsely supported axis.

### 3.6 Sign-based gating and the scope of object classification

For the set $P$ of distinct in-ROI pixels sampled along accepted support intervals, the signed fractions are

```math
p_+=\frac{1}{|P|}\sum_{\mathbf x\in P}\mathbf 1\{S_t(\mathbf x)>0\},\qquad
p_-=\frac{1}{|P|}\sum_{\mathbf x\in P}\mathbf 1\{S_t(\mathbf x)<0\}.
```

Zero-valued samples remain in the denominator. The historical experiments first rejected axes with $p_-\ge0.75$ to target disappearance residuals. A later experiment required $p_+\ge0.75$ to exclude mixed-sign axes as well. The final configuration retains both checks. On the same nonempty sample set, the positive requirement implies $p_-\le0.25$. This gate is applied after the geometric and contrast checks to both ordinary and refitted axes. It favors appearance in the current exposure, including appearances caused by non-meteor phenomena.

Aircraft and satellites can yield sequences of consistent segments across exposures. Aircraft lighting may also produce repeated bright points along a track. Clouds and moving foreground boundaries can produce broad or deformed residuals. Cross-frame persistence, periodicity, and transverse intensity profiles are therefore possible classification features. A convolutional neural network could instead learn features from residual patches or stacks and estimate class scores. Evaluation of such a classifier would require reliable class labels and splits by observing night, since nearby frames can share nearly identical backgrounds. No classifier was trained or tested in these experiments. [LeCun et al. (1998)][cnn].

### 3.7 Computational workload

A dense Hough accumulator scans $F$ foreground points at $K$ trial angles, with $O(FK)$ voting operations for the elementary form. A rotate-and-sum Radon implementation has approximately $O(KN)$ work for windows totaling $N$ pixels per angle. OpenCV's probabilistic Hough routine and the windowed Radon prototype change the amount of work actually performed. Connected components require scanning the foreground mask and measuring the resulting components. Consequently the number and size distribution of components influence the geometry and profile cost. RANSAC adds trials proportional to the number of attempted regions and sampled points. Wall time also depends on I/O, copies, and report serialization. These distinctions matter when interpreting the detector-only and end-to-end timings in Section 5.

## 4. Materials and methods

### 4.1 RAW sequences and reference annotations

| Sequence | RAW frames | Adjacent pairs | Reference annotations |
| --- | --- | ---: | --- |
| A. Bundled 2024GEMINI_AIRCRAFT | `_C140335.ORF`–`_C140346.ORF` | 11 | Two owner-confirmed meteors. Every frame also contains an aircraft trail. |
| B. 2021GEMINI | `_C150295.ORF`–`_C150330.ORF` | 35 | Three visually annotated meteors, including a faint trail and a faint short trail. |
| C. Later 2024GEMINI interval | `_C140452.ORF`–`_C140527.ORF` | 75 | One visually annotated faint, short meteor. Its annotated length is 99.8 px and its absolute-difference profile contrast is 5 DN. |

A is distributed with the program. B and C require the original local RAW collections. The sequences have no overlapping frames. C was recorded later on the same night and with the same framing as A, after a 23 s acquisition gap. It was reserved for comparison after the region settings had been selected using A and B. It therefore tests a previously unused interval under related observing conditions. The reference centerlines and tolerances were fixed from visual inspection before the respective detector comparisons. Disappearance of an annotated trail on the next pair was attributed to the original event.

### 4.2 Execution protocol

All primary comparisons used the same binned RAW loader, adjacent-frame ordering, full-frame ROI, disabled hooks, and disabled debug image saving. Detector plug-ins were selected through the normal CLI entry points. The `pair_report` output plug-in recorded successful pairs, including rejected candidates, and retained the available geometric evidence. Separate integration trials verified that a hook could attach annotations without changing pair decisions, that two spawn workers reproduced the serial decisions and geometry for the tested cases, and that a run could resume from existing progress. These checks concern pipeline behavior on the tested input. [[Plug-in System Architecture|Technical Processing Overview Plugin System Architecture]].

Timing used one worker and three runs per setting on macOS arm64 with Python 3.14.10, OpenCV 5.0.0, and NumPy 2.5.5. A detector time is the sum over the pairs in one run. End-to-end time includes RAW reading, copies of candidate files, and report and progress output. Tables report the median of the three totals. Repeated runs on the same RAW frames primarily assess timing variability and deterministic output.

### 4.3 Candidate and trajectory metrics

An image is a candidate when the detector's frame flag $Y_i$ is one. For geometry, a detected segment is retained for comparison if its orientation differs from the reference by at most $15^\circ$. The portion inside the annotated corridor is projected onto the reference axis. If $\mathcal U$ is the union of these projected intervals and $L^\ast$ is the reference-axis length, coverage is

```math
c=\frac{|\mathcal U\cap[0,L^\ast]|}{L^\ast}.
```

Taking a union prevents multiple overlapping segments from inflating coverage. Hough geometry comes from the returned segments. LSD and Radon coverage uses accepted subpixel segments, and region coverage uses accepted axis-support intervals. A trajectory match requires both $Y_i=1$ and $c\ge0.50$. The report distinguishes the number of candidate images, the number of annotated meteor images among the candidates, and the number of matched meteor trajectories.

## 5. Results

### 5.1 Initial comparison on the bundled sequence

| Detector | Candidates / 11 | Trajectory matches / 2 | Long-trail coverage | Short-trail coverage | Detector time / CLI time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Probabilistic Hough | 11 | 2 | 94.8% | 63.4% | 0.087 / 6.93 s |
| Initial connected-component detector | 3 | 1 | 100.0% | 0.0% | 4.22 / 11.13 s |
| DoG–LSD | 11 | 2 | 99.9% | 84.3% | 1.43 / 8.32 s |
| White top-hat–LSD | 11 | 2 | 78.3% | 51.1% | 3.81 / 10.92 s |
| Windowed Radon | 11 | 2 | 99.8% | 79.4% | 1.31 / 8.28 s |

The Hough and two LSD configurations and the windowed Radon detector selected the same 11 frames. The DoG–LSD and Radon variants nevertheless localized more of the short trail than Hough. The white top-hat configuration passed the 50% coverage criterion with 51.1%. These measurements characterize the same annotated event on the same RAW pair. The initial region method reduced the candidate set to three images. Its measured short-trail component had an ordinary-fit aspect ratio of 1.85 and a contrast of 10 DN, so the fitted axis was rejected. Figure 2 shows where that rejected axis lay relative to the reference corridor.

![Figure 2. Logged detections for the same short meteor, with the annotated corridor, accepted trajectories, and the rejected initial region axis](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-short-trail-detectors.png)

**Figure 2. Detector output on `_C140344.ORF`.** All panels use the same absolute-difference crop. Yellow lines delimit the reference corridor. Cyan denotes Hough segments or accepted geometry from the other methods. Pale magenta denotes the initial region's rejected fit. The percentage is coverage by the geometry counted for each method. The lower-right panel uses the later 64-region, 9 DN, 75% polarity, and 45 px refit settings.

### 5.2 Region refinements on the development sequences

In the bundled short-meteor case the relevant component contained 474 pixels and ranked 86th by area. An area-ranked budget of 64 therefore excluded it from refitting. An area-ranked budget of 128 recovered the trail, as did the three-term ranking with a budget of 64, under which the component ranked third. There were 183 inlier pixels. The refit increased the aspect ratio to 14.39 and the profile contrast to 26 DN, yielding 100% coverage. This example distinguishes two failure points. A trajectory may fail the initial shape test, or its component may rank too low to receive a robust refit.

At 15 DN, three-term ranking with a budget of 64 produced seven bundled candidates. Raising the refit contrast threshold to 20 DN reduced that count to five. Rejecting predominantly negative axes reduced it to three, and requiring at least 75% positive samples reduced it to two. The negative gate targeted the two disappearance residuals illustrated in Figure 3. Their supported axes contained 99.6% and 89.1% negative samples, respectively.

![Figure 3. Signed difference at the appearance and disappearance of the long and short bundled meteors](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-appearance-disappearance.png)

**Figure 3. Appearance and disappearance in consecutive differences.** The top row shows the long meteor in `_C140338.ORF` and its disappearance in the next pair. The bottom row shows `_C140344.ORF` and its disappearance. Orange and blue indicate positive and negative differences. Both images in each row use the same display range.

Applying a 20 DN refit threshold to B retained only the bright meteor. The experimental implementation was subsequently changed so that the refit contrast threshold could be applied independently of the ordinary 15 DN threshold. With the revised behavior, 11 DN retained the short faint meteor as well, and 9 DN retained the other faint meteor. The following rows use the three-term ranking with at most 64 refits and the same two polarity settings.

| Refit criterion | B candidates / 35 | B matches / 3 | A candidates / 11 | A matches / 2 |
| --- | ---: | ---: | ---: | ---: |
| 20 DN | 27 | 1 | 2 | 2 |
| 11 DN | 30 | 2 | 6 | 2 |
| 9 DN | 31 | 3 | 9 | 2 |
| 9 DN and at least 40 px of uninterrupted support | 15 | 3 | 3 | 2 |
| 9 DN and at least 45 px of uninterrupted support | 14 | 3 | 2 | 2 |

At 9 DN, the two bundled frames with meteor disappearance residuals again became candidates. Their negative meteor axes still failed the polarity gate. The frames were selected by three different axes near trees, with longest continuous intervals of 25.0–35.0 px. A 40 px threshold removed those axes. Two refits in `_C140336.ORF` remained, supported over 42.15 and 40.30 px, and were rejected when the threshold was raised to 45 px. In B the same change removed `_C150315.ORF`, whose refitted axis had 43.01 px of continuous support. Coverage of the five annotated development meteors was unchanged between 40 and 45 px.

![Figure 4. Paired RAW crops and two tree-edge refits that passed 40 px of continuous support and failed at 45 px](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140336-refits.png)

**Figure 4. The two refits that selected `_C140336.ORF` at a 40 px threshold.** The first three columns show the neighboring RAW crops. The final column shows the signed residual and the supported axis. The two refits produced contrasts of 12 and 14 DN and positive-sample fractions of 77.0% and 89.1%, respectively.

### 5.3 Fixed final configuration

The final region configuration used the three-term ranking, at most 64 refits, a refit contrast threshold of 9 DN, the positive and negative settings of 75%, and a minimum longest continuous refit interval of 45 px. For A and B, the comparison joins the archived Hough and final region reports on identical frame pairs. The timing measurements for these two sequences came from different runs of the development experiments. C used an alternating head-to-head comparison.

| Sequence | Candidates, Hough → region | Annotated meteor images among candidates | Trajectory matches | Detector time, Hough → region | CLI time, Hough → region |
| --- | ---: | ---: | ---: | ---: | ---: |
| A. Development | 11 → 2 / 11 | 2 → 2 / 2 | 2 → 2 / 2 | 0.087 → 4.495 s | 6.93 → 11.220 s |
| B. Development | 31 → 14 / 35 | 3 → 3 / 3 | 1 → 3 / 3 | 0.318 → 1.926 s | 18.879 → 20.518 s |
| C. Unused during threshold selection | 66 → 4 / 75 | 1 → 0 / 1 | 0 → 0 / 1 | 0.688 → 31.437 s | 43.929 → 74.831 s |

In C, the end-to-end ranges over three repeats were 43.497–44.406 s for Hough and 74.399–75.981 s for the region detector. The median difference was 30.902 s. The candidate sets and returned geometry were identical across the three repeats within each method. Differences in serialization and candidate copying are included in the CLI times along with the detector work.

The only annotated meteor in C occurred in `_C140521.ORF`, Figure 5. Hough selected the frame and returned 504 segments. Their combined reference coverage was 0%. The region detector rejected the frame. An expanded diagnostic report showed a component ranked sixth for refitting. Its refitted axis covered 48.6% of the annotated trail before acceptance, but its local contrast was 6 DN and its longest supported interval was 44.0 px. Both metrics fell below the fixed requirements, and the geometry was rejected before polarity was considered.

![Figure 5. Seven consecutive RAW crops and temporal-difference images used to annotate the short 2024 meteor](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-raw-review.png)

**Figure 5. Temporal review for the later 2024 interval.** The top row shows the same location in seven RAW frames. The bottom row shows the difference from the maximum of the neighboring crops, using one neighbor at each endpoint. The diagonal streak in the central frame supplied the reference annotation.

![Figure 6. Full RAW, all 504 Hough segments, annotated trail detail, and rejected RANSAC support for C140521](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-detector-evidence.png)

**Figure 6. Diagnostic evidence for `_C140521.ORF`.** Yellow indicates the zoomed region or annotated corridor. Cyan identifies returned Hough segments in the overview and rejected RANSAC support in the enlargement. The RANSAC panel shows a diagnostic re-evaluation with an expanded reporting limit. The 6 DN and 44.0 px values come from the measured refit. Display contrast and smoothing make the residual easier to inspect.

## 6. Statistical analysis

### 6.1 Paired candidate decisions

The two detectors make a binary decision for every pair. Let $b$ be the number selected only by Hough, $c$ the number selected only by the region detector, and $n$ the number of shared input pairs. The reduction in candidate rate is $(b-c)/n$. The table uses aligned logs from the two methods.

| Sequence | Both candidates | Hough only | Region only | Neither | Candidate-rate reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 2 | 9 | 0 | 0 | 81.8 percentage points |
| B | 13 | 18 | 1 | 3 | 48.6 percentage points |
| C | 4 | 62 | 0 | 9 | 82.7 percentage points |

The paired table gives the workload change and the extent to which the methods disagree. It also reveals that the smaller region candidate set in B included one image absent from the Hough set. Candidate sets are not generally nested. Under the bundled owner-confirmed labels, meteor images accounted for 2 of 11 Hough candidates and 2 of 2 final region candidates. Similar precision estimates are unavailable for B and C because their annotations cover the verified trails and do not exhaustively classify all candidate images.

A conventional paired test based on independent pairs would discard temporal dependence. Here adjacent pairs share a RAW exposure and can share moving foregrounds or aircraft tracks. For an exploratory description of within-interval variability in C, we used circular block resampling of $d_i=Y_{i,\mathrm H}-Y_{i,\mathrm R}$. Each resample concatenates contiguous blocks started at uniformly sampled indices, wraps at the end of the sequence, and truncates the result to $n$ observations. We used 20,000 draws per block length with seed 0 and report the 2.5th and 97.5th percentiles of the bootstrap mean. [Politis and Romano (1991)][blocks].

| Block length | 95% percentile range of the candidate-rate reduction in C |
| ---: | ---: |
| 4 pairs | 72.0–92.0 percentage points |
| 8 pairs | 72.0–92.0 percentage points |
| 12 pairs | 72.0–93.3 percentage points |

These ranges describe resampled versions of this interval. They rely on contiguous blocks representing its local dependence and on an approximate stationarity assumption. Their scope is within-interval variation.

### 6.2 Trajectory matches and uncertainty

On C the two detectors each matched 0 of 1 annotated meteors. Even under a simple independent Bernoulli model, the two-sided 95% Clopper–Pearson interval for 0 of 1 is 0–97.5%. The analogous formal intervals are 15.8–100% for 2 of 2 and 29.2–100% for 3 of 3. Those latter counts come from development sequences used for threshold selection. These intervals illustrate the limited precision of such small positive samples. Population sensitivity requires an independent validation sample. A general performance study would require exhaustive or prospectively specified labels across observing nights, including non-meteor tracks and faint positives. [Clopper and Pearson (1934)][cp].

## 7. Discussion

The bundled comparison separates trial-stage evidence from final localization. DoG–LSD and Radon integrated or linked a greater extent of the short trail than Hough, while all three selected the same frames in that sequence. Component fitting reduced the review set but was sensitive to background pixels attached to the trail. RANSAC addressed the resulting geometry failure when the component entered the finite refitting budget. The ranking improvement made that entry more likely for the short bundled meteor. Once low-contrast refits were allowed, polarity and continuous support became important for distinguishing genuine short lines from disappearance residuals and fragmented foreground edges.

The later interval exposed a different failure mode. A locally plausible refit remained below both contrast and continuous support constraints. Its 6 DN contrast indicates that accepting a 44 px interval alone would have been insufficient under the fixed configuration. Conversely, Hough retained the exposure on evidence elsewhere in the frame. The large reduction in candidate workload in C therefore comes with a missed annotated meteor exposure. The apparent trade-off depends on how review cost, detector runtime, and the ability to recover faint trails are valued. A hybrid selection rule or adaptive thresholds would require additional evaluation with predeclared settings.

The measured detector-only timings favored Hough in these runs. The region pipeline evaluates geometric and intensity properties of many connected components and may attempt RANSAC within its budget. This provides better evidence for diagnosing individual axes, while increasing the work done per pair. Runtime comparisons across implementations should separate component counts, search configuration, report output, and file I/O. The time results here apply to the specific software and input sequences measured.

## 8. Conclusion

The experiments demonstrate that preprocessing, candidate selection, and trajectory localization can change independently. In the bundled sequence, DoG–LSD and windowed Radon gave substantial coverage of the short trail. The final region procedure reduced candidate counts and preserved the five development annotations by combining robust refitting, polarity, and uninterrupted support. On a later interval with unused frames, it reduced the number of candidates from 66 to 4 and discarded the frame containing a verified faint short meteor. Any assessment of wider applicability needs both review workload and localized trajectory metrics, measured on independent and more fully labeled acquisitions.

## Appendix A. Elementary implementations

The following Python blocks can be executed in order. They take same-shaped two-dimensional `uint16` images after 2×2 RAW binning. OpenCV supplies the standard image operators, while direct loops expose the profile sampling, voting procedure for the region refit, and full-window Radon projection. Section 5 reports timings for the experiment plug-ins.

### A.1 Residuals and preprocessing

Promoting the inputs before signed subtraction keeps disappearance pixels negative. The absolute image can be formed directly by OpenCV. The temporal median example takes a list of preceding exposures and illustrates a possible background estimate. The comparison used the adjacent-frame residual throughout.

```python
import cv2
import numpy as np


def preprocess(current, previous):
    signed = current.astype(np.int32) - previous.astype(np.int32)
    absolute = cv2.absdiff(current, previous)
    image = absolute.astype(np.float32)
    dog = cv2.GaussianBlur(image, (0, 0), 1.0) - cv2.GaussianBlur(image, (0, 0), 3.0)
    ellipse = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    top_hat = cv2.morphologyEx(absolute, cv2.MORPH_TOPHAT, ellipse)
    return signed, absolute, dog, top_hat


def median_background(current, older_frames):
    background = np.median(np.stack(older_frames), axis=0)
    return current.astype(np.float32) - background


def to_lsd_input(response):
    return (np.clip(response, 0, 70) * (255.0 / 70.0)).astype(np.uint8)
```

### A.2 Hough and LSD with local contrast

The Hough example exposes the independence of the frame-wide line score and the contour requirement. The LSD wrapper samples the original difference along the returned segment and on both sides. The examples assume a full-frame ROI. For a smaller ROI, control the validity of the axis and background samples explicitly.

```python
def hough_candidate(absolute):
    mask = (absolute > 9).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    found = cv2.HoughLinesP(mask, 1, np.pi / 180, 10, minLineLength=15, maxLineGap=5)
    lines = np.empty((0, 4)) if found is None else found.reshape(-1, 4)
    score = np.linalg.norm(lines[:, 2:] - lines[:, :2], axis=1).sum()
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        width, height = sorted(cv2.minAreaRect(contour)[1])
        if cv2.contourArea(contour) > 3 and width > 0 and height / max(width, 1) > 3:
            return bool(score >= 30), lines
    return False, lines


def band_values(image, points, normal, offsets):
    height, width = image.shape
    values = []
    for offset in offsets:
        for point in points:
            x, y = np.rint(point + offset * normal).astype(int)
            if 0 <= x < width and 0 <= y < height:
                values.append(image[y, x])
    return values


def profile_contrast(image, points, direction):
    dx, dy = direction
    normal = np.array([-dy, dx])
    center = band_values(image, points, normal, (-1, 0, 1))
    sides = band_values(image, points, normal, (-8, -7, -6, 6, 7, 8))
    if not center or not sides:
        return -np.inf
    return float(np.median(center) - np.median(sides))


def lsd_segments(response, absolute):
    found, _, _, _ = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(
        to_lsd_input(response)
    )
    if found is None:
        return []
    accepted = []
    for x0, y0, x1, y1 in found.reshape(-1, 4):
        a, b = np.array([x0, y0]), np.array([x1, y1])
        length = np.linalg.norm(b - a)
        if length < 15:
            continue
        points = np.linspace(a, b, int(np.ceil(length)) + 1)
        if profile_contrast(absolute, points, (b - a) / length) >= 15:
            accepted.append((a, b))
    return accepted
```

### A.3 Radon projection by rotation and summation

This implementation rotates the entire input on a padded square at each angle and retains the strongest positive peak. It then searches the three-row band for finite support, allows gaps of up to three samples, and maps the selected endpoints back to the original coordinates. Use a small crop when exploring the mechanics. The measured algorithm uses selected windows, keeps multiple local peaks, and applies the subsequent contrast gate.

```python
def radon_segment(dog):
    signal = np.clip(dog.astype(np.float32) - 6, 0, 70)
    height, width = signal.shape
    side = int(np.ceil(np.hypot(height, width)))
    center = np.array([(width - 1) / 2, (height - 1) / 2])
    peak = 0.0
    for angle in range(0, 180, 2):
        matrix = cv2.getRotationMatrix2D(tuple(center), angle, 1.0)
        matrix[:, 2] += (side - 1) / 2 - center
        rotated = cv2.warpAffine(signal, matrix, (side, side))
        sums = np.pad(rotated.sum(axis=1), 1)
        projection = sums[:-2] + sums[1:-1] + sums[2:]
        row = int(projection.argmax())
        if projection[row] > peak:
            peak = projection[row]
            best = matrix, rotated, row
    if peak == 0:
        return None
    matrix, rotated, row = best
    band = rotated[max(0, row - 1) : row + 2]
    support = np.flatnonzero(band.max(axis=0) >= 6)
    if support.size == 0:
        return None
    groups = np.split(support, np.flatnonzero(np.diff(support) > 4) + 1)
    run = max(groups, key=lambda group: group[-1] - group[0])
    if run[-1] - run[0] < 15:
        return None
    inverse = cv2.invertAffineTransform(matrix)
    return np.array([[run[0], row, 1], [run[-1], row, 1]]) @ inverse.T
```

### A.4 Connected components, RANSAC refitting, and polarity

The component loop visits every measurable component. RANSAC has access to its full point set, and the reference code uses a fixed seed. Longitudinal positions exactly halfway between bins are rounded toward the higher bin in this example. The production plug-in saves ordinary accepted fits first and applies the 64-component budget and priority score only to rejected components. The final sign gate operates on both types of production axis.

```python
def components(absolute):
    mask = (absolute > 9).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    for label in range(1, count):
        _, _, width, height, area = stats[label]
        if area >= 24 and np.hypot(int(width) - 1, int(height) - 1) >= 15:
            y, x = np.where(labels == label)
            yield np.column_stack((x, y)).astype(np.float32)


def perpendicular_distance(points, origin, direction):
    dx, dy = direction
    return np.abs((points - origin) @ np.array([-dy, dx]))


def fit_axis(points):
    vx, vy, x, y = cv2.fitLine(points, cv2.DIST_L2, 0, 0.01, 0.01).ravel()
    return np.array([x, y]), np.array([vx, vy])


def ransac_refit(points, rng, trials=64):
    if len(points) < 24:
        return None
    best = np.zeros(len(points), dtype=bool)
    best_key = (0, -np.inf)
    for _ in range(trials):
        i, j = rng.choice(len(points), 2, replace=False)
        vector = points[j] - points[i]
        direction = vector / np.linalg.norm(vector)
        distances = perpendicular_distance(points, points[i], direction)
        inliers = distances <= 2
        key = (int(inliers.sum()), -float(distances[inliers].sum()))
        if key > best_key:
            best, best_key = inliers, key
    if best.sum() < 24 or best.mean() < 0.2:
        return None
    origin, direction = fit_axis(points[best])
    refined = perpendicular_distance(points, origin, direction) <= 2
    if refined.sum() < 24 or refined.mean() < 0.2:
        return None
    return origin, direction, points[refined]


def measure_refit(absolute, signed, refit):
    origin, direction, points = refit
    along = (points - origin) @ direction
    across = (points - origin) @ np.array([-direction[1], direction[0]])
    bins = np.unique(np.floor(along[np.abs(across) <= 1.5] + 0.5).astype(int))
    if bins.size == 0:
        return False, []
    spans = []
    for run in np.split(bins, np.flatnonzero(np.diff(bins) > 1) + 1):
        lo = max(along.min(), run[0] - 0.5)
        hi = min(along.max(), run[-1] + 0.5)
        if hi > lo:
            spans.append((origin + lo * direction, origin + hi * direction))
    if not spans:
        return False, []
    longest = max(np.linalg.norm(b - a) for a, b in spans)
    contrast = profile_contrast(absolute, origin + bins[:, None] * direction, direction)
    height, width = signed.shape
    coordinates = set()
    for a, b in spans:
        for x, y in np.rint(np.linspace(a, b, int(np.ceil(np.linalg.norm(b - a))) + 1)).astype(int):
            if 0 <= x < width and 0 <= y < height:
                coordinates.add((x, y))
    if not coordinates:
        return False, spans
    values = np.array([signed[y, x] for x, y in coordinates])
    aspect = np.ptp(along) / max(1, np.ptp(across))
    accepted = (
        np.ptp(along) >= 15 and aspect >= 3 and contrast >= 9 and longest >= 45
        and np.mean(values < 0) < 0.75 and np.mean(values > 0) >= 0.75
    )
    return bool(accepted), spans


def all_refits(current, previous):
    signed, absolute, _, _ = preprocess(current, previous)
    rng = np.random.default_rng(0)
    detections = []
    for points in components(absolute):
        refit = ransac_refit(points, rng)
        if refit is not None:
            accepted, support = measure_refit(absolute, signed, refit)
            if accepted:
                detections.extend(support)
    return detections
```

### A.5 Running the examples on the bundled RAW pair

Run this block from the main repository root after executing A.1–A.4. It loads the bundled short-meteor pair and uses the same crop as Figure 1. In the test environment, Hough flagged the crop, DoG and white top-hat each yielded one accepted LSD segment, Radon returned a segment, and the elementary refit yielded one accepted support interval. Cropping changes the image boundary and the structures available to the detector. Figures 1–2 and the benchmark tables use the full-frame experimental pipeline and its logs.

```python
from meteor_core.image_io import load_and_bin_raw_fast

raw_dir = "rawfiles/2024GEMINI_AIRCRAFT"
crop = np.s_[160:280, 1510:1610]
previous = load_and_bin_raw_fast(f"{raw_dir}/_C140343.ORF")[crop]
current = load_and_bin_raw_fast(f"{raw_dir}/_C140344.ORF")[crop]
signed, absolute, dog, top_hat = preprocess(current, previous)

print("Hough candidate", hough_candidate(absolute)[0])
print("DoG and top-hat LSD", len(lsd_segments(dog, absolute)),
      len(lsd_segments(top_hat, absolute)))
print("Radon peak yielded a segment", radon_segment(dog) is not None)
print("Accepted refit spans", len(all_refits(current, previous)))
```

## Appendix B. Reproduction of the comparisons and figures

The experiment record is stored in the main repository at commit `817c831` on `feature/2_0_1`. It provides the RAW ranges and hashes, the exact plug-in settings, and the command-line procedure. The detector modules and annotations are in `experiments/region_comparison`. Reproducing B and C requires the original local RAW sequences.

```bash
git show 817c831:docs/detector_comparison_2.0.1_ja.md
```

Figures 1–3 can be regenerated from sequence A and the original pair reports with `scripts/render_meteor_algorithm_figures.py` in the Wiki checkout. Supply the six JSON Lines files in the order Hough, initial region, DoG–LSD, white top-hat–LSD, windowed Radon, and final region. In the example, `region-final` is the report directory produced using RANSAC ranking with 64 regions, 9 DN refit contrast, both 75% polarity settings, and 45 px of uninterrupted support. Figures 4–6 are archived from the investigation. Figures 5–6 can also be regenerated using `render_2024_gemini_late.py` in the main repository.

```bash
wiki_dir=../detect_meteors.wiki
PYTHONPATH="$PWD:$PWD/experiments/region_comparison" .venv/bin/python \
  "$wiki_dir/scripts/render_meteor_algorithm_figures.py" \
  rawfiles/2024GEMINI_AIRCRAFT experiments/region_comparison/meteor_labels.json \
  "$run_root/figures" \
  "$run_root/hough/pairs.jsonl" "$run_root/region/pairs.jsonl" \
  "$run_root/lsd_dog/pairs.jsonl" "$run_root/lsd_tophat/pairs.jsonl" \
  "$run_root/radon/pairs.jsonl" "$run_root/region-final/pairs.jsonl"
```

The code below reconstructs the paired table and circular-block percentile ranges from the JSON Lines files. It checks both current-frame and previous-frame indices before comparing decisions. For C, lengths 4, 8, and 12 reproduce Section 6.1 when the original reports are supplied.

```python
import json
from pathlib import Path


def compare_candidates(hough_path, region_path):
    reports = []
    for path in (hough_path, region_path):
        rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
        reports.append(sorted(rows, key=lambda row: row["frame_index"]))
    hough, region = reports
    keys = ("frame_index", "prev_frame_index", "current")
    if [tuple(r[k] for k in keys) for r in hough] != [tuple(r[k] for k in keys) for r in region]:
        raise ValueError("Pair order or input frame differs")
    a = np.array([r["is_candidate"] for r in hough], dtype=bool)
    b = np.array([r["is_candidate"] for r in region], dtype=bool)
    table = [(a & b).sum(), (a & ~b).sum(), (~a & b).sum(), (~a & ~b).sum()]
    return tuple(int(value) for value in table), a.astype(int) - b.astype(int)


def block_interval(delta, block_size, draws=20_000):
    n = len(delta)
    blocks = (n + block_size - 1) // block_size
    rng = np.random.default_rng(0)
    starts = rng.integers(n, size=(draws, blocks))
    indices = (starts[:, :, None] + np.arange(block_size)) % n
    samples = delta[indices.reshape(draws, -1)[:, :n]]
    return np.quantile(samples.mean(axis=1), [0.025, 0.975])
```

## References

1. Duda, R. O., and Hart, P. E. (1972). Use of the Hough transformation to detect lines and curves in pictures. *Communications of the ACM*, 15(1), 11–15. [Authors' technical report][duda].
2. Lowe, D. G. (2004). Distinctive image features from scale-invariant keypoints. *International Journal of Computer Vision*, 60, 91–110. [Article][lowe].
3. Grompone von Gioi, R., Jakubowicz, J., Morel, J.-M., and Randall, G. (2012). LSD: A line segment detector. *Image Processing On Line*, 2, 35–55. [Article and implementation][lsd].
4. Kak, A. C., and Slaney, M. (1988). *Principles of Computerized Tomographic Imaging*. IEEE Press. [SIAM reprint][kak].
5. Nir, G., Zackay, B., and Ofek, E. O. (2018). Optimal and efficient streak detection in astronomical images. *The Astronomical Journal*, 156, 229. [Article][nir].
6. Fischler, M. A., and Bolles, R. C. (1981). Random sample consensus: A paradigm for model fitting with applications to image analysis and automated cartography. *Communications of the ACM*, 24(6), 381–395. [Article][ransac].
7. LeCun, Y., Bottou, L., Bengio, Y., and Haffner, P. (1998). Gradient-based learning applied to document recognition. *Proceedings of the IEEE*, 86(11), 2278–2324. [Article][cnn].
8. Clopper, C. J., and Pearson, E. S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26(4), 404–413. [Article][cp].
9. Politis, D. N., and Romano, J. P. (1991). *A circular block-resampling procedure for stationary data*. Stanford University Technical Report EFS NSF 370. [Technical report][blocks].
10. OpenCV. [Image Filtering][ocv-filter], [Feature Detection][ocv-hough], and [Structural Analysis and Shape Descriptors][ocv-shape].

[duda]: https://comp-eng.binus.ac.id/files/2012/04/R.O.-Duda-Use-of-the-hough-transformation-to-detect-lines-and-curves-in-pictures1.pdf
[lowe]: https://doi.org/10.1023/B:VISI.0000029664.99615.94
[lsd]: https://doi.org/10.5201/ipol.2012.gjmr-lsd
[kak]: https://epubs.siam.org/doi/10.1137/1.9780898719277
[nir]: https://doi.org/10.3847/1538-3881/aaddff
[ransac]: https://www.sri.com/publication/artificial-intelligence-pubs/random-sample-consensus-a-paradigm-for-model-fitting-with-applications-to-image-analysis-and-automated-cartography-2/
[cnn]: https://bottou.org/papers/lecun-98h
[cp]: https://doi.org/10.1093/biomet/26.4.404
[blocks]: https://statistics.stanford.edu/technical-reports/circular-block-resampling-procedure-stationary-data
[ocv-filter]: https://docs.opencv.org/4.x/d4/d86/group__imgproc__filter.html
[ocv-hough]: https://docs.opencv.org/4.x/dd/d1a/group__imgproc__feature.html
[ocv-shape]: https://docs.opencv.org/4.x/d3/dc0/group__imgproc__shape.html
