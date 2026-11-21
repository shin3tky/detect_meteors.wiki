# Evaluation of v2 meteor-trail detectors against visually reviewed RAW sequences

[[Main comparison article|Meteor Detection Algorithm Comparison]] · [[日本語版|Meteor Detection Evaluation with Reviewed Labels (日本語)]]

## Abstract

We reevaluated the experimental detectors against complete visual labels for the original exposures in three RAW collections. We measured exposure selection and trail localization separately, compared detector-specific decisions with a common verifier, and tested a causal temporal-median background and Gaussian-PSF injections. The data resolve whether fewer candidates meant fewer nonmeteor exposures and expose the losses incurred by stricter verification.

Across all 327 pairs in 2024GEMINI, Hough selected 277 exposures including 11 containing meteors. The region detector selected 33, including 6 containing meteors. The number of false positives fell from 266 to 27. In the late interval the region detector missed the sole positive exposure. Full-field FRT localized that trail and selected all 75 exposures.

## 1. Reference labels and evaluation units

| Set | Original exposures | Scored adjacent pairs | Meteor exposures |
| --- | ---: | ---: | ---: |
| A. 2024GEMINI_AIRCRAFT | 12 | 11 | 2 |
| B. 2021GEMINI | 36 | 35 | 3 |
| C. Late 2024GEMINI | 76 | 75 | 1 |
| D. Full 2024GEMINI | 328 | 327 | 12 |

The collection owner reviewed all exposures and confirmed which files contain a meteor, including the faint trail in `_C140521.ORF`. Each sequence begins with a frame used only as a background. EXIF from representative exposures identifies an Olympus E-M1 Mark II at 6 s in both years. B used ISO 1600, 8 mm and f/1.8. The 2024 examples used ISO 3200, 12 mm and f/2.8. The 12 RAW files in A are byte-identical to their copies in D, and C is a consecutive interval within D. We therefore report the sets separately. A and B informed parameter selection. D broadens the same-night sample and contains both previously used and newly scored intervals. The study has no independent multi-camera or cross-night validation of a fixed, transferable threshold. [RAW inventories and visual labels](https://github.com/shin3tky/detect_meteors_assets/tree/4825b9256adc68452f9ce1efa47548742e921bff/rawfiles).

A true positive (TP) is a selected current exposure that contains a meteor. A false positive (FP) is a selected exposure without one, even if the preceding meteor leaves a disappearance residual in its difference image. Precision is TP divided by all selected exposures, and recall is TP divided by all meteor exposures. We report the number of selected exposures per meteor exposure recovered, which estimates how many files an observer would inspect per recovered exposure in these collections. A frame-wide candidate decision can select the correct exposure on the strength of unrelated lines.

Geometry is assessed separately on the annotated subset. Output lines within 15° of the reference are clipped to its corridor. The fraction of the reference length covered by the union of their projections is the coverage. An event matches when a candidate has at least 50% coverage in the appearance pair or the immediately following pair. Two matches from those pairs count as one event. B and C have complete exposure labels, while D has axis annotations for three of its 12 positive exposures. The other nine contribute to frame precision and recall.

## 2. Repeated comparison with the original decision rules

The same 2×2-binned RAW arrays and full-frame region of interest were passed to the existing detector plug-ins with fixed historical settings. The detector order was rotated by pair and repeat. We report the median of three sums of detection time for A–C and mark the single-pass assays separately. The host used macOS arm64, Python 3.14.10, OpenCV 5.0.0, and NumPy 2.5.5. Detector calls ran sequentially with the OpenCV thread setting at 10. This timing excludes RAW decoding, output copies, and scoring. Hough’s plug-in internally renders a diagnostic image for candidates, so this work remains in its detector time. Earlier CLI elapsed times in the main article use a separate protocol.

| Set | Detector | Candidates | TP | FP | FN | TN | Precision | Recall | Events | Detector (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | Hough | 11 | 2 | 9 | 0 | 0 | 18.2% | 100.0% | 2/2 | 0.09 |
| A | Region + RANSAC | 2 | 2 | 0 | 0 | 9 | 100.0% | 100.0% | 2/2 | 4.77 |
| A | DoG–LSD | 11 | 2 | 9 | 0 | 0 | 18.2% | 100.0% | 2/2 | 1.54 |
| A | Top-hat–LSD | 11 | 2 | 9 | 0 | 0 | 18.2% | 100.0% | 2/2 | 3.59 |
| A | Windowed Radon | 11 | 2 | 9 | 0 | 0 | 18.2% | 100.0% | 2/2 | 1.32 |
| A | Full-field FRT | 11 | 2 | 9 | 0 | 0 | 18.2% | 100.0% | 2/2 | 18.84 |
| B | Hough | 31 | 3 | 28 | 0 | 4 | 9.7% | 100.0% | 1/3 | 0.37 |
| B | Region + RANSAC | 14 | 3 | 11 | 0 | 21 | 21.4% | 100.0% | 3/3 | 2.44 |
| B | DoG–LSD | 25 | 2 | 23 | 1 | 9 | 8.0% | 66.7% | 1/3 | 4.42 |
| B | Top-hat–LSD | 26 | 3 | 23 | 0 | 9 | 11.5% | 100.0% | 1/3 | 7.02 |
| B | Windowed Radon | 35 | 3 | 32 | 0 | 0 | 8.6% | 100.0% | 1/3 | 3.70 |
| B | Full-field FRT | 35 | 3 | 32 | 0 | 0 | 8.6% | 100.0% | 3/3 | 62.26 |
| C | Hough | 66 | 1 | 65 | 0 | 9 | 1.5% | 100.0% | 0/1 | 0.81 |
| C | Region + RANSAC | 4 | 0 | 4 | 1 | 70 | 0.0% | 0.0% | 0/1 | 32.10 |
| C | DoG–LSD | 40 | 1 | 39 | 0 | 35 | 2.5% | 100.0% | 0/1 | 10.42 |
| C | Top-hat–LSD | 28 | 0 | 28 | 1 | 46 | 0.0% | 0.0% | 0/1 | 24.12 |
| C | Windowed Radon | 40 | 0 | 40 | 1 | 34 | 0.0% | 0.0% | 0/1 | 8.87 |
| C | Full-field FRT | 75 | 1 | 74 | 0 | 0 | 1.3% | 100.0% | 1/1 | 125.74 |

Reference-axis coverage in the appearance pair is shown below, before imposing the joint candidate-and-coverage requirement for an event match.

| Appearance exposure | Hough | Region + RANSAC | DoG–LSD | Top-hat–LSD | Windowed Radon | Full-field FRT |
| --- | --- | --- | --- | --- | --- | --- |
| `_C140338.ORF` | 94.8% | 100.0% | 99.9% | 78.3% | 99.8% | 100.0% |
| `_C140344.ORF` | 63.4% | 100.0% | 84.3% | 51.1% | 79.4% | 100.0% |
| `_C150303.ORF` | 88.7% | 75.3% | 91.3% | 80.0% | 81.5% | 100.0% |
| `_C150319.ORF` | 0.0% | 90.2% | 0.0% | 0.0% | 0.0% | 100.0% |
| `_C150326.ORF` | 0.0% | 91.3% | 0.0% | 0.0% | 0.0% | 100.0% |
| `_C140521.ORF` | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% |

| Full 2024GEMINI | Candidates | TP | FP | FN | TN | Precision | Recall | Candidates per meteor exposure | Detector (s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hough | 277 | 11 | 266 | 1 | 49 | 4.0% | 91.7% | 25.18 | 3.72 |
| Region + RANSAC | 33 | 6 | 27 | 6 | 288 | 18.2% | 50.0% | 5.50 | 143.56 |

All 33 region candidates in D also appeared among Hough’s candidates. Of the 244 Hough-only exposures, 239 were negative and five contained a meteor. Both methods missed `_C140275.ORF`. The region detector reduced the review burden from 25.2 to 5.5 inspected exposures per positive exposure recovered, while exposure recall fell from 91.7% to 50.0%.

In C, Hough alone selected 62 exposures. The complete labels identify 61 as negative and one as the confirmed `_C140521.ORF`. The four region candidates were negative. Thus the reduction from 66 to four lowers the number of negative exposures reviewed from 65 to four, while the only meteor exposure is lost. Hough selected that exposure, though its segments covered 0% of the reference trail. The region detector also produced 0% coverage. With only one positive exposure, even a nominal exact 95% binomial interval is wide (2.5–100% for 1/1 and 0–97.5% for 0/1). The numbers describe these acquisitions. Adjacent pairs share a frame and A, C, and D share an acquisition. They cannot be pooled as independent samples.

Full-field FRT selected all 75 exposures in C, with 1.3% precision and 1/1 exposure recall. The reference in `_C140521.ORF` lies outside all eight windowed Radon search windows. Its coverage was 0% for windowed Radon and 100% for full-field FRT. The accepted FRT segment spanned about 172 px, exceeding the 99.8 px reference length. The figure also shows a shorter projection cell with score 14.55.

![Search windows and the measured full-field FRT projection](images/meteor-algorithm-comparison/v2-c140521-projection.png)

We rescored the archived Hessian-ridge and Beamlet runs against the updated exposure labels after verifying their RAW digests and axis annotations. The original archive supplies appearance-pair coverage. The table omits timings from that trial.

| Set | Detector | Candidates | TP | FP | Appearance-pair matches |
| --- | --- | --- | --- | --- | --- |
| A | Hessian ridge | 11 | 2 | 9 | 2/2 |
| A | Beamlet | 11 | 2 | 9 | 2/2 |
| B | Hessian ridge | 35 | 3 | 32 | 2/3 |
| B | Beamlet | 35 | 3 | 32 | 1/3 |
| C | Hessian ridge | 75 | 1 | 74 | 0/1 |
| C | Beamlet | 75 | 1 | 74 | 0/1 |

## 3. Common signed verifier and noise-scale comparison

We applied the same verifier to geometric proposals from Hough, the region detector, DoG–LSD, top-hat–LSD, windowed Radon, and full-field FRT. Proposal extraction retained each detector's thresholds, search budget, and geometry, including bounded RANSAC in the region detector. For Hough, we used its returned lines regardless of the native frame-wide decision. For the other methods, we recovered the reported geometric proposals before the native final acceptance flag and checked that none were omitted from the diagnostic output. This comparison standardizes final verification while leaving the proposal-generation algorithms intact.

For each line, we sampled the signed residual at approximately one-pixel longitudinal spacing. At each sample, the transverse median at offsets −1, 0, and 1 px gave the central value. The median at offsets ±6, ±7, and ±8 px gave its local baseline. We required positive central values at 75% or more of the samples. After averaging the center-minus-side contrast over five longitudinal samples, we retained uninterrupted positive intervals at least 45 px long. The comparison changed only the contrast cutoff, using either 9 DN or 2 times the local residual noise scale. The latter is 1.4826 times the median absolute deviation in 64 px tiles, with a 1 DN floor. The multiplier is an operating point. Correlation, structured residuals, and repeated searches prevent a direct interpretation as a Gaussian false-alarm probability.

Each cell gives the candidate count / true-positive exposure count / matched events.

| Detector | A native | A 9 DN | A 2σ | B native | B 9 DN | B 2σ | C native | C 9 DN | C 2σ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hough | 11 / 2 / 2 of 2 | 3 / 1 / 1 of 2 | 3 / 1 / 1 of 2 | 31 / 3 / 1 of 3 | 4 / 1 / 1 of 3 | 4 / 1 / 1 of 3 | 66 / 1 / 0 of 1 | 23 / 0 / 0 of 1 | 5 / 0 / 0 of 1 |
| Region + RANSAC | 2 / 2 / 2 of 2 | 2 / 2 / 2 of 2 | 1 / 1 / 1 of 2 | 14 / 3 / 3 of 3 | 4 / 1 / 1 of 3 | 4 / 1 / 1 of 3 | 4 / 0 / 0 of 1 | 0 / 0 / 0 of 1 | 0 / 0 / 0 of 1 |
| DoG–LSD | 11 / 2 / 2 of 2 | 8 / 1 / 1 of 2 | 6 / 1 / 1 of 2 | 25 / 2 / 1 of 3 | 3 / 1 / 1 of 3 | 3 / 1 / 1 of 3 | 40 / 1 / 0 of 1 | 0 / 0 / 0 of 1 | 0 / 0 / 0 of 1 |
| Top-hat–LSD | 11 / 2 / 2 of 2 | 7 / 2 / 0 of 2 | 5 / 1 / 0 of 2 | 26 / 3 / 1 of 3 | 2 / 1 / 1 of 3 | 2 / 1 / 1 of 3 | 28 / 0 / 0 of 1 | 0 / 0 / 0 of 1 | 0 / 0 / 0 of 1 |
| Windowed Radon | 11 / 2 / 2 of 2 | 2 / 1 / 1 of 2 | 2 / 1 / 1 of 2 | 35 / 3 / 1 of 3 | 4 / 1 / 1 of 3 | 3 / 1 / 1 of 3 | 40 / 0 / 0 of 1 | 4 / 0 / 0 of 1 | 3 / 0 / 0 of 1 |
| Full-field FRT | 11 / 2 / 2 of 2 | 9 / 2 / 2 of 2 | 9 / 2 / 1 of 2 | 35 / 3 / 3 of 3 | 4 / 1 / 1 of 3 | 4 / 1 / 1 of 3 | 75 / 1 / 1 of 1 | 37 / 1 / 0 of 1 | 7 / 0 / 0 of 1 |

For the bundled short trail, native DoG–LSD and windowed Radon covered 84.3% and 79.4%. Both shared-verifier thresholds reduced their coverage to 0%. On B, both shared thresholds reduced the native 3/3 event matches of the region detector and FRT to 1/3. The stricter support definition thus removed real trails along with negative candidates. In C, the 2σ verifier reduced FRT’s candidate count from 75 to seven and missed the sole positive exposure. The 9 DN verifier retained that exposure among 37 candidates, with 0% trail coverage. Preparing the common signed residual and noise tiles took 2.47 s across C. Processing both final thresholds for all FRT proposals took an additional 24.37 s in total.

The shared policy replaces the native final decision. It imposes a minimum support length on all methods, so a true trail with less than 45 px of uninterrupted positive support may fail even if the proposer locates it. These fixed settings provide an ablation, rather than a comparison after optimization to a common review budget. The DN-to-noise conversion pertains to final verification. Some proposal stages still use absolute DN thresholds and, for LSD, a fixed quantization clip.

### Input scaling before proposal generation

We tested a separate ablation that standardizes the signed input residual before proposal generation. We interpolated the local MAD scale between tile centers, divided each signed difference by that scale and used 4.5 integer analysis units per noise unit. This maps the unfiltered input thresholds 9 and 15 to approximately 2 and 3.33 input noise units, respectively, while preserving the sign. The LSD cap of 70 is then applied to the filtered, standardized input. Its nominal amplitude is 15.56 on the input scale, which does not account for the change in noise variance induced by filtering. Native final decision rules were retained. These values are fixed test settings. The experiment uses the same arrays and fixed detector configurations without adapting them to the test data.

Arrows show original DN scale → local-noise-scaled input.

| Set | Detector | Candidates | TP exposures | Matched events |
| --- | --- | --- | --- | --- |
| A | Hough | 11 → 11 | 2 → 2 | 2 → 1 / 2 |
| A | Region + RANSAC | 2 → 3 | 2 → 2 | 2 → 2 / 2 |
| A | DoG–LSD | 11 → 11 | 2 → 2 | 2 → 1 / 2 |
| A | Top-hat–LSD | 11 → 11 | 2 → 2 | 2 → 1 / 2 |
| A | Windowed Radon | 11 → 11 | 2 → 2 | 2 → 1 / 2 |
| B | Hough | 31 → 32 | 3 → 3 | 1 → 1 / 3 |
| B | Region + RANSAC | 14 → 8 | 3 → 2 | 3 → 2 / 3 |
| B | DoG–LSD | 25 → 20 | 2 → 2 | 1 → 1 / 3 |
| B | Top-hat–LSD | 26 → 24 | 3 → 2 | 1 → 1 / 3 |
| B | Windowed Radon | 35 → 35 | 3 → 3 | 1 → 1 / 3 |
| C | Hough | 66 → 36 | 1 → 0 | 0 → 0 / 1 |
| C | Region + RANSAC | 4 → 10 | 0 → 0 | 0 → 0 / 1 |
| C | DoG–LSD | 40 → 6 | 1 → 0 | 0 → 0 / 1 |
| C | Top-hat–LSD | 28 → 5 | 0 → 0 | 0 → 0 / 1 |
| C | Windowed Radon | 40 → 5 | 0 → 0 | 0 → 0 / 1 |

Scaling the inputs changed both proposal geometry and the number of candidates. On B, the region detector moved from 14 candidates and 3/3 event matches to eight candidates and 2/3 matches. On C, none of the five scaled detectors selected the positive exposure. The detector-specific effects limit the case for a universal multiplier.

## 4. Adjacent versus causal temporal-median backgrounds

We replaced the preceding exposure with the pixelwise median of the previous three exposures. This estimates the background without using future frames or the current exposure. Both backgrounds were scored on the same frames after the two additional warm-up pairs. We tabulated recovery on appearance and geometric matches in the next pair. For a one-exposure transient against a stable background, the median can reject the transient from the background when it belongs to the past window. Stellar trajectories and foreground illumination changes can also yield new residuals. This experiment used sensor coordinates without registration.

Arrows show preceding-exposure subtraction → temporal median on the shared 9, 33 and 73 pairs.

| Set | Detector | Candidates | TP exposures | Matched events | Following-pair matches |
| --- | --- | --- | --- | --- | --- |
| A | Hough | 9 → 9 | 2 → 2 | 2 → 2 / 2 | 2 → 0 |
| A | Region + RANSAC | 2 → 4 | 2 → 2 | 2 → 2 / 2 | 0 → 0 |
| A | DoG–LSD | 9 → 9 | 2 → 2 | 2 → 1 / 2 | 1 → 0 |
| A | Windowed Radon | 9 → 9 | 2 → 2 | 2 → 2 / 2 | 2 → 0 |
| A | Full-field FRT | 9 → 9 | 2 → 2 | 2 → 2 / 2 | 0 → 0 |
| B | Hough | 29 → 30 | 3 → 3 | 1 → 1 / 3 | 1 → 0 |
| B | Region + RANSAC | 14 → 13 | 3 → 3 | 3 → 3 / 3 | 0 → 0 |
| B | DoG–LSD | 23 → 24 | 2 → 2 | 1 → 1 / 3 | 1 → 0 |
| B | Windowed Radon | 33 → 33 | 3 → 3 | 1 → 1 / 3 | 1 → 0 |
| B | Full-field FRT | 33 → 33 | 3 → 3 | 3 → 3 / 3 | 0 → 0 |
| C | Hough | 64 → 66 | 1 → 1 | 0 → 0 / 1 | 0 → 0 |
| C | Region + RANSAC | 4 → 11 | 0 → 0 | 0 → 0 / 1 | 0 → 0 |
| C | DoG–LSD | 40 → 52 | 1 → 0 | 0 → 0 / 1 | 0 → 0 |
| C | Windowed Radon | 39 → 48 | 0 → 0 | 0 → 0 / 1 | 0 → 0 |
| C | Full-field FRT | 73 → 73 | 1 → 1 | 1 → 1 / 1 | 0 → 0 |

On A, the next-pair matches for Hough and windowed Radon went from two to zero, while both retained their two appearance matches. DoG–LSD lost the appearance match for the bundled short trail. On B, the region detector retained its 3/3 event matches and candidate count decreased from 14 to 13. On C, FRT retained 100% appearance coverage with the temporal median, with all 73 scored exposures still selected. The region detector selected 11 exposures instead of four and again missed the sole positive exposure. A temporal median reduced disappearance responses in these examples. Its total candidate count could still rise when the background change introduced new residuals.

![Measured meteor appearance and disappearance with adjacent and temporal-median backgrounds](images/meteor-algorithm-comparison/v2-median-background.png)

For `_C140344.ORF` the positive appearance persists in both columns. The negative residual in the following pair is suppressed by the temporal median.

## 5. Point-spread-function injection and recovery

We selected three negative-to-negative adjacent RAW pairs from each of A, B and C with a fixed seed. One 768 px square crop per pair retained the real background and its residual structures. We inserted one exposure-bound transient per trial before detector preprocessing. The synthetic signal was a finite uniform line convolved with an isotropic Gaussian point-spread function (standard deviation 1.2 binned px). We varied position, orientation, length (25, 50, 100 px) and target integrated S/N (2, 4, 8, 16, 32). We also tested a 100 px trail at 5 DN peak height and an angle near that of the faint C reference.

We scaled each template by the independent-noise norm of the template divided by the local RAW residual scale. We saved both the target S/N and the realized norm after rounding to integer DN. For template $S$ and local input noise scale $\widehat{\sigma}$, the strength is

```math
q = \left(\sum_{x,y}\frac{S(x,y)^2}{\widehat{\sigma}(x,y)^2}\right)^{1/2}.
```

This expression ignores cross-pixel covariance and measures template input strength. It is distinct from the FRT projection score. The sham control uses the identical crop and reference geometry before injection. A new recovery requires a match in the injected image and absence of a match in its sham. Every curve point includes nine crops reused across conditions. The curves are descriptive and quantify this injection model. The crop changes the search area and the competition for the windowed Radon tile budget. Uniform profiles, a single PSF, and omission of signal-dependent photon noise limit extrapolation to real meteors.

New recoveries at target S/N 32 and in the 100 px, 5 DN control condition are listed below. The last column identifies matches already present at the injected locations before adding the 5 DN signal.

| Detector | 25 px at 32 | 50 px at 32 | 100 px at 32 | 100 px at 5 DN | Sham matches at 5 DN sites |
| --- | --- | --- | --- | --- | --- |
| Hough | 6/9 | 2/9 | 0/9 | 0/9 | 0 |
| Region + RANSAC | 0/9 | 4/9 | 2/9 | 0/9 | 0 |
| DoG–LSD | 5/9 | 0/9 | 0/9 | 0/9 | 0 |
| Top-hat–LSD | 1/9 | 0/9 | 0/9 | 0/9 | 0 |
| Windowed Radon | 1/9 | 0/9 | 0/9 | 0/9 | 0 |
| Full-field FRT | 9/9 | 9/9 | 9/9 | 1/9 | 0 |
| Hessian ridge | 7/9 | 6/9 | 8/9 | 1/9 | 0 |
| Beamlet | 4/9 | 5/9 | 5/9 | 1/9 | 0 |

At target S/N 16, FRT recovered 7/9, 6/9, and 7/9 at lengths of 25, 50, and 100 px, respectively. At target S/N 32 it recovered 9/9 at each length. In the 100 px, 5 DN condition, full-field FRT, Hessian ridge, and Beamlet each recovered 1/9. Rounding yielded realized S/N values of 5.63–16.39 in this condition. The approximately 5 DN measured for actual `_C140521.ORF` is a difference of medians. The injection amplitude is defined at the peak.

![Injection recovery curves by detector and trail length](images/meteor-algorithm-comparison/v2-injection-recovery.png)

![Measured signed RAW residual before and after injecting a 5 DN trail](images/meteor-algorithm-comparison/v2-injection-example.png)

The second figure uses the trial on `_C140495.ORF`. The left and center panels show the measured RAW difference before and after injection on the same scale. The right panel shows the added signal after quantization. The markers identify the reference endpoints.

## 6. Interpretation and reproducibility

A decrease in review workload has to be interpreted jointly with exposure recall and geometric event matching. The complete labels resolve the missing ground truth for these acquisitions. They cannot resolve generalization across nights or establish universal detection limits from a small number of observed meteors. The controlled injection results complement the actual observations. Future held-out acquisitions should retain the same metric definitions, document the visual review protocol and any uncertain labels, and fix the configuration before testing. Estimate uncertainty across independent nights when data support it.

Before running the reproduction commands, [place the three RAW sequences in the project’s `rawfiles/` directory](https://github.com/shin3tky/detect_meteors/blob/4c61810064956e5d5de3d55a7862640b436cdc99/docs/INSTALL.md#sample-raw-images).

[Evaluation code](https://github.com/shin3tky/detect_meteors/tree/df74b75088651200145a35bdd64fbceef28a3722/experiments/region_comparison) · [Reproduction commands](https://github.com/shin3tky/detect_meteors/blob/df74b75088651200145a35bdd64fbceef28a3722/docs/v2_detection_evaluation_ja.md#再現手順) · [Pair-level measurements and labels](https://github.com/shin3tky/detect_meteors/blob/df74b75088651200145a35bdd64fbceef28a3722/experiments/region_comparison/results/v2_reviewed/measurements.json) · [Injection trials](https://github.com/shin3tky/detect_meteors/blob/df74b75088651200145a35bdd64fbceef28a3722/experiments/region_comparison/results/v2_reviewed/injections.json)

[Nir, Zackay and Ofek (2018), Optimal and Efficient Streak Detection in Astronomical Images](https://doi.org/10.3847/1538-3881/aaddff).
