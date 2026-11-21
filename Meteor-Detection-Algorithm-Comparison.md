# Preprocessing and Detection Algorithms for Meteor Trails in Consecutive Night-Sky Photographs

**A comparative study with Detect Meteors 2.0.1**

*Technical report · November 20, 2026*

[[日本語|Meteor Detection Algorithm Comparison (日本語)]]

The [[follow-up evaluation with complete visual exposure labels|Meteor Detection Evaluation with Reviewed Labels]] reports precision and recall, a common segment verifier, temporal-median backgrounds, and synthetic trail recovery. The original measurements remain below for comparison.

## Abstract

We evaluated five pipelines for detecting meteor trails in consecutive RAW night-sky photographs. All used adjacent-frame differencing. The pipelines comprised probabilistic Hough line detection, connected-component analysis, two variants of the Line Segment Detector (LSD) preceded by difference-of-Gaussians or white top-hat filtering, and the windowed Radon transform. We then evaluated RANSAC line refitting, difference polarity, and the length of contiguous pixel support as refinements to the connected-component detector. In the 11 bundled pairs, difference-of-Gaussians filtering followed by LSD covered 84.3% of the annotated short trail. The windowed Radon and Hough detectors covered 79.4% and 63.4%, respectively. The final connected-component detector matched all five annotated trails in the two development sequences. On 75 unused pairs acquired later on the same night with the same framing as the bundled sequence, it selected 4 frames for review, compared with 66 for the Hough baseline. The Hough baseline selected the frame containing the sole annotated meteor in this interval, but neither method recovered its trail. The median end-to-end processing times were 43.929 s for the Hough baseline and 74.831 s for the connected-component detector. The reduction in the number of frames selected for review was specific to the observed sequences. The small number of annotated trails and the related acquisition conditions limit conclusions about detection performance on other nights.

**Keywords** — meteor trails, frame differencing, mathematical morphology, line detection, Radon transform, connected components, RANSAC

## 1. Introduction

A meteor can appear as a narrow trail with a varying signal along its length. Aircraft, satellites, and moving foreground structures can also produce elongated residuals after frame differencing. We therefore evaluate two outcomes. The first is whether a detector selects the current frame for review. The second is whether its output localizes an annotated trail. A frame containing a meteor can be selected on the strength of a residual elsewhere in the image. We use the project’s [[technical terminology and notation|Technical Terminology]] for measured quantities and candidate decisions.

We first compare how the five pipelines respond to the same frame differences. We then examine when RANSAC refitting recovers a trail rejected by the initial connected-component detector. Finally, we compare the fixed region configuration with the Hough baseline on frames unused during threshold selection. The analysis uses detector logs and visual annotations. Appendix A gives elementary implementations for a cropped RAW pair.

## 2. Image formation and preprocessing

### 2.1 Acquisition model and coordinate conventions

Let $I_t(\mathbf x)$ denote the pixel value at $\mathbf x=(x,y)$ in the analysis image for frame $t$. We use the following local additive model.

```math
I_t(\mathbf x)=B_t(\mathbf x)+M_t(\mathbf x)+U_t(\mathbf x)+\epsilon_t(\mathbf x),
```

where $B_t$ is the slowly varying background, $M_t$ the meteor contribution, $U_t$ other time-varying objects and illumination, and $\epsilon_t$ measurement noise. For a locally shift-invariant point spread function $h$, the meteor signal can be approximated by

```math
M_t(\mathbf x)=\int_{s\in E_t} a(s)\,h\bigl(\mathbf x-\mathbf p(s)\bigr)\,ds.
```

Here $E_t$ is the exposure interval, $\mathbf p(s)$ is the projected position of the meteor at time $s$, and $a(s)$ is its instantaneous contribution before convolution with the point spread function. Faint portions of an otherwise continuous trail may fall below the detection threshold. We therefore distinguish the apparent trail length, the span of the fitted axis, and the length of its longest contiguous interval of pixel support.

The RAW loader averages each $2\times2$ block of mosaic samples and truncates the average to form a single-channel `uint16` analysis image. We report its pixel values and their differences in digital numbers (DN). Coordinates refer to the binned analysis image, with $x$ increasing to the right and $y$ increasing downward. We applied neither image registration nor pixel-value normalization. Block averaging reduces the number of samples by a factor of four and changes the apparent trail width. The response also depends on where the trail falls within the color-filter mosaic. Length thresholds in binned pixels therefore depend on the acquisition and processing scale. [[RAW processing and the baseline detector|Technical Processing Overview]].

### 2.2 Adjacent-frame subtraction, polarity, and temporal background estimation

For each pair, we compute the signed frame difference $\Delta_t$, its magnitude $D_t$, and a foreground indicator $F_t$ for a threshold $\tau$.

```math
\Delta_t=I_t-I_{t-1},\qquad D_t=|\Delta_t|,\qquad
F_t(\mathbf x)=\mathbf 1\{D_t(\mathbf x)>\tau\}\,\mathbf 1\{\mathbf x\in\Omega\},
```

Here $\Omega$ is the region of interest (ROI). Foreground and background are encoded as 255 and 0, respectively, in the baseline’s `uint8` binary mask. Signed subtraction requires an integer type that can represent the full range of differences. OpenCV’s `absdiff` also yields the absolute difference directly from two unsigned analysis images.

A source present only in frame $t$ contributes positively to $\Delta_t$ and negatively to $\Delta_{t+1}$. Both contributions become positive in $D_t$ and $D_{t+1}$, so absolute frame differencing can generate a candidate immediately after the meteor frame. Motion of an existing source also produces signed residuals. For example, a small stellar displacement $\boldsymbol\delta$ gives the first-order residual $B(\mathbf x-\boldsymbol\delta)-B(\mathbf x)\simeq-\boldsymbol\delta^{\mathsf T}\nabla B(\mathbf x)$. Changing cloud boundaries and foreground edges can produce structured residuals as well.

For a fixed scene with independent, zero-mean additive noise of variance $\sigma_\epsilon^2$ per frame, the signed difference has noise variance $2\sigma_\epsilon^2$. Consecutive differences share one frame. Their noise covariance in this model is $`\mathrm{Cov}(\epsilon_t-\epsilon_{t-1},\epsilon_{t+1}-\epsilon_t)=-\sigma_\epsilon^2`$. This dependence is present before taking absolute values, thresholding, or fitting lines, and motivates the treatment of consecutive pairs in Section 6.

A temporal median instead estimates a background from the preceding $m$ exposures,

```math
\widehat B_t(\mathbf x)=\mathrm{median}_{1\le j\le m}\,I_{t-j}(\mathbf x).
```

A transient that affects fewer than half the samples in a temporal window has limited influence on the median at that pixel. A longer window can lag behind changes in cloud illumination or stellar position. A spatial median suppresses isolated outliers within one frame, but may erase a trail that occupies only a small fraction of the filter neighborhood. Neither method was included in the detector comparisons. During visual annotation we used the two-sided residual $I_t-\max(I_{t-1},I_{t+1})$, taking the maximum separately at each pixel. The detectors used only the current and preceding frames. [OpenCV image-filtering reference][ocv-filter].

### 2.3 Difference of Gaussians

For a normalized two-dimensional Gaussian $G_\sigma$, the DoG response in this study is

```math
R_{\mathrm{DoG}}=(G_{\sigma_1}-G_{\sigma_2})*D_t,\qquad
G_\sigma(\mathbf x)=\frac{1}{2\pi\sigma^2}\exp\!\left(-\frac{\|\mathbf x\|^2}{2\sigma^2}\right),
\qquad (\sigma_1,\sigma_2)=(1,3)\ \mathrm{px}.
```

The fine Gaussian preserves more detail than the coarse Gaussian. Subtracting the smoothed images cancels constant pixel-value offsets and attenuates slowly varying background. The fine Gaussian also attenuates very high frequencies. Under the angular-frequency Fourier convention, the transfer function is

```math
H(\boldsymbol\omega)=
e^{-\sigma_1^2\|\boldsymbol\omega\|^2/2}
-e^{-\sigma_2^2\|\boldsymbol\omega\|^2/2}.
```

Here $\boldsymbol\omega$ is the angular spatial-frequency vector. The response vanishes at zero frequency and tends to zero as $`\|\boldsymbol\omega\|`$ increases. The scales determine which widths are emphasized. DoG has no preferred direction, and a compact star residual with an appropriate width can respond strongly. Line geometry is recovered in the subsequent stage.

When $\sigma_2=k\sigma_1$ and $k$ is close to one, the identity $\partial G_\sigma/\partial\sigma=\sigma\nabla^2G_\sigma$ gives the first-order approximation $`G_\sigma-G_{k\sigma}\simeq-(k-1)\sigma^2\nabla^2G_\sigma`$. This relates DoG to the scale-normalized Laplacian. We used $k=3$ and computed the difference of two discrete Gaussian smoothings of $D_t$. The approximation explains the relation between the operators. Filtering took place after the absolute difference was formed. [Lowe (2004)][lowe], [OpenCV image-filtering reference][ocv-filter].

### 2.4 Morphological opening and white top-hat filtering

For a flat structuring element $K$, grayscale erosion takes a local minimum and dilation takes a local maximum. Their composition defines opening,

```math
(D\ominus K)(\mathbf x)=\min_{\mathbf k\in K}D(\mathbf x+\mathbf k), \qquad
(D\oplus K)(\mathbf x)=\max_{\mathbf k\in K}D(\mathbf x-\mathbf k),\qquad
D\circ K=(D\ominus K)\oplus K.
```

White top-hat filtering subtracts the opening from the input, giving $R_{\mathrm{TH}}=D-(D\circ K)$. A narrow ridge that cannot contain the $9\times9$ elliptical structuring element contributes to the residual. Wider smooth structures are more likely to survive the opening. The response depends on the width and local geometry of each feature. Bright points, cloud boundaries, and sharp foreground edges can also produce a strong response.

The Hough baseline applies a $3\times3$ square opening to the binary mask. A narrow diagonal or tapering trail can lose foreground pixels near its ends before the minimum segment length is applied. Both LSD variants take an 8-bit image $`Q(R)=\lfloor255\,\mathrm{clip}(R,0,70)/70\rfloor`$, where clipping constrains the response to $[0,70]$ DN. The 99.9th percentiles in the first bundled pair were 27.6 DN for DoG and 66.0 DN for the top-hat filter. We rounded the larger value up to 70 DN and used that cap for both filters on every pair. The cap preserves a common DN-to-code scale across frames and maps all responses of at least 70 DN to the highest code. [OpenCV morphological filtering reference][ocv-filter].

![Figure 1. Actual RAW crop, signed and absolute residuals, opened Hough input, DoG response, and white top-hat response for the bundled short meteor](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/bundled-preprocessing.png)

**Figure 1. Preprocessing for `_C140343.ORF` → `_C140344.ORF`.** All panels show the same binned pixels. Orange and blue encode positive and negative increments in B. Panels C, E, and F use the same 0–70 DN display range, with negative values clipped to zero in E. Panel D shows the binary mask above 9 DN after the $3\times3$ opening.

## 3. Geometric detection and decision rules

### 3.1 Probabilistic Hough transform and contour analysis

A straight line has the normal form $\rho=x\cos\theta+y\sin\theta$, where $\theta$ is its normal angle and $\rho$ is its signed distance from the origin. In the elementary Hough transform, each foreground pixel votes for a distance bin at each angle. Let $Q_\rho$ map a distance to its bin index. For angle index $j$ and distance bin $k$, the vote count is

```math
V(j,k)=\sum_i\mathbf 1\!\left\{
Q_\rho(x_i\cos\theta_j+y_i\sin\theta_j)=k
\right\}.
```

Points on the same ideal line agree on $\rho$ at its normal angle. This allows separated fragments to reinforce each other. Pixel quantization, the angle grid, and the distance bins can spread votes across neighboring cells. Finer bins improve the nominal parameter resolution, while also increasing sensitivity to perturbations and the cost of dense voting. Because the input is binary, every retained foreground pixel is treated as evidence of the same strength.

The baseline calls `cv2.HoughLinesP` on the opened mask, with a distance resolution of 1 px, an angular resolution of $1^\circ$, a vote threshold of 10, a minimum segment length of 15 px, and a maximum linking gap of 5 px. The Hough segment-length score $S$ is the sum of Euclidean lengths $`S=\sum_j\|\mathbf b_j-\mathbf a_j\|_2`$ of all returned segments with endpoints $\mathbf a_j$ and $\mathbf b_j$. Overlapping segments contribute separately. [Matas et al. (2000)][ppht], [OpenCV feature-detection reference][ocv-hough].

We measure the contour area $A_c$ in px² and the aspect ratio $R_c$ of the minimum-area enclosing rectangle for each external contour. The aspect ratio divides the longer side by the shorter side, floored at 1 px, and requires both sides to be nonzero. The current frame is selected when $S\ge30$ px and at least one contour satisfies both $A_c>3$ px² and $R_c>3$. The score is computed over the ROI, so the qualifying contour need not coincide with segments that contribute to the score. [Duda and Hart (1972)][duda], [OpenCV structural analysis reference][ocv-shape].

### 3.2 Line Segment Detector and transverse contrast

LSD estimates the local tangent to a level line as the direction perpendicular to the gradient $\nabla Q$. It groups nearby pixels whose tangent directions agree within a tolerance and fits a rectangle to each line-support region. The fitted rectangle gives a finite segment with subpixel endpoints. A straight ridge can yield one segment on each flank, and a weak or interrupted flank may yield only a fragment.

In the original *a contrario* framework, an oriented rectangle with $n$ test pixels and $k$ aligned pixels can be assigned an expected number of false alarms of the form

```math
\mathrm{NFA}=N_{\text{tests}}\Pr\{\mathrm{Bin}(n,p_0)\ge k\},
```

Here $N_{\text{tests}}$ accounts for the number of tested configurations, and $p_0$ is the probability of angular agreement under the null model of independent, uniformly distributed directions. The binomial tail gives the probability of at least $k$ aligned pixels in a tested rectangle. NFA quantifies the alignment under this model. The experiment used OpenCV’s standard refinement mode, `LSD_REFINE_STD`. The advanced mode `LSD_REFINE_ADV`, which computes NFA, was outside the comparison. [Grompone von Gioi et al. (2012)][lsd], [OpenCV feature-detection reference][ocv-hough].

The post-detection measure uses the **original absolute residual**. Along a putative axis, a three-pixel central band $\mathcal C$ follows the segment, and two bands $\mathcal B$ sample the local background at perpendicular offsets of 6–8 px. The score is

```math
C=\mathrm{median}_{\mathbf x\in\mathcal C}\,D_t(\mathbf x)
-\mathrm{median}_{\mathbf x\in\mathcal B}\,D_t(\mathbf x).
```

The medians reduce the influence of isolated high pixel values. A segment displaced from the ridge, contamination of the side bands, or a signal confined to a short part of the segment can lower $C$. Both LSD pipelines used the same acceptance criteria. Each accepted segment had a length of at least 15 px, all axis samples within the ROI, and $C\ge15$ DN. We retained subpixel endpoints for coverage evaluation.

### 3.3 Windowed discrete Radon transform

For a scalar image $f$, a Radon projection integrates along the line with normal angle $\theta$ and distance $\rho$,

```math
\mathcal R f(\theta,\rho)=\int_{\mathbb R}
 f(\rho\cos\theta-s\sin\theta,\ \rho\sin\theta+s\cos\theta)\,ds.
```

The discrete implementation uses affine rotation and row sums to approximate the line integral. A ridge contributes strongly when the rotation aligns it with the horizontal axis. The Hough accumulator counts foreground pixels. The Radon prototype sums nonnegative filter responses, allowing a series of weak responses to accumulate. A bright foreground residual can also dominate a row sum. For $m$ independent noise samples of variance $\sigma^2$, the variance of their sum is $m\sigma^2$. Unnormalized projection sums can thus depend on both signal strength and effective support length. The prototype evaluates local windows and applies a separate contrast criterion to the resulting segments. For a related matched-filter approach in astronomical images, see [Nir et al. (2018)][nir]. [Kak and Slaney (1988)][kak].

We subtract 6 DN from the DoG response and clip the result to 0–70 DN. We rank the $256\times256$ tile cores by summed response, retain up to eight, and add 32 px of context on each side within the image bounds. Each expanded window is rotated from $0^\circ$ through $178^\circ$ in $2^\circ$ steps. The projection combines sums from three adjacent rows. We retain up to six local maxima in angle–offset space per window. In the three-row band about each maximum, a column contributes support when its largest response is at least 6 DN. The algorithm bridges gaps of up to three columns, keeps up to two of the longest intervals, and maps their endpoints back using the inverse affine transform. The same length, ROI, and contrast criteria as for LSD then apply.

The search grid has at most 720 angle–window combinations and returns at most 96 proposed segments per image pair. The expanded windows covered 13.9–14.8% of the bundled images after accounting for overlap. A faint trail outside the selected windows is excluded from the search. A trail that crosses several windows may yield several segments. Section 4.3 defines coverage using the union of the projected intervals.

### 3.4 Connected components and orthogonal line fitting

The connected-component detector labels the mask $D_t>9$ DN with 8-connectivity. This preserves diagonal chains of foreground pixels, but can merge a trail with a residual at a corner contact. The detector measures components with at least 24 pixels and an axis-aligned bounding-box diagonal of at least 15 px.

Let $\mathbf p_1,\ldots,\mathbf p_N$ be the pixel centers in a component, $\bar{\mathbf p}$ their centroid, and $I$ the $2\times2$ identity matrix. For the line through the centroid with unit direction $\mathbf u$, define the centered second-moment matrix $`\Sigma=N^{-1}\sum_i(\mathbf p_i-\bar{\mathbf p})(\mathbf p_i-\bar{\mathbf p})^{\mathsf T}`$. The mean squared orthogonal distance to the line is

```math
\frac1N\sum_i\|(I-\mathbf u\mathbf u^{\mathsf T})(\mathbf p_i-\bar{\mathbf p})\|^2
=\mathrm{tr}(\Sigma)-\mathbf u^{\mathsf T}\Sigma\mathbf u.
```

The unit vector that minimizes this loss is a principal eigenvector of $\Sigma$. We fit the line with `cv2.fitLine` using `DIST_L2`. The spans of the component projected onto the fitted direction and its normal are $L$ and $W$, respectively. The component aspect ratio is $r=L/\max(W,1)$, with lengths measured in pixels. The initial fit is accepted when $L\ge15$ px, $r\ge3$, and $C\ge15$ DN. A group of off-axis pixels can increase $W$ or rotate the fitted line, motivating a robust refit of rejected components. [OpenCV structural analysis reference][ocv-shape].

### 3.5 Bounded RANSAC refitting and uninterrupted support

Random sample consensus (RANSAC) draws two distinct pixels from a rejected component to define each line hypothesis. Pixels within 2 px of the line count as inliers. We maximize the inlier count, breaking ties by favoring the smaller sum of perpendicular inlier distances. Each component has a fixed pool of at most 1,024 sampled pixels and up to 64 trials. We recompute inliers for the winning hypothesis using all pixels in the component, refit by orthogonal least squares, and recompute inliers about the refined line. We require at least 24 inliers and an inlier fraction of at least 20%.

If $m$ of the $N$ pixels in the fixed sampling pool belong to the target structure, one draw of two distinct pixels gives two inliers with probability $m(m-1)/(N(N-1))$, for $N\ge2$. The probability of obtaining at least one such pair in $T$ independent trials is

```math
1-\left(1-\frac{m(m-1)}{N(N-1)}\right)^T.
```

For large $N$ this probability approaches $1-(1-w^2)^T$, where $w=m/N$. The expression concerns sampling a pair from the target structure. A different structure can still achieve a higher inlier count. Refitting is restricted to pixels within the original component. [Fischler and Bolles (1981)][ransac].

The detector ranks rejected components before drawing hypotheses. The ranking combines the component area $A$ in pixels with the initial-fit contrast $C$ and aspect ratio $r$.

```math
q=\log(1+A/24)\,\mathrm{clip}(C/15,0,1)\,\min(r/3,1).
```

The logarithm compresses the range of component sizes. The contrast and aspect-ratio weights saturate at the thresholds for the initial fit. An undefined contrast gives zero contrast weight. We attempt a refit on at most 64 components, breaking equal priority scores by descending area. A trail in a lower-ranked component cannot be recovered by this stage.

The fitted span $L$ is the distance between the extreme inlier projections. Two separated clusters can give a large span with little support between them. We project pixels within 1.5 px of the fitted line onto its axis and round their positions to one-pixel bins. Consecutive occupied bins define intervals of pixel support, clipped to the fitted span. Let $\ell_{\max}$ be the length of the longest such interval. The final refit requires $C\ge9$ DN and $\ell_{\max}\ge45$ px in addition to the length and aspect-ratio criteria. The initial fit continues to use its 15 DN contrast threshold and has no minimum contiguous interval.

### 3.6 Sign-based gating and the scope of object classification

For the nonempty set $P$ of distinct in-ROI pixels sampled along the support intervals of a geometrically accepted axis, define the positive and negative fractions as follows.

```math
p_+=\frac{1}{|P|}\sum_{\mathbf x\in P}\mathbf 1\{\Delta_t(\mathbf x)>0\},\qquad
p_-=\frac{1}{|P|}\sum_{\mathbf x\in P}\mathbf 1\{\Delta_t(\mathbf x)<0\}.
```

The denominator includes zero-valued samples. To suppress disappearance residuals, the first sign-based configuration rejected axes with $p_-\ge0.75$. The final configuration retains that condition and also requires $p_+\ge0.75$, which implies $p_-\le0.25$ for a nonempty sample set. These conditions follow the geometric and contrast checks for both initial and refitted axes. Their role is to favor structures that appear in the current frame. New residuals also arise from clouds and moving foreground objects.

Aircraft and satellites can yield sequences of consistent segments across exposures. Aircraft lighting may also produce repeated bright points along a track. Clouds and moving foreground boundaries can produce broad or deformed residuals. Cross-frame persistence, periodicity, and cross-trail pixel-value profiles are therefore possible classification features. A convolutional neural network could instead learn features from residual patches or stacks and estimate class scores. Evaluation of such a classifier would require reliable class labels and splits by observing night, since nearby frames can share nearly identical backgrounds. No classifier was trained or tested in these experiments. [LeCun et al. (1998)][cnn].

### 3.7 Computational workload

A dense Hough accumulator scans $F$ foreground points at $K$ trial angles, with $O(FK)$ voting operations for the elementary form. A rotate-and-sum Radon implementation has approximately $O(KN)$ work for windows totaling $N$ pixels per angle. OpenCV's probabilistic Hough routine and the windowed Radon prototype change the amount of work actually performed. Connected components require scanning the foreground mask and measuring the resulting components. Consequently the number and size distribution of components influence the geometry and profile cost. RANSAC adds trials proportional to the number of attempted regions and sampled points. Wall time also depends on I/O, copies, and report serialization. These distinctions matter when interpreting the detector-only and end-to-end timings in Section 5.

## 4. Materials and methods

### 4.1 RAW sequences and reference annotations

| Sequence | RAW frames | Adjacent pairs | Reference annotations |
| --- | --- | ---: | --- |
| A. [2024GEMINI_AIRCRAFT](https://github.com/shin3tky/detect_meteors_assets/tree/4825b9256adc68452f9ce1efa47548742e921bff/rawfiles/2024GEMINI_AIRCRAFT) | `_C140335.ORF`–`_C140346.ORF` | 11 | Two owner-confirmed meteors. Every frame also contains an aircraft trail. |
| B. [2021GEMINI](https://github.com/shin3tky/detect_meteors_assets/tree/4825b9256adc68452f9ce1efa47548742e921bff/rawfiles/2021GEMINI) | `_C150295.ORF`–`_C150330.ORF` | 35 | Three visually annotated meteors, including a faint trail and a faint short trail. |
| C. [Later 2024GEMINI interval](https://github.com/shin3tky/detect_meteors_assets/tree/4825b9256adc68452f9ce1efa47548742e921bff/rawfiles/2024GEMINI) | `_C140452.ORF`–`_C140527.ORF` | 75 | One visually annotated faint, short meteor. Its annotated length is 99.8 px and its absolute-difference profile contrast is 5 DN. |

The three RAW sequences are available through Git LFS in `detect_meteors_assets`. In the original experiment, sequence A was called the bundled sequence. No frames overlap across sequences. C starts after a 23 s gap within the original 2024 acquisition and shares A’s observing night and framing. It was evaluated after the region settings had been selected on A and B. The Hough baseline used the settings from `config_examples/aircraft_trail_sample.yaml`, which had been estimated on A. Accordingly, the comparison on A describes performance on a development sequence for both methods.

We set the reference centerlines and corridor widths by visual inspection before the corresponding detector comparisons. A disappearance residual in the frame following a meteor was attributed to the same event. The original comparisons used axis annotations for B and C. The subsequent exposure-level review established meteor presence or absence for every RAW exposure, including confirmation of the faint trail in `_C140521.ORF`. See Section 6.4 for the updated evaluation.

### 4.2 Execution protocol

All primary comparisons used the same RAW loader and input order, a full-frame ROI, and no pipeline hooks or debug image saving. We selected detectors using the CLI and used the `pair_report` output plugin to record candidate decisions, available line or axis geometry, and processing times for each pair. Separate integration trials compared decisions and geometry from serial processing and two worker processes started with `spawn`. They also checked annotation transfer through a hook and resumption after interruption. [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]].

We timed each configuration three times with one worker on macOS arm64, using Python 3.14.10, OpenCV 5.0.0, and NumPy 2.5.5. The detector time is the sum over all pairs in a run. CLI elapsed time also includes RAW reading, candidate file copying, and report and progress output. We report the median of the three totals for each time measure. The repeats use identical frames and assess timing variability and repeatability.

### 4.3 Candidate decisions and trail coverage

Let $Y_i$ indicate whether the detector selects the current frame of pair $i$. For trail coverage, we accept a segment for comparison if its orientation differs from the reference centerline by at most $15^\circ$, regardless of endpoint order. We clip it to the annotated corridor and project it onto the centerline. Let $\mathcal U$ be the union of the projections and $L^\ast$ the reference centerline length. The fraction of the reference length covered is

```math
c=\frac{|\mathcal U\cap[0,L^\ast]|}{L^\ast}.
```

The measure in the numerator is interval length. Taking the union counts overlapping segments once. We use the returned Hough segments, accepted subpixel segments for LSD and Radon, and accepted axis-support intervals for the connected-component detector. A trail match requires both $Y_i=1$ and $c\ge0.50$. We report the total number of candidate frames, the number of annotated meteor frames among those candidates, and the number of trail matches separately.

A meteor and its following-pair residual can yield two matches from a single event. Section 6.3 reports both the number of events matched in the appearance pair and the number matched in either the appearance or following pair. We use the same reference axis and corridor for the two pairs and count at most one match per event. The appearance-frame outcome remains the measure of whether the detector selected the original meteor exposure.

## 5. Results

### 5.1 Initial comparison on the bundled sequence

| Detector | Candidates / 11 | Trail matches / 2 | Long-trail coverage | Short-trail coverage | Detector time / CLI time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Probabilistic Hough | 11 | 2 | 94.8% | 63.4% | 0.087 / 6.93 s |
| Initial connected-component detector | 3 | 1 | 100.0% | 0.0% | 4.22 / 11.13 s |
| DoG–LSD | 11 | 2 | 99.9% | 84.3% | 1.43 / 8.32 s |
| White top-hat–LSD | 11 | 2 | 78.3% | 51.1% | 3.81 / 10.92 s |
| Windowed Radon | 11 | 2 | 99.8% | 79.4% | 1.31 / 8.28 s |

The Hough, DoG–LSD, white top-hat–LSD, and windowed Radon configurations selected the same 11 frames. DoG–LSD and windowed Radon covered more of the short trail than the Hough baseline. The white top-hat–LSD result, at 51.1%, was just above the 50% match threshold. The initial connected-component detector selected three frames. Its fit to the component containing the short trail gave an aspect ratio of 1.85 and a contrast of 10 DN, both below the acceptance thresholds. Figure 2 shows this rejected axis relative to the annotated corridor.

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

The final connected-component detector used the three-term ranking, at most 64 refits per pair, a 9 DN contrast threshold for refits, the polarity conditions in Section 3.6, and a minimum contiguous support length of 45 px for refits. For A and B, we aligned archived Hough and region logs by frame pair. Their runtimes are descriptive values from separate development trials. The differences within those rows do not come from a controlled, alternating-order comparison. For C, we alternated the order in which the detectors were run.

| Sequence | Candidates, Hough → region | Annotated meteor images among candidates | Trail matches | Detector time, Hough → region | CLI time, Hough → region | Timing protocol |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A. Development | 11 → 2 / 11 | 2 → 2 / 2 | 2 → 2 / 2 | 0.087 → 4.495 s | 6.93 → 11.220 s | Medians from separate development trials |
| B. Development | 31 → 14 / 35 | 3 → 3 / 3 | 1 → 3 / 3 | 0.318 → 1.926 s | 18.879 → 20.518 s | Medians from separate development trials |
| C. Unused during threshold selection | 66 → 4 / 75 | 1 → 0 / 1 | 0 → 0 / 1 | 0.688 → 31.437 s | 43.929 → 74.831 s | Same experiment with alternating order, median of three runs per method |

Across three runs on C, CLI elapsed times ranged from 43.497 to 44.406 s for the Hough baseline and from 74.399 to 75.981 s for the connected-component detector. The difference between the two medians was 30.902 s. Within each method, all three runs returned the same decisions and geometry.

The sole annotated meteor in C appeared in `_C140521.ORF` (Figure 5). The Hough baseline selected that frame, but its 504 returned segments covered 0% of the annotated trail. The connected-component detector rejected the frame. With an expanded diagnostic reporting limit, the component ranked sixth for refitting produced an axis that covered 48.6% of the annotated trail before the acceptance checks. Its contrast was 6 DN, and its longest contiguous support interval was 44.0 px. Both were below their respective thresholds. The axis was rejected before the polarity checks.

![Figure 5. Seven consecutive RAW crops and temporal-difference images used to annotate the short 2024 meteor](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-raw-review.png)

**Figure 5. Temporal review for the later 2024 interval.** The top row shows the same location in seven RAW frames. The bottom row shows the difference from the maximum of the neighboring crops, using one neighbor at each endpoint. The diagonal streak in the central frame supplied the reference annotation.

![Figure 6. Full RAW, all 504 Hough segments, annotated trail detail, and rejected RANSAC support for C140521](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/meteor-algorithm-comparison/c140521-detector-evidence.png)

**Figure 6. Diagnostic evidence for `_C140521.ORF`.** Yellow indicates the zoomed region or annotated corridor. Cyan identifies returned Hough segments in the overview and rejected RANSAC support in the enlargement. The RANSAC panel shows a diagnostic re-evaluation with an expanded reporting limit. The 6 DN and 44.0 px values come from the measured refit. Display contrast and smoothing make the residual easier to inspect.

## 6. Statistical analysis

### 6.1 Paired candidate decisions

We cross-tabulated the paired candidate decisions. Let $b_H$ be the number selected only by the Hough baseline, $b_R$ the number selected only by the connected-component detector, and $n$ the number of shared frame pairs. The reduction in candidate rate is $(b_H-b_R)/n$.

| Sequence | Both candidates | Hough only | Region only | Neither | Candidate-rate reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 2 | 9 | 0 | 0 | 81.8 percentage points |
| B | 13 | 18 | 1 | 3 | 48.6 percentage points |
| C | 4 | 62 | 0 | 9 | 82.7 percentage points |

In B, the connected-component detector selected one frame that the Hough baseline omitted. In A, the owner-confirmed labels put a meteor in 2 of 11 Hough candidates and in 2 of 2 final region candidates. The paired candidate-rate reduction measures review workload. Exposure-level precision, recall, and the numbers of negative exposures among the removed candidates are now available from the full visual review in Section 6.4.

Adjacent pairs share a RAW frame and may also share aircraft tracks or moving foreground structure. We used a circular block bootstrap to examine the variability of the paired difference $`d_i=Y_{i,\mathrm H}-Y_{i,\mathrm R}`$ within C. Each replicate concatenates blocks of consecutive differences with start positions sampled uniformly with replacement. A block that reaches the end of the sequence wraps to the beginning. We truncate to $n$ observations and calculate their mean. For each block length, we generated 20,000 replicates with seed 0 and report the 2.5th and 97.5th percentiles. [Politis and Romano (1991)][blocks].

| Block length | 95% percentile range of the candidate-rate reduction in C |
| ---: | ---: |
| 4 pairs | 72.0–92.0 percentage points |
| 8 pairs | 72.0–92.0 percentage points |
| 12 pairs | 72.0–93.3 percentage points |

The exploratory intervals describe within-sequence variability under an approximate stationarity assumption. Varying the block length checks the sensitivity of the result to this resampling choice. The intervals do not estimate variability across observing nights.

### 6.2 Trail matches and uncertainty

Neither method matched the sole annotated trail in C. Under an independent Bernoulli model, 0 matches in 1 trial gives a two-sided 95% Clopper–Pearson interval of 0–97.5%. Applying the same calculation to 2 of 2 in A and 3 of 3 in B gives 15.8–100% and 29.2–100%, respectively. These calculations illustrate the uncertainty associated with small denominators. A and B were used to select thresholds. C was withheld from threshold selection, but shares A’s observing night and framing. This experiment provides no external validation across observing nights, cameras, or exposure settings. Estimating sensitivity across those conditions requires independent acquisitions with prospectively specified labeling and evaluation rules. [Clopper and Pearson (1934)][cp].

### 6.3 Event-level matches

We reprocessed the saved logs from the later 11-, 35-, and 75-pair comparison in main-repository commit `e612cab`. The logs cover the Hough baseline, DoG–LSD, and the final region configuration. For each of the six annotated events, we checked the appearance pair and the pair immediately following it. A match in either pair required a candidate decision and at least 50% reference coverage in that pair. The entries show the number matched on appearance → the number matched in either pair, with the annotated event count in the denominator.

| Sequence | Hough | DoG–LSD | Final region configuration |
| --- | ---: | ---: | ---: |
| A (2 events) | 2/2 → 2/2 | 2/2 → 2/2 | 2/2 → 2/2 |
| B (3 events) | 1/3 → 1/3 | 1/3 → 1/3 | 3/3 → 3/3 |
| C (1 event) | 0/1 → 0/1 | 0/1 → 0/1 | 0/1 → 0/1 |

Hough matched both pairs for three events, DoG–LSD for two, and the region detector for none. No event matched only in the following pair. The event-level calculation deduplicates disappearance responses. The candidate counts in Section 5.3 still describe selection of the exposure containing the meteor. [Per-pair decisions and coverage](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/data/meteor-algorithm-comparison/event-coverage.json).

### 6.4 Complete visual labels and repeat measurements

The owner visually reviewed all the exposures in B and in the full 2024GEMINI sequence, which includes A and C. Among the 62 exposures selected by Hough alone in C, 61 were negative and one contained the confirmed faint meteor. Hough and the region detector selected 65 and 4 negative exposures, respectively. Exposure recall was 1/1 for Hough and 0/1 for the region detector. Both had 0% coverage of that trail. On the full 327-pair sequence their exposure recall was 11/12 and 6/12. The geometrically annotated subset is reported separately. Repeated timings for all six original detector configurations on A–C use the same detector-only protocol. [[Confusion matrices, timings and reproduction|Meteor Detection Evaluation with Reviewed Labels]].

## 7. Discussion

### 7.1 Scope of the observed differences

On the bundled sequence, DoG–LSD and windowed Radon covered more of the short trail without reducing the number of frames selected for review. The initial connected-component fit was sensitive to adjoining background residuals. RANSAC recovered the short trail once the component entered the refit budget, which depended on its ranking. Reducing the refit contrast threshold to 9 DN recovered faint trails in B and admitted several foreground axes in A. The polarity and contiguous-support checks removed specific sources of extra candidates in the development sequences.

On the unused interval, the region detector’s diagnostic refit fell below both the contrast and the contiguous-support thresholds. Relaxing the 45 px threshold alone would have left the 6 DN contrast below the 9 DN requirement. The Hough baseline selected the meteor frame even though its output segments did not cover the trail. The fixed region configuration reduced the review set while excluding this annotated event.

The Hough baseline had the shortest detector and CLI times in the reported comparisons. The connected-component detector measures the geometry and pixel-value profiles of many components and may refit up to 64 per pair. The CLI timings also reflect implementation-specific costs such as logging and file I/O. The reported differences therefore apply to the tested implementations and inputs.

### 7.2 Full-field integration of faint trails

For a constant signal of $a$ DN per sample over $L$ independent samples with noise standard deviation $\sigma$, the sum has signal $La$ and noise standard deviation $\sigma\sqrt L$. Its signal-to-noise ratio is $a\sqrt L/\sigma$. A signal of 5 DN in each of 100 independent samples would therefore give ten times the single-sample S/N. The 5 DN reported for C is the **difference of medians** between the reference center and side bands. It does not establish a uniform 5 DN signal over 100 independent samples. The gain from integration also depends on the trail profile and spatial noise correlations. [Nir et al. (2018)][nir].

The windowed Radon prototype only examines the eight tiles ranked highest by summed response. A faint trail in any other tile never enters the projection stage. A useful comparison would search the entire ROI without response-ranked tile selection, using a fast Radon transform (FRT) over finite segments at several lengths. The proposed statistic would divide each line sum by its noise standard deviation, including spatially varying variance and any material correlations. Filtering at the width of the point spread function is another option. A larger search also increases the opportunity for an extreme background response. Calibrate a threshold on the distribution of peak scores in reviewed background pairs in the development data, or at a prescribed review budget, before evaluating new data. In the follow-up experiment, full-field FRT covered 100% of the reference in `_C140521.ORF`, which was outside all eight search windows. FRT also selected all 75 exposures in C, so the improved geometric coverage came with a low exposure precision of 1/75. [Nir et al. (2018)][nir].

### 7.3 A common verifier for proposed segments

The final region configuration combines RANSAC refitting with polarity and contiguous-support checks. The performance of that configuration does not establish the ranking of detectors under a shared verification rule. A follow-up comparison should record proposals in common coordinates and run each proposal set with and without the same verifier. The verifier should sample the signed difference about each proposed axis and use a common definition of supporting pixels, polarity fractions, longitudinal bin width, and minimum contiguous support. RANSAC remains a geometry-estimation step for the region detector. The original Hough frame-wide decision should be reported alongside the frame decision derived from the shared verifier.

DoG–LSD and windowed Radon are useful controls because they covered 84.3% and 79.4% of the bundled short trail, with detector times of 1.43 s and 1.31 s over the 11 pairs. The follow-up applies a shared final verifier with fixed-DN and local-noise thresholds. It measures candidate count, exposure recovery, and geometric matches at the same polarity and contiguous-support settings. The native proposal budget and thresholds still differ across pipelines. [[Shared-verifier results|Meteor Detection Evaluation with Reviewed Labels]].

### 7.4 Noise-scaled thresholds across acquisition conditions

The 9 and 15 DN decision thresholds and the 70 DN clipping cap for the LSD input are specific to the current analysis images. A local scale estimate can be formed by subtracting the tile median from sky residuals and multiplying their median absolute deviation (MAD) by 1.4826. The coefficient gives a standard-deviation estimate under Gaussian noise. For example, a positive pixel can pass if its centered response exceeds $`k\widehat\sigma`$. Estimate scale at the relevant processing stage. A pixel threshold, the scale of a line sum, and the clipping level used for 8-bit quantization have different roles.

Expressing a threshold in local noise units reduces dependence on the DN scale. Field structure, spatial correlations after filtering, and the number of searched lines can still change candidate rates at the same multiplier. Compare fixed-DN and noise-scaled settings using a calibration split, then freeze the procedure and test on disjoint observing nights spanning cameras, ISO settings, exposure times, and sky conditions. Report candidate counts, appearance-pair trail coverage, event-level matches, and elapsed time.

### 7.5 Temporal backgrounds and simulated faint trails

The follow-up uses the previous three exposures as a causal temporal-median background and compares it with single-exposure subtraction on the same frames. It also injects finite Gaussian-PSF trails into real RAW exposures with verified negative labels. The resulting recovery curves vary length and integrated S/N, with matched sham trials for coincident background lines. These tests supplement the real events and retain distinct limits on extrapolation. [[Temporal background and injection experiments|Meteor Detection Evaluation with Reviewed Labels]].

## 8. Conclusion

In the bundled sequence, DoG–LSD and windowed Radon covered more of the short reference trail than the Hough baseline. The final connected-component detector matched all five annotated trails in the development sequences while selecting fewer frames. In the later same-night interval, it reduced the number of candidate frames from 66 to 4 and excluded the frame containing the only annotated meteor. Neither method matched that trail. The full visual labels identify how many negative exposures were eliminated and show that the later-interval savings involved a loss of recall. Full-field FRT recovered the missed trail in the follow-up at the cost of selecting every exposure in that interval. The results motivate reporting exposure recall, geometric matches, and review workload together.

## Appendix A. Elementary implementations

The following Python blocks can be executed in order. They take same-shaped two-dimensional `uint16` images after 2×2 RAW binning. OpenCV supplies the standard image operators, while direct loops expose the profile sampling, voting procedure for the region refit, and full-window Radon projection. Section 5 reports timings for the experiment plugins.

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

The component loop visits every measurable component. RANSAC has access to its full point set, and the reference code uses a fixed seed. Longitudinal positions exactly halfway between bins are rounded toward the higher bin in this example. The experimental plugin saves ordinary accepted fits first and applies the 64-component budget and priority score only to rejected components. The final sign gate operates on both types of production axis.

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

[Clone `detect_meteors_assets` alongside the main repository and fetch sequence A](https://github.com/shin3tky/detect_meteors/blob/4c61810064956e5d5de3d55a7862640b436cdc99/docs/INSTALL.md#sample-raw-images). Run this block from the main repository root after executing A.1–A.4. It loads the short-meteor pair from sequence A and uses the same crop as Figure 1. In the test environment, Hough flagged the crop, DoG and white top-hat each yielded one accepted LSD segment, Radon returned a segment, and the elementary refit yielded one accepted support interval. Cropping changes the image boundary and the structures available to the detector. Figures 1–2 and the benchmark tables use the full-frame experimental pipeline and its logs.

```python
from meteor_core.image_io import load_and_bin_raw_fast

raw_dir = "../detect_meteors_assets/rawfiles/2024GEMINI_AIRCRAFT"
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

The experiment record is stored in the main repository at commit `817c831` on `feature/2_0_1`. It provides the RAW ranges and hashes, the exact plugin settings, and the command-line procedure. The detector modules and annotations are in `experiments/region_comparison`. To reproduce B and C, fetch the corresponding `2021GEMINI` and `2024GEMINI` sequences from `detect_meteors_assets`.

```bash
git show 817c831:docs/detector_comparison_2.0.1_ja.md
```

Figures 1–3 can be regenerated from sequence A and the original pair reports with `scripts/render_meteor_algorithm_figures.py` in the Wiki checkout. Supply the six JSON Lines files in the order Hough, initial region, DoG–LSD, white top-hat–LSD, windowed Radon, and final region. In the example, `region-final` is the report directory produced using RANSAC ranking with 64 regions, 9 DN refit contrast, both 75% polarity settings, and 45 px of uninterrupted support. Figures 4–6 are archived from the investigation. Figures 5–6 can also be regenerated using `render_2024_gemini_late.py` in the main repository.

```bash
wiki_dir=../detect_meteors.wiki
PYTHONPATH="$PWD:$PWD/experiments/region_comparison" .venv/bin/python \
  "$wiki_dir/scripts/render_meteor_algorithm_figures.py" \
  ../detect_meteors_assets/rawfiles/2024GEMINI_AIRCRAFT experiments/region_comparison/meteor_labels.json \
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

To reproduce the event-level calculation in Section 6.3, generate the comparison logs as described in `docs/ridge_beamlet_evaluation_2.0.1_ja.md` in main-repository commit `e612cab`. From the main checkout, the following command writes the decisions and coverage for both pairs of each annotated event as JSON.

```bash
PYTHONPATH=experiments/region_comparison .venv/bin/python \
  ../detect_meteors.wiki/scripts/summarize_meteor_events.py "$work_dir/benchmark"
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
10. Matas, J., Galambos, C., and Kittler, J. (2000). Robust detection of lines using the progressive probabilistic Hough transform. *Computer Vision and Image Understanding*, 78(1), 119–137. [Article][ppht].
11. OpenCV. [Image Filtering][ocv-filter], [Feature Detection][ocv-hough], and [Structural Analysis and Shape Descriptors][ocv-shape].

[ppht]: https://doi.org/10.1006/cviu.1999.0831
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
