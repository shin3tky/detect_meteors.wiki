# 技術用語・記号の統一規約

[[English|Technical Terminology]]

本ページでは、v1.6.13 の日英技術解説で使う用語と記号を定義します。計測値と経験的な推定値、候補の採否と天文学的な同定を区別して説明します。API 名、設定キー、CLI オプション、既存ページの URL は、対応関係が変わらないよう元の綴りを使います。

## 画像処理・光学

| 日本語 | English | 本プロジェクトでの意味 |
| --- | --- | --- |
| フレーム | frame | 1回の露光で得た画像。画像ペアは現在フレームと直前フレームからなる。 |
| フレーム間差分 | frame differencing | 隣接フレーム間の時間的変化。絶対値差分では符号を保持しない。 |
| 解析画像 | analysis image | 検出に用いるローダ出力。標準では2×2ブロック平均化後の単一チャネル `uint16` 配列。 |
| ビニング（ブロック平均化） | binning (block averaging) | ソフトウェア上の平均化と空間的間引き。センサ上の電荷加算やデモザイクとは区別する。 |
| 画素値 | pixel value | 数値としての標本値。未校正の RAW 平均値を測光量としての輝度と同一視しない。 |
| 二値マスク | binary mask | 背景を0、前景を255とする `uint8` 配列。 |
| 関心領域（ROI） | region of interest (ROI) | 検出対象に含める領域。マスクまたは多角形で表す。 |
| 構造要素 | structuring element | モルフォロジー演算を規定する集合。標準のオープニングでは3×3正方形。 |
| 収縮／膨張 | erosion / dilation | それぞれ $\ominus$、$`\oplus`$ で表すモルフォロジー演算。 |
| オープニング | morphological opening | 同じ構造要素による収縮と膨張を、この順に適用する演算。 |
| 確率的ハフ変換 | probabilistic Hough transform | 処理後の二値マスクに `HoughLinesP` を直接適用し、線分を抽出する処理。 |
| ハフ線分スコア | Hough segment-length score | ROI 内の全検出線分長の総和 $S$。単位は px。重なる線分も重複加算され、確率・画素値の強度・単一光跡の長さを表さない。 |
| 外部輪郭 | external contour | `RETR_EXTERNAL` で取得する外側の境界。 |
| 輪郭面積 | contour area | `contourArea` による多角形面積（px²）。前景画素数とは異なる。 |
| 最小面積外接矩形 | minimum-area enclosing rectangle | `minAreaRect` が返す、回転角を制限しない外接矩形。 |
| アスペクト比 | aspect ratio | 辺長がともに非ゼロの矩形について、長辺を `max(短辺, 1)` で除した値。本実装では、分母となる短辺の下限を1画素とする。 |
| 画素ピッチ | pixel pitch | センサ上の物理的な標本間隔（μm）。プリセットは代表値。 |
| 実焦点距離／35mm判換算焦点距離 | actual / 35 mm-equivalent focal length | 両者を混同せずに扱う。本実装の NPF 計算には換算焦点距離を使う。 |
| 心射影（直線保持射影） | rectilinear (gnomonic) projection | 理想レンズの写像 $r=f\tan\theta$。 |
| 等立体角射影 | equisolid-angle projection | 理想魚眼レンズの写像 $r=2f\sin(\theta/2)$。 |
| 角度に対する像面スケール | angular-to-image scale | 単位角変位に対する像面変位。単位例は mm/rad、px/度。半径方向と接線方向で異なり得る。 |
| 恒星像の変位／恒星像移動長の代理指標 | stellar image displacement / trail-length proxy | 露光中の画像上の移動量の近似。実装では単一の値で近似し、画面内の位置ごとに校正した軌跡は求めない。 |
| NPF 露光時間比（超過係数） | NPF exposure ratio (overshoot factor) | 実露光時間を NPF 推奨露光時間で除した値。1未満も取り得る。 |

## 判定・評価・ソフトウェアアーキテクチャ

| 日本語 | English | 本プロジェクトでの意味 |
| --- | --- | --- |
| 候補判定 | candidate decision | 閾値に基づく画像ペアの採否判定。流星の同定とは区別する。 |
| 流星の見逃し／偽陰性 | missed meteor / false negative | 正例としてラベルを付けた流星を検出できないこと。フレーム単位の採用だけでは物体単位の検出を確認できない。 |
| 偽陽性 | false positive | 評価単位を定めたうえで、正解が陰性の対象を陽性と判定すること。追加候補を一律に偽陽性とは扱わない。 |
| 適合率／再現率 | precision / recall | それぞれ $TP/(TP+FP)$、$`TP/(TP+FN)`$。正解ラベルと、フレーム単位・物体単位などの評価単位を要する。 |
| 偽陽性率 | false-positive rate | $FP/(FP+TN)$。陰性ラベルを要し、$`1-\mathrm{precision}`$ とは異なる。 |
| 計測／判定閾値 | measurement / decision threshold | 計測は前処理・ハフ変換設定に依存する。面積・アスペクト比・スコアの判定閾値だけなら、同じ計測値で再評価できる。 |
| 起動時パラメータ推定 | startup parameter estimation | `--auto-params` による、画像標本またはメタデータを使った初期設定の経験的推定。目的関数の最適化は行わない。 |
| 計算予算付きパラメータ探索 | budget-constrained parameter search | `--tune-params` による、探索範囲と実行回数を制限した有限探索。大域的最適性は保証しない。 |
| 基準設定／調整案 | baseline / proposal | 現在の実効設定と、明示的に返された代替設定。保存だけでは適用されない。 |
| 既知正例フレーム | known-positive frame | `--known-meteor` で利用者が指定したラベル付き画像。進捗の候補一覧から自動推定しない。 |
| 航空機らしさスコア | aircraft-likeness score | `extras["aircraft"]["likelihood"]` に格納する経験的な加重スコア。キー名は likelihood だが、統計的な尤度関数や校正済みの事後確率ではない。 |
| データ契約 | data contract | フィールド・型・意味・スキーマバージョンについてのインターフェース上の取り決め。 |
| スキーマの正規化 | schema normalization | バージョン付きコンテキスト・結果の検証と変換。画素値の正規化とは区別する。 |
| パイプライン設定ファイルの形式バージョン | pipeline configuration file version | パイプラインの YAML／JSON の最上位に置く `schema_version`。1.6.12 以降では形式のバージョン1を明示したファイルと、版を省略したファイルを読み込める。プラグイン間のデータ、進捗ファイル、解析レポートは独立して版を管理する。 |
| 画素値の正規化 | pixel-value normalization | 標本値のスケーリング。RAW ローダでは、指定により画素値を [0,1] の `float32` に変換する。 |
| 探索／名前解決／インスタンス生成 | discovery / name resolution / instantiation | プラグインクラスの発見、名前によるクラスの選択、設定を渡したインスタンスの生成。 |
| パイプラインフック／出力ライフサイクルコールバック | pipeline hook / output lifecycle callback | 独立登録されたフックプラグインと、選択済み出力ハンドラのメソッド。 |
| メインプロセス／ワーカプロセス | main process / worker process | 実行プロセスの区別。実行プロセスとは別に、インスタンスがバッチをまたいで存続するかを確認する。 |
| 計測・診断指標／拡張情報 | metrics / extras | 定義された診断値とプラグイン固有データを格納する既存フィールド。比較には意味と単位の一致を要する。 |
| 解析結果一式／セッション設定 | analysis bundle / session configuration | JSON・PNG の解析記録と、明示選択時のみ生成する `session.yaml` の `PipelineConfig`。 |

## 記号と表記規約

- $A_c$ は輪郭多角形面積（px²）、$`R_c`$ は無次元の外接矩形比、$`S`$ はハフ線分スコア（px）です。対応する閾値キーは `min_area`、`min_aspect_ratio`、`min_line_score` です。
- 候補条件は $S\ge S_{\min}$ と、少なくとも一つの輪郭について $A_c>A_{\min}$ かつ $R_c>R_{\min}$ です。厳密不等号と等号を含む不等号を区別します。
- 空間量は、メタデータ解像度を明記した場合を除き、読み込み後の解析画像を基準にします。NPF 系の推定では別の解像度を参照する場合があります。
- NPF・EXIF による起動時設定は「推定」「経験則」と記述します。「最適化」を主張する場合は目的関数、探索領域、最適性の根拠を明示します。
- 既存図は模式図であり、処理と単位は本文の数式・番号付き説明で定義します。
- カタカナは「センサ」「ローダ」「ハンドラ」「フィルタ」「ワーカ」に統一します。識別子や引用したソース文字列の綴りは保持します。

---

最終確認: 2026-11-16 · 対象ソフトウェア: 1.6.13
