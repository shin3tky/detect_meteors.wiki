# Automated Meteor Detection via Temporal Differencing and Physics-Based Parameter Optimization

## Abstract
This paper presents a robust computer vision pipeline designed for the automated detection of meteors in sequential RAW astronomical images. The system addresses the challenge of distinguishing transient linear phenomena from static stellar backgrounds and sensor noise. The core methodology utilizes temporal differencing, morphological operations, and the Probabilistic Hough Transform to isolate candidate streaks. A key contribution of this work is the implementation of a hybrid parameter optimization framework: it combines statistical analysis of image noise distributions (v1.3.1) with a physics-based model using the NPF Rule and EXIF metadata (v1.4.1). Version 1.5.x extends this with sensor type presets for simplified configuration (v1.5.0), medium format support (v1.5.1), sensor override validation (v1.5.2), and fisheye lens correction using equisolid angle projection (v1.5.3). This approach allows the system to dynamically adapt detection thresholds based on focal length, pixel pitch, exposure time, and lens characteristics, significantly improving precision across varying optical setups.

---

## 1. Introduction
The detection of meteors in astronomical survey data is traditionally hindered by the high volume of image data and the presence of noise sources such as satellites, aircraft, and cosmic rays. This software implements a sophisticated processing pipeline to identify meteor candidates from RAW sensor data.

The system evolves beyond simple thresholding by incorporating "Auto-Parameter Estimation" and "Scientific Optimization". By leveraging the NPF Rule and analyzing star trail physics, the algorithm distinguishes between Earth-rotation-induced star movement and actual meteor trajectories, ensuring high detection sensitivity while minimizing false positives.

---

## 2. System Architecture

The processing pipeline is designed for high-throughput batch processing using parallel computation.

### 2.1 Preprocessing and Binning
To maximize signal-to-noise ratio (SNR) and reduce memory footprint, RAW images are processed directly from the Bayer filter array. A $2\times2$ binning algorithm averages adjacent Green, Red, and Blue pixels into a single monochrome value:

$$P_{binned}(i,j) = \frac{1}{4} \sum_{k=0}^{1}\sum_{l=0}^{1} P_{raw}(2i+k, 2j+l)$$

This operation reduces Gaussian noise by a factor of 2 and decreases memory usage by 75%.

### 2.2 Temporal Differencing and ROI
The core detection mechanism relies on frame-to-frame subtraction. For consecutive images $I_t$ and $I_{t-1}$, the difference map $D$ is calculated as $D(x,y) = |I_t(x,y) - I_{t-1}(x,y)|$. This effectively nullifies static stars, leaving only transient objects. A Region of Interest (ROI) mask is applied via bitwise operations to exclude terrestrial foregrounds.

### 2.3 Feature Extraction
Binary masks are generated from difference images and subjected to morphological opening (erosion followed by dilation) using a $3\times3$ kernel to remove isolated thermal noise. The Probabilistic Hough Transform is then employed to detect linear structures characteristic of meteor trails.

---

## 3. Physics-Based Parameter Optimization

A significant innovation in software version 1.4.1 is the transition from empirical constants to scientifically grounded parameter selection. Version 1.5.x further extends this with sensor presets and fisheye lens correction.

### 3.1 The NPF Rule Integration
To validate shooting conditions, the system implements the NPF Rule. The recommended maximum exposure time $t_{npf}$ is calculated as:

$$t_{npf} = \frac{35N + 30p}{f}$$

Where $N$ is the aperture f-number, $p$ is the pixel pitch in micrometers, and $f$ is the focal length. The system extracts these values from EXIF metadata to assess if star trailing will interfere with detection, calculating an "overshoot factor" to adjust sensitivity thresholds dynamically.

### 3.2 Sensor Type Presets (v1.5.0+)
To simplify configuration, the system provides unified sensor presets that automatically set focal factor, sensor width, and pixel pitch:

| Sensor Type | Sensor Width | Crop Factor | Pixel Pitch |
|-------------|-------------|-------------|-------------|
| 1INCH | 13.2mm | 2.7× | 2.4μm |
| MFT | 17.3mm | 2.0× | 3.3μm |
| APS-C | 23.5mm | 1.5× | 3.9μm |
| FF | 36.0mm | 1.0× | 4.3μm |
| MF44X33 | 43.8mm | 0.79× | 3.76μm |
| MF54X40 | 53.4mm | 0.64× | 4.6μm |

Individual CLI parameters can override preset values when needed, with automatic validation warning for significant deviations (v1.5.2).

### 3.3 Fisheye Lens Correction (v1.5.3)
For fisheye lenses using equisolid angle projection, the effective focal length varies across the image:

$$f_{eff}(r) = f_{nominal} \times \cos\left(\frac{\theta}{2}\right)$$

Where $\theta = 2 \times \arcsin\left(\frac{r}{2}\right)$ for normalized radius $r \in [0,1]$. At the image edge ($r=1$, $\theta=90°$), effective focal length is approximately $0.707 \times f_{nominal}$. The NPF calculation uses this edge value for conservative recommendations, and star trail estimation accounts for the ~1.414× longer trails at image corners.

### 3.4 Dynamic Thresholding
The detection thresholds are optimized using three distinct strategies:

1.  **Difference Threshold ($\tau$):**
    Instead of a fixed value, $\tau$ is estimated by analyzing the pixel intensity distribution of the sky background. The system calculates the 98th percentile of frame differences ($P_{98}$) to account for the peaked (leptokurtic) nature of night sky noise, setting $\tau = \min(P_{98}, \mu + 1.5\sigma)$. In v1.4.1, this is further refined by ISO sensitivity and NPF compliance, increasing the threshold logarithmically as ISO doubles from a baseline of 800.

2.  **Minimum Area Estimation:**
    To distinguish meteors from noise, the system analyzes the size distribution of stars in the image. It calculates the 75th percentile of star areas and applies a multiplier (default 2.0) to account for motion blur, ensuring the minimum area threshold adapts to the specific focus and resolution of the optical system.

3.  **Line Score Optimization:**
    Using the focal length $f$, the system differentiates between star trails (caused by Earth's rotation) and meteor trails. The expected star trail length $L_{star}$ is modeled based on the sidereal rotation rate ($0.00417^{\circ}/s$). Since meteors typically exhibit angular velocities $\approx 3\times$ faster than stars, the minimum line score threshold is dynamically set to $0.6 \times (3 \times L_{star})$.

---

## 4. Candidate Classification

Final classification relies on geometric properties derived from contour analysis.

### 4.1 Scoring Metrics
Candidates are validated using a dual-criterion logic:
1.  **Line Score ($S$):** The summation of lengths of all linear segments detected by the Hough transform.
2.  **Aspect Ratio ($R$):** Derived from the minimum area bounding rectangle of the contour.

### 4.2 Decision Logic
A candidate is accepted only if:

$$(S > S_{min}) \land (R > R_{min})$$

Where $R_{min}$ is typically 3.0. This logic effectively rejects bright stars (which have high $S$ but $R \approx 1$) and random noise clusters (which lack linear structure).

---

## 5. Implementation and Performance

### 5.1 Parallel Batch Processing
The system utilizes a `ProcessPoolExecutor` to distribute image batches across available CPU cores, bypassing the Python Global Interpreter Lock (GIL). Memory usage is dynamically managed by estimating the footprint of RAW buffers and difference arrays, preventing paging on limited-RAM systems.

### 5.2 Resume Capability
To support long-duration processing, the system maintains an atomic JSON progress file containing a SHA-256 hash of the processing parameters. This ensures that processing can be interrupted and resumed without data loss or parameter inconsistency.

---

## 6. Conclusion
The presented software (v1.5.3) offers a scientifically rigorous approach to automated meteor detection. By integrating EXIF metadata, the NPF rule, sensor type presets, and fisheye lens correction, the system moves beyond arbitrary thresholding, adapting its detection logic to the physical reality of the optical setup. The equisolid angle projection compensation enables accurate detection even with ultra-wide fisheye lenses commonly used for meteor shower observation. Future work includes machine learning integration to further classify transient events and GPU acceleration for real-time processing.

---

## References

For detailed technical documentation, see:

1. [[Technical Processing Overview|Technical Processing Overview]] - Complete algorithm documentation
2. [[Technical Processing Overview v1.3 Additions|Technical Processing Overview v1.3 Additions]] - Auto-parameter estimation
3. [[Technical Processing Overview v1.4 Additions|Technical Processing Overview v1.4 Additions]] - NPF Rule and EXIF integration
4. [[Technical Processing Overview v1.5 Additions|Technical Processing Overview v1.5 Additions]] - Sensor presets and fisheye correction

---

*Document Version: 1.1*  
*Last Updated: 2025-12-02*  
*Software Version: 1.5.3*
