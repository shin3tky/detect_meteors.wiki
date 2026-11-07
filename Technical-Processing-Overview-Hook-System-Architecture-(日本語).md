# 画像処理アルゴリズム概説: フックアーキテクチャ

[[English|Technical Processing Overview Hook System Architecture]]

用語と記号は [[技術用語集|Technical Terminology (日本語)]] に従います。コード識別子と既存ページの URL は従来の表記を保持します。

図は処理を概念的に示す模式図です。各番号に対応する本文で、演算、数値、適用条件を定義します。

## 拡張と ML 統合に向けた検出器契約の発展

### 概要

v1.6.1で入力・結果の dataclass、`ImageLike`、診断、スキーマバージョンを導入しました。v1.6.4で出力ライフサイクル、v1.6.6でレジストリ管理のパイプラインフック、v1.6.10で軽量な順序付き結果フックと航空機の注釈を追加しました。このページでは、マルチプロセスと互換性の制約を含め、設計と現行の実行規約を説明します。開発ツールは v1.6.0で uv/Ruff へ移行し、v1.6.8で ty を追加しました。

## 目次

1. [問題設定](#section-1)
2. [設計上の選択](#section-2)
3. [契約の仕様](#section-3)
4. [変更前後の比較](#section-4)
5. [ImageLike と型変換](#section-5)
6. [互換性](#section-6)
7. [実装例](#section-7)
8. [フック構成](#section-8)
9. [まとめ](#section-9)

[参考資料](#references) · [文書の版](#document-version)

<a id="section-1"></a>

## 1. 問題設定

### 1.1 v1.5の検出器 API の制約

以前の呼び出しは現在画像、前画像、ROI、平坦なパラメータ辞書を渡し、5要素のタプルを返していました。入力の追加は引数変更を必要とし、呼び出し側はタプルの順序に依存し、診断用の共通コンテナもありませんでした。NumPy を前提にした契約は、テンソルを直接使う場合も複雑にしていました。

### 1.2 v1.6の設計目標

名前付きの入力・結果フィールドを使い、メタデータが増えてもメソッドの引数を安定させます。画像の明示的変換、名前空間付き設定、任意の診断、必要なスキーマコンバータを提供します。移行を助ける仕組みですが、任意の旧実装を自動的に互換にするものではありません。

<a id="section-2"></a>

## 2. 設計上の選択

### 2.1 dataclass を選ぶ理由

dataclass は標準ライブラリでフィールド、初期化、既定値、メソッドを扱え、検証モデルの依存を必須にしません。TypedDict は辞書の静的構造に有用で、Pydantic は実行時検証を追加します。NamedTuple もメソッドと既定値を持てますが、今回の変更され得る可変契約にはタプル形式が扱いにくいと考えられます。dataclass 自体は実行時にフィールド型を強制しません。

### 2.2 単一の入力オブジェクトと複数引数

`detect(context)` から画像、ROI、設定、メタデータを名前で参照できます。任意フィールドを加えても検出器の引数は変えずに済みますが、呼び出し側とコンバータの生成方法には互換性が必要です。パイプラインのメタデータは `current` と `previous` の下にあり、ファイル・画像インデックスの項目を並列に持ちます。現在画像の EXIF は供給されていれば `context.metadata["current"]` から参照します。

### 2.3 ImageLike の Union 型

![図1. 対応するプラグイン間では画像型を直接渡せる](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-23.png)

**図1. 対応するプラグイン間では画像型を直接渡せる**

**1 — 往復変換。** Tensor→NumPy→Tensor→NumPy は不要なコピーやデバイス間移動を伴い得ます。

**2 — 互換性のある組み合わせ。** `ImageLike` により互換性のあるテンソルローダと検出器は画像表現を直接渡せます。ただし shape・dtype・チャネル順・デバイスの合意は必要です。

**3 — NumPy への橋渡し。** OpenCV 検出器の `ensure_numpy()` は、テンソルに `detach().cpu().numpy()`、PIL 画像に `np.array(image)` を適用し、NumPy 配列はそのまま使います。

`ImageLike` は NumPy 配列、任意の PyTorch テンソル、PIL 画像を表します。対応するローダと検出器の組み合わせならテンソルを直接渡せますが、コピー不要や GPU 対応を自動保証するものではありません。標準検出器は NumPy へ変換して OpenCV を使います。dtype、形状、チャネル順、値域、デバイスはプラグイン契約で定める必要があります。

### 2.4 スキーマのバージョン管理

契約は`schema_version`（現行値1） を持ちます。正規化処理は現在のレコードをそのまま返すか、別の版に登録されたコンバータを呼びます。未登録の版は失敗し、コンバータは現在の版を返す必要があります。版のタグは管理された移行を可能にしますが、それ自体が変換を実装したり、任意の将来版との互換性を保証したりするわけではありません。

### 2.5 metrics と extras の分担

![図2. 診断情報とプラグイン固有の注釈](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-24.png)

**図2. 診断情報とプラグイン固有の注釈**

**1 — Metrics。** 例は `duration_ms: 12.5`、`num_contours: 3`、`mask_area: 240` です。定義と単位が一致する場合だけ比較します。

**2 — Extras。** 特徴マップ、検出器固有の信頼度、航空機注釈など任意のプラグインデータで、普遍的な比較可能性はありません。

**3 — ハフ変換の意味。** `hough_votes` は累積投票ではなく返された線分の数です。ハフ線分スコアは線分長の合計で、校正された確率ではありません。

`metrics` はミリ秒の処理時間、輪郭数、マスク面積など、意味を共有する診断情報を持ちます。`extras` はプラグイン固有の特徴とフックの注釈を持ちます。検出器間の比較には、単位と定義の一致が引き続き必要です。Hough 検出器の `hough_votes` は返された線分数で、投票空間の票数ではありません。従来のキー名と意味を混同しないでください。

<a id="section-3"></a>

## 3. 契約の仕様

### 3.1 DetectionContext

```python
from meteor_core.schema import DetectionContext, DetectionParams, RuntimeParams

runtime = RuntimeParams(
    global_params=DetectionParams().to_dict(),
    detector={"hough": {}},
)

def make_context(current, previous, roi_mask):
    return DetectionContext(
        current_image=current, previous_image=previous, roi_mask=roi_mask,
        runtime_params=runtime,
        metadata={"current": {}, "previous": {}},
    )
```

標準 RAW 経路はビニング後の `uint16` を供給し、契約が本質的に8ビットのグレースケールであるわけではありません。`runtime_params` は `RuntimeParams` または辞書を受け付けます。`metadata` は必須ですが空辞書でも構いません。

### 3.2 DetectionResult

必須項目は `is_candidate`、`score`、`lines`、`aspect_ratio`、`debug_image`（`None` 可）です。`extras` と `metrics` の既定値は個別の辞書で、スキーマ版の既定は1です。スコアは検出器ごとに定義され、Hough 検出器のスコアは信頼度ではなく線分長の合計です。`to_dict()` はデバッグ画像を省きますが、metrics/extras は保持し、そこに JSON 非対応のオブジェクトが入ることもあります。JSON 互換性は作成者が確保してください。

### 3.3 runtime_params の名前空間

```python
runtime_params = {
    "global": {"diff_threshold": 8, "min_area": 10},
    "detector": {"example": {"custom_threshold": 0.8}},
}
```

`split_runtime_params()` は全体の辞書と現在のプラグインの辞書を返します。統合方法は検出器が決め、Hough 検出器はプラグイン設定で全体の同名キーを上書きします。平坦なハフキーと対応する `hough` 内のキーを読めますが、検出器が要求する設定一式を指定する必要があります。

<a id="section-4"></a>

## 4. 変更前後の比較

### 4.1 検出器の実装

![図3. 位置引数から名前付きの入力と結果へ](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-25.png)

**図3. 位置引数から名前付きの入力と結果へ**

**1 — v1.5.x の形。** `detect(current, previous, roi, params)` は四つの位置引数を受け、`(flag, score, lines, aspect, debug)` を返します。

**2 — 現在の契約。** `detect(DetectionContext)` は画像・ROI・実行パラメータ・メタデータ・スキーマ版を運びます。`DetectionResult` は名前付きフィールド・metrics・extras・スキーマ版を返します。古い実装には更新または明示的なアダプターが必要です。

以前の呼び出し側は4つの入力を位置引数で渡してタプルを展開していました。現在の実装は `DetectionContext` を受け、実行時設定を分け、必要なら画像を変換して `DetectionResult` を返します。引数を増やさずに、任意のメタデータと診断を加えられます。完全な例は第7節を参照してください。

### 4.2 主な違い

| 項目 | 旧契約 | 現行契約 |
| --- | --- | --- |
| 入力 | 4つの位置引数 | 1つのコンテキスト |
| 出力 | 5要素のタプル | 名前付き結果 |
| 画像 | NumPy を前提 | 明示された ImageLike の型 |
| 設定 | 平坦な辞書 | 全体 / プラグインの名前空間 |
| メタデータ | 共通の格納先なし | コンテキストの metadata |
| 診断 | 個別の実装 | metrics/extras |
| 版管理 | スキーマタグなし | バージョン付き契約 |

<a id="section-5"></a>

## 5. ImageLike と型変換

### 5.1 ensure_numpy

`ensure_numpy()` は NumPy 配列をそのまま返し、PIL 画像を `np.array` で、PyTorch があればテンソルを `detach().cpu().numpy()` で変換します。未対応型は `TypeError` になります。GPU テンソルは CPU 転送が必要で、チャネル配置、dtype、連続性は自動で揃えません。`ensure_tensor()` にも PyTorch と対応する入力が必要です。

### 5.2 型の選び方

OpenCV には NumPy、対応するテンソル検出器にはテンソル、画像 I/O が便利な場合は PIL を使います。双方が形状とデバイスを共有すれば、テンソルの直接受け渡しで不要な形式変換を減らせます。ただしモデル固有の前処理やプロセス間転送のコストは残ります。

<a id="section-6"></a>

## 6. 互換性

### 6.1 移行方法

![図4. 旧形式の呼び出しと旧実装を区別して移行](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-26.png)

**図4. 旧形式の呼び出しと旧実装を区別して移行**

**1 — 古い形の呼び出し。** `detect_legacy(current, previous, mask, params)` は新契約の検出器向けに context を作り、`DetectionResult` を返して非推奨警告を記録します。

**2 — 現在の呼び出し側。** `DetectionContext` を作り `detect(context)` を呼び、`is_candidate`・`score`・`lines` を名前で読みます。

**3 — メタデータと診断。** 指定された current/previous の入れ子メタデータ、`metrics`、プラグイン固有の `extras` を使います。四引数の `detect` を実装したままのサブクラスは自動変換されず、更新またはラップが必要です。

`detect_legacy(current, previous, mask, params)` は旧形式の**呼び出し**を新契約の検出器へ適応し、非推奨警告を記録して `DetectionResult` を返します。自身の `detect()` が4引数やタプル戻り値のままの旧派生クラスを包むものではありません。そのような実装は、現行パイプラインで使う前に更新または明示的なアダプターが必要です。まずコンテキスト契約へ移行し、その後メタデータや診断を追加してください。

### 6.2 BaseDetector のヘルパー

`build_runtime_params()` は平坦な設定を `global` と現在の検出器の名前空間に包み、または `RuntimeParams` を辞書へ変換します。`split_runtime_params()` は全体設定として平坦な辞書も受け付け、不正な名前空間の型は拒否します。各検出器で独自の設定構造を作ることを避けられます。

<a id="section-7"></a>

## 7. 実装例

この最小検出器は、現行契約、設定型、ABC の両メソッド、設定の統合、診断を実装した完全な例です。判定はハフ線分スコアだけを使い、標準検出器の面積・アスペクト比条件を再現するものではありません。NumPy に変換可能な2次元画像と、対応する閾値を渡してください。

```python
from dataclasses import dataclass
import time
import cv2
import numpy as np
from meteor_core.detectors.base import DataclassDetector
from meteor_core.schema import DetectionContext, DetectionResult
from meteor_core.utils import ensure_numpy

@dataclass
class ExampleConfig:
    pass

class ExampleDetector(DataclassDetector[ExampleConfig]):
    plugin_name = "example"
    ConfigType = ExampleConfig

    def compute_line_score(self, mask, hough_params):
        found = cv2.HoughLinesP(
            mask, 1, np.pi / 180, hough_params["threshold"],
            minLineLength=hough_params["min_line_length"],
            maxLineGap=hough_params["max_line_gap"],
        )
        lines = [] if found is None else [
            tuple(int(v) for v in line) for line in found.reshape(-1, 4)
        ]
        score = sum(float(np.hypot(x2-x1, y2-y1)) for x1,y1,x2,y2 in lines)
        return score, lines

    def detect(self, context: DetectionContext) -> DetectionResult:
        start = time.perf_counter()
        current = ensure_numpy(context.current_image)
        previous = ensure_numpy(context.previous_image)
        roi = ensure_numpy(context.roi_mask)
        if current.ndim != 2 or current.shape != previous.shape:
            raise ValueError("Expected equally sized grayscale images")
        if roi.shape != current.shape:
            raise ValueError("ROI must match image shape")
        global_params, local = self.split_runtime_params(context.runtime_params)
        params = {**global_params, **local}
        diff = cv2.absdiff(current, previous)
        _, mask = cv2.threshold(diff, params.get("diff_threshold", 8), 255, cv2.THRESH_BINARY)
        mask = cv2.bitwise_and(mask.astype(np.uint8), roi.astype(np.uint8))
        score, lines = self.compute_line_score(mask, {
            "threshold": params.get("hough_threshold", 10),
            "min_line_length": params.get("hough_min_line_length", 15),
            "max_line_gap": params.get("hough_max_line_gap", 5),
        })
        candidate = score >= params.get("min_line_score", 80)
        return DetectionResult(
            is_candidate=candidate, score=score, lines=lines, aspect_ratio=0.0,
            debug_image=cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR) if candidate else None,
            extras={"algorithm": "example_hough"},
            metrics={
                "duration_ms": (time.perf_counter()-start)*1000,
                "mask_area": int(np.count_nonzero(mask)),
                "num_segments": len(lines),
            },
        )
```

<a id="section-8"></a>

## 8. フック構成（v1.6.4 / v1.6.6）

現行パイプラインには、以下で説明する v1.6.10 の順序付きフックも含まれます。

### 8.1 問題設定

ファイルの選別、画像変換、結果の観測、出力の報告のために、検出器やハンドラ全体を置き換える必要がないようにします。所定のフック境界から該当するデータ契約へアクセスし、主な処理順を保ちます。

### 8.2 設計目標

フックは任意、探索可能、順序付き、設定可能です。変換フックは更新したデータを、観測フックは `None` を返します。マルチプロセスはインスタンスの所在と状態の共有に影響します。エラー方針は設定可能で、既定は黙って続行せず例外を送出します。

### 8.3 フック構成の概要

![図5. メインとワーカの境界を含むフックの流れ](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-05.png)

**図5. メインとワーカの境界を含むフックの流れ**

**1 — メインプロセスの準備。** `on_file_found` が発見したファイルを採用・除外し、ROI とパラメータを準備します。

**2 — ペア処理。** ワーカが二つの `InputContext` を読み込み・スキーマの正規化し、`on_image_loaded`、`DetectionContext` の構築、検出、`DetectionResult` の正規化、`on_detection_complete` の順に進みます。

**3 — メインプロセスの出力。** 返された全結果に `on_detection_result` を実行します。候補は `save_candidate`、`on_output_saved`、`on_candidate_detected` に進み、非候補は保存を省略します。ペアの進捗を記録します。

**4 — バッチ完了。** 完了バッチ内を `frame_index` 順に並べ、`on_batch_results_sorted`、`on_batch_complete` を実行します。並列バッチは完了順に到着します。

**5 — 呼び出し終了。** `on_pipeline_complete` の後、完了した全バッチを通して並べた最終リストに `on_all_detections_sorted` を実行します。保存後に航空機の extras を既存の候補詳細へ統合します。

**図の補足。** 呼び出し位置と順序。最初の ROI 用読み込みは別の準備段階で、起動時・標本の全読み込みがペア処理用フックを通る保証ではありません。

### 8.4 2種類のフック

パイプラインフックは独立して登録するプラグイン、出力ライフサイクルフックは選ばれたハンドラのメソッドです。どちらも結果を観測できますが、設定、実行プロセス、戻り値契約が異なります。

#### 8.4.1 パイプラインフック（v1.6.6）

![図6. 保存後の順序付き結果](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-28.png)

**図6. 保存後の順序付き結果**

**1 — 到着。** 並列バッチ B [5,6] が A [1,2] より先に到着し得ます。

**2 — 保存。** 並べ替えより前に出力と進捗を記録しています。各バッチ内を並べ、画像・ROI 配列を含まない `SortedDetection` を蓄積します。

**3 — 今回の呼び出しの並べ替え。** 今回の記録を [1,2,5,6] に並べます。非候補も含み、フレーム番号のない失敗ペアは除外します。

**4 — 注釈。** 候補ファイルと件数の記録後、`aircraft_trail` が extras に航空機らしさスコア・追跡 ID・判定根拠を追加します。再開時に前回の記録は再構築せず、Ctrl-C では最終解析を省略します。

| メソッド | 戻り値 / 目的 |
| --- | --- |
| `on_file_found(filepath)` | bool。正規化した絶対パスを採用・除外 |
| `on_image_loaded(InputContext)` | 読み込み・スキーマの正規化後の更新コンテキスト |
| `on_detection_complete(result, context)` | 更新したスキーマ正規化済み DetectionResult |
| `on_output_saved(OutputResult)` | None。保存省略を含むハンドラの結果を観測 |
| `on_batch_results_sorted(list[SortedDetection])` | 同じバッチ内順序の更新リスト（v1.6.10） |
| `on_all_detections_sorted(list[SortedDetection])` | 全体の画像順の更新リスト（v1.6.10） |

順序付きフックは出力・進捗記録後にメインプロセスで実行します。並列バッチは完了順に到着し、各バッチ内だけをソートします。逐次処理のバッチは1ペアです。最終ソートは今回処理した結果を対象にし、非候補も含めますが、画像インデックスのない失敗は除きます。再開時に以前の結果は再構成せず、Ctrl-C 時は最終分析を省きます。順序付きフックでは保存や候補数を覆そうとせず、`extras` に注釈を付けてください。組み込みの `aircraft_trail` は連続性に注釈を付けて候補判定を変えず、`likelihood_threshold` は現在未使用です。

#### 8.4.2 出力ハンドラフック（v1.6.4）

`on_detection_result(context_dict, result, filepath)` は候補保存前に実行します。辞書は画像・ROI 配列を省き、メタデータと実行時設定を含みます。`on_candidate_detected(filename, saved, score, aspect_ratio)` は保存と出力保存フックの後です。現在のパイプラインは `on_batch_complete()` と `on_pipeline_complete()` も呼び、予約メソッドだけではありません。例外にはパイプラインのフックエラー方針を適用します。

### 8.5 HookRegistry の設計

```python
from meteor_core.hooks import HookRegistry

names = HookRegistry.list_available()
hook = HookRegistry.create("aircraft_trail", {})
```

`register()` はプロセス内のクラス上書きを追加し、`discover()` は利用可能なクラスを探索します。どちらもパイプラインで全フックを自動有効化する操作ではありません。

#### 共通レジストリの理由

![図7. フックの探索とプロセス内の状態](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-29.png)

**図7. フックの探索とプロセス内の状態**

**1 — インストール済み。** エントリーポイントは `detect_meteors.hook` です。

**2 — ローカル。** `~/.detect_meteors/hook_plugins/*.py` を探索し、名前検索と設定から、選択した順序付きフックのインスタンスを生成します。

**3 — 実行時登録とプロセス。** `HookRegistry.register()` はプロセス内で有効です。並列ペアのフックはバッチ呼び出しごとにインスタンスと状態を持ち、出力・並べ替え結果のフックはメインプロセスで動きます。ワーカ探索は実行時登録の継承に依存できません。

エントリーポイント（`detect_meteors.hook`）、`~/.detect_meteors/hook_plugins/`、実行時上書きを、他のプラグインと同じ方式で検索します。並列処理では、実行時登録が起動したワーカへ継承されると期待せず、探索可能なクラスを使ってください。ペア処理フックの状態は各バッチ呼び出しの実行プロセス内にあり、最終順序付きフックがメインプロセスへ順序付きの全体像を提供します。

#### 実行プロセスとインスタンスの生存期間（v1.6.11）

| コールバック | 実行プロセス | インスタンスの生存期間 |
| --- | --- | --- |
| `on_file_found`、`on_all_detections_sorted` | メイン | 1回の実行内で共有。 |
| `on_image_loaded`、`on_detection_complete` | 逐次時はメイン、並列時はワーカ | `process_image_batch()` 呼び出しごとに生成し、そのバッチ内で共有。 |
| `on_output_saved`、`on_batch_results_sorted` | メイン | 1回の実行内で共有。ファイル選別・最終解析のインスタンスとは別。 |
| 出力ライフサイクルコールバック | メイン | パイプラインが保持する出力ハンドラ。 |

ワーカプロセスが再利用されても、ペア処理フックの状態は別バッチに引き継ぎません。逐次バッチは1ペアです。初期 ROI 選択や自動推定の標本読み込みは画像フックの対象ではありません。フックの構築・設定エラーは `warn` でも `MeteorConfigError` を送出します。

### 8.6 フックの設定

```python
from meteor_core.schema import PipelineConfig, DetectionParams, HookConfig

config = PipelineConfig(
    target_folder="./rawfiles", output_folder="./candidates",
    debug_folder="./debug_masks", params=DetectionParams(),
    hooks=[HookConfig(name="aircraft_trail", config={})],
    hook_error_mode="raise",
)
```

`None` や `[]` ならフックを呼びません。順序付きの名前・辞書を `HookConfig` に正規化します。エラーモードは `raise` と `warn` で、既定は `raise` です。設定ファイルでも同じ名前と設定を指定できます。

### 8.7 エラー方針

![図8. フックの失敗: 伝播するか、警告して続行するか](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-30.png)

**図8. フックの失敗: 伝播するか、警告して続行するか**

**1 — `raise`（既定）。** 失敗を `MeteorHookError` に包んで伝播させ、処理を停止します。

**2 — `warn`。** 警告を記録して続行します。失敗前の変更は巻き戻しません。この方針はパイプラインのプラグインフックと出力ライフサイクルメソッドに適用します。通知器は自身の通信失敗を捕捉することもありますが、変換・フィルタの失敗は結果の妥当性に影響し得ます。

`raise` はフック失敗を `MeteorHookError` に包んで伝播し、`warn` は警告して続行します。通知だけのフックは自身で例外を扱うことで結果を保護できます。必須の選別や変換では失敗の省略が結果を無効にすることもあるため、意図して方針を選んでください。`warn` は失敗前にフックが行った変更を巻き戻しません。

v1.6.11 では並列処理の候補保存・`OutputResult` 正規化の失敗について、元の例外を呼び出し元へ伝播するよう修正しました。`save_candidate()` はコールバックではないため、`warn` でも保存失敗を抑制せず、当該候補を処理済みに記録しません。検出器単体の解析・調整ではフックを実行せず、有効な設定があれば明示的な解除を要求します。[[見逃し解析とパラメータ調整|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]] も参照してください。

### 8.8 フック実装例

この例は設定型を宣言して `DataclassHook` に保存し、可変値の既定を安全に用意しています。ファイル名の選別とライフサイクルのログを行い、外部へ計測値は送信しません。ワーカからの探索にはフックディレクトリへ保存するか、エントリーポイントを宣言してください。任意の順序付き `extras` を組み込み進捗ライターが自動保存するわけではありません。現在の専用統合は候補詳細の `extras["aircraft"]` を対象にします。

```python
from dataclasses import dataclass, field
import logging
from meteor_core.hooks import DataclassHook

logger = logging.getLogger(__name__)

@dataclass
class TelemetryConfig:
    exclude_patterns: list[str] = field(default_factory=list)

class TelemetryHook(DataclassHook[TelemetryConfig]):
    plugin_name = "telemetry"
    ConfigType = TelemetryConfig

    def on_file_found(self, filepath):
        return not any(pattern in filepath for pattern in self.config.exclude_patterns)

    def on_image_loaded(self, context):
        logger.debug("Image loaded: %s", context.filepath)
        return context

    def on_detection_complete(self, result, context):
        logger.debug("Candidate=%s score=%.2f", result.is_candidate, result.score)
        return result

    def on_output_saved(self, result):
        logger.info("Output returned: saved=%s path=%s", result.saved, result.output_path)

    def on_all_detections_sorted(self, detections):
        for detection in detections:
            detection.extras["telemetry"] = {"observed": True}
        return detections
```

### 8.9 設計上の選択のまとめ

独立プラグインのフックとハンドラメソッドを分け、共通の方法で解決し、エラーの扱いを設定し、変換の戻り値契約を保ち、プロセスと状態の所在を明示します。保存後の順序付き分析は時間的な文脈を提供しますが、ペアごとの候補調整とはできることが異なります。

<a id="section-9"></a>

## 9. まとめ

### 検出器契約の発展（v1.6.1）

名前付き dataclass はメソッドの引数を安定させ、メタデータ、診断、版を保持します。画像変換は明示的で、スコアは検出器固有の意味を持ち、アダプターには定められた範囲があります。

### フックシステム（v1.6.4 / v1.6.6）

任意フックで選別、変換、観測、注釈を追加できます。v1.6.10の順序付き結果は、航空機の連続性への注釈を含め、今回の実行に対するメインプロセスの時間分析を可能にします。保存済み出力の置換や、再開前の履歴復元を行うものではありません。

<a id="references"></a>

## 参考資料

### 関連文書

- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]]
- [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]]

- [docs/PLUGIN_AUTHOR_GUIDE_ja.md](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/PLUGIN_AUTHOR_GUIDE_ja.md)
- [docs/RELEASE_NOTES_1.6_ja.md](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/RELEASE_NOTES_1.6_ja.md)
- [meteor_core/schema.py](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/schema.py)
- [meteor_core/pipeline.py](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/pipeline.py)
- [meteor_core/hooks/base.py](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/hooks/base.py)

### PLUGIN_AUTHOR_GUIDE のフック説明

ガイドには探索、ファイル・画像・結果・出力のフック、順序付き結果のフックがあります。旧版の節番号に依存せず、版を固定したガイドで実装の詳細を確認してください。

### 外部資料

- [Python dataclasses](https://docs.python.org/3/library/dataclasses.html)
- [PEP604: Union types](https://peps.python.org/pep-0604/)

<a id="document-version"></a>

## 文書の版

確認版: 2026-11-07、ソフトウェア1.6.11。

前のページ: [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]]

### 改訂履歴

| 版 | 変更 |
| --- | --- |
| 2025-12 | 検出器契約と初期フックの概要 |
| 2026-10-06 | ソース照合、契約・例の修正、順序付きフック、日本語版 |
| 2026-11-07 | 1.6.11 の保存例外、インスタンス生存期間、解析の適用範囲、日英用語の統一 |

---

最終確認: 2026-11-07 · 対象ソフトウェア: 1.6.11
