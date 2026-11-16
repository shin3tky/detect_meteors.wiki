# Technical Terminology and Notation

[[日本語|Technical Terminology (日本語)]]

This glossary defines the terminology used in the English and Japanese technical walkthroughs for v1.6.13. API names, configuration keys, CLI options, and existing page URLs retain their original spelling. Prose distinguishes measured quantities, heuristic estimates, candidate decisions, and astronomical identification.

## Image Processing and Optics

| English term | Japanese term | Definition in this project |
| --- | --- | --- |
| frame | フレーム | One exposure image. A frame pair contains the current and preceding images. |
| frame differencing | フレーム間差分 | Temporal change computed between adjacent frames. Absolute frame differencing uses the magnitude and discards the sign. |
| analysis image | 解析画像 | The loader output used for detection; by default, a single-channel `uint16` array after 2×2 block averaging. |
| binning (block averaging) | ビニング（ブロック平均化） | Software averaging followed by spatial subsampling, distinct from on-sensor charge binning and demosaicing. |
| pixel value | 画素値 | The numerical sample value. An uncalibrated RAW block average is not a photometric luminance measurement. |
| binary mask | 二値マスク | A `uint8` array with background 0 and foreground 255. |
| region of interest (ROI) | 関心領域（ROI） | The region included in detection, represented by a mask or polygon. |
| structuring element | 構造要素 | The set defining a morphological operation; the default opening uses a 3×3 square. |
| erosion / dilation | 収縮／膨張 | The morphological operations denoted by $\ominus$ and $\oplus$. |
| morphological opening | オープニング | Erosion followed by dilation with the same structuring element. |
| probabilistic Hough transform | 確率的ハフ変換 | `HoughLinesP` applied directly to the processed binary mask to extract line segments. |
| Hough segment-length score | ハフ線分スコア | $S$, the sum of all returned segment lengths in the ROI, in pixels. Overlapping segments can contribute repeatedly. It is not a probability, intensity, or single-trail length. |
| external contour | 外部輪郭 | An outer boundary returned by `RETR_EXTERNAL`. |
| contour area | 輪郭面積 | Polygon area from `contourArea`, in px², distinct from foreground-pixel count. |
| minimum-area enclosing rectangle | 最小面積外接矩形 | The rectangle returned by `minAreaRect`; its orientation is unrestricted. |
| aspect ratio | アスペクト比 | For nonzero rectangle sides, longer side divided by `max(shorter side, 1)` in image coordinates. The one-pixel floor is part of this implementation. |
| pixel pitch | 画素ピッチ | Physical sampling interval on the sensor, in μm. Presets are representative values. |
| actual / 35 mm-equivalent focal length | 実焦点距離／35mm判換算焦点距離 | Distinct quantities. The implementation uses the equivalent value in its NPF calculation. |
| rectilinear (gnomonic) projection | 心射影（直線保持射影） | The ideal lens mapping $r=f\tan\theta$. |
| equisolid-angle projection | 等立体角射影 | The ideal fisheye mapping $r=2f\sin(\theta/2)$. |
| angular-to-image scale | 角度に対する像面スケール | Image displacement per angular increment, with units such as mm/rad or px/degree. Radial and tangential scales can differ. |
| stellar image displacement / trail-length proxy | 恒星像の変位／恒星像移動長の代理指標 | Approximate image motion accumulated during exposure; the implementation's scalar proxy is not a calibrated local trajectory. |
| NPF exposure ratio (overshoot factor) | NPF 露光時間比（超過係数） | Actual exposure divided by NPF-recommended exposure; it can be less than one. |

## Decisions, Evaluation, and Software Architecture

| English term | Japanese term | Definition in this project |
| --- | --- | --- |
| candidate decision | 候補判定 | Acceptance of a frame pair by detector thresholds, distinct from identifying a meteor. |
| missed meteor / false negative | 流星の見逃し／偽陰性 | A labeled meteor not recovered. Frame-level acceptance alone does not establish object-level recovery. |
| false positive | 偽陽性 | A positive decision for a labeled negative at a specified evaluation unit. Additional candidates are not automatically false positives. |
| precision / recall | 適合率／再現率 | $TP/(TP+FP)$ and $TP/(TP+FN)$ respectively, requiring reference labels and an explicit frame/object evaluation unit. |
| false-positive rate | 偽陽性率 | $FP/(FP+TN)$, requiring labeled negatives; it differs from $1-\mathrm{precision}$. |
| measurement / decision threshold | 計測／判定閾値 | Measurements depend on preprocessing/Hough settings. Area, aspect-ratio, and score thresholds can be reevaluated on unchanged measurements. |
| startup parameter estimation | 起動時パラメータ推定 | Initial heuristic settings from image samples or metadata via `--auto-params`. No objective function is optimized. |
| budget-constrained parameter search | 計算予算付きパラメータ探索 | Finite proposal exploration via `--tune-params`, subject to search bounds and work limits. It does not establish global optimality. |
| baseline / proposal | 基準設定／調整案 | Current effective settings and an explicitly returned alternative. Neither is applied by export alone. |
| known-positive frame | 既知正例フレーム | A user-labeled frame supplied with `--known-meteor`, rather than a candidate inferred from progress. |
| aircraft-likeness score | 航空機らしさスコア | The heuristic weighted score stored under `extras["aircraft"]["likelihood"]`. The retained key does not imply a statistical likelihood function or calibrated posterior probability. |
| data contract | データ契約 | The interface agreement covering fields, types, meanings, and schema version. |
| schema normalization | スキーマの正規化 | Validation/conversion of versioned context/result records; distinct from pixel-value normalization. |
| pipeline configuration file version | パイプライン設定ファイルの形式バージョン | Top-level `schema_version` in pipeline YAML or JSON. Since v1.6.12, the CLI reads explicit version 1 and unversioned files. Plugin payloads, progress files, and reports have independent versions. |
| pixel-value normalization | 画素値の正規化 | Scaling sample values, for example the RAW loader's optional `float32` output in [0,1]. |
| discovery / name resolution / instantiation | 探索／名前解決／インスタンス生成 | Finding plugin classes, selecting a class by name, and constructing a configured instance. |
| pipeline hook / output lifecycle callback | パイプラインフック／出力ライフサイクルコールバック | An independently registered hook plugin versus a method on the selected output handler. |
| main process / worker process | メインプロセス／ワーカプロセス | Process placement; hook instance lifetime is a separate property and can be per batch. |
| metrics / extras | 計測・診断指標／拡張情報 | Existing fields for defined diagnostics and plugin-specific data. Meaning and units must match for comparison. |
| analysis bundle / session configuration | 解析結果一式／セッション設定 | Saved JSON/PNG evidence and, if explicitly selected, a `PipelineConfig` in `session.yaml`. |

## Notation and Editorial Conventions

- $A_c$ is contour polygon area in px²; $R_c$ is the dimensionless rectangle ratio; $S$ is the Hough segment-length score in px. Thresholds use `min_area`, `min_aspect_ratio`, and `min_line_score` respectively.
- Candidate acceptance requires $S\ge S_{\min}$ and at least one contour with both $A_c>A_{\min}$ and $R_c>R_{\min}$. These strict/inclusive boundaries are deliberate.
- Spatial quantities refer to the loaded analysis image unless metadata resolution is explicitly specified. Metadata-based NPF estimates can use a different resolution.
- Describe NPF/EXIF startup settings as estimation or heuristics. Reserve optimization claims for an explicitly defined objective, search domain, and optimality evidence.
- Existing figures are schematic; accompanying equations and numbered notes define the operations and units.
- Japanese prose uses センサ, ローダ, ハンドラ, フィルタ, and ワーカ consistently. Literal identifiers and quoted source text retain their spelling.

---

Last reviewed: 2026-11-16 · Software version: 1.6.13
