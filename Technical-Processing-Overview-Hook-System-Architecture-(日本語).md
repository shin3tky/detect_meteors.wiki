# 画像処理アルゴリズム概説: フックアーキテクチャ

[[English|Technical Processing Overview Hook System Architecture]]

用語・記号の定義は [[技術用語集|Technical Terminology (日本語)]] を参照してください。

図は処理の概略を示したものです。具体的な演算や数値、適用条件は、図の番号に対応する説明に記載しています。

## 検出器のデータ契約とフックの仕組み

### 概要

本ページでは、検出器が受け取るデータと返すデータの仕様、およびパイプラインに処理を追加するフックの仕組みを説明します。並列処理での実行場所や、旧 API から移行する際の制約も扱います。

入力・結果の dataclass、`ImageLike`、診断情報、スキーマバージョンは v1.6.1 で導入しました。その後、v1.6.4 で出力ライフサイクル、v1.6.6 でレジストリ管理のフック、v1.6.10 でフレーム順に並べた結果を扱うフックと航空機の注釈を追加しています。1.6.12 では、ワーカに選択済みのフッククラスを引き継ぎ、画像・検出結果・フレーム順の結果を扱うフックの戻り値を検証します。開発環境は v1.6.0 で uv/Ruff に移行し、v1.6.8 から ty を利用しています。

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

旧 API では、現在画像、直前画像、ROI、平坦なパラメータ辞書を渡し、5要素のタプルを受け取っていました。この方式では入力を増やすたびに引数を変更する必要があり、呼び出し側も戻り値の順序に依存します。診断情報を格納する共通の形式もありませんでした。また、NumPy を前提とするため、テンソルを直接扱う実装には使いにくい点がありました。

### 1.2 v1.6の設計目標

入力と結果を名前付きフィールドにまとめ、メタデータを追加しても検出器の引数を変えずに済むようにします。画像の型変換は明示的に行い、設定は名前空間で分け、必要に応じて診断情報とスキーマ変換を追加できます。ただし、旧実装を自動変換する仕組みではないため、移行時には API の対応が必要です。

<a id="section-2"></a>

## 2. 設計上の選択

### 2.1 dataclass を選ぶ理由

dataclass を使うと、標準ライブラリだけでフィールドや既定値を定義し、初期化処理を生成できます。メソッドも追加でき、検証モデル用の外部ライブラリを必須にせずに済みます。

TypedDict は辞書の構造を静的に記述する場合に適し、Pydantic は実行時の検証を加えたい場合に適しています。NamedTuple にも既定値やメソッドを定義できますが、内容を更新する今回のデータ構造には、タプルより dataclass が適しています。なお、dataclass 自体は実行時にフィールドの型を強制しません。

### 2.2 入力を一つのコンテキストにまとめる

`detect(context)` では、画像、ROI、設定、メタデータをそれぞれ名前で参照できます。省略可能なフィールドを増やしても検出器の引数を変えずに済みますが、オブジェクトを生成する呼び出し側やコンバータには互換性への配慮が必要です。

パイプラインのメタデータでは、現在画像と直前画像の情報を `current`、`previous` に格納し、ファイルや画像インデックスはそれらと同じ階層に置きます。現在画像の EXIF が渡されている場合は、`context.metadata["current"]` から参照します。

### 2.3 ImageLike で扱う画像形式

![図1. ローダと検出器の間での画像の受け渡し](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-23.png)

**図1. ローダと検出器の間での画像の受け渡し**

**1. 往復変換**　Tensor→NumPy→Tensor→NumPy は不要なコピーやデバイス間移動を伴い得ます。

**2. 互換性のある組み合わせ**　`ImageLike` により互換性のあるテンソルローダと検出器は画像表現を直接渡せます。ただし shape・dtype・チャネル順・デバイスの合意は必要です。

**3. NumPy への橋渡し**　OpenCV 検出器の `ensure_numpy()` は、テンソルに `detach().cpu().numpy()`、PIL 画像に `np.array(image)` を適用し、NumPy 配列はそのまま使います。

`ImageLike` は、NumPy 配列、PyTorch を利用する場合のテンソル、PIL 画像を表す型です。ローダと検出器の双方が同じ形式に対応していれば、テンソルのまま受け渡せます。ただし、コピーの省略や GPU 対応が自動で実現するわけではありません。標準検出器は NumPy 配列に変換して OpenCV を使います。dtype、形状、チャネル順、値域、デバイスは、プラグイン間で取り決めておく必要があります。

### 2.4 スキーマのバージョン管理

データ契約には `schema_version` があり、現行値は1です。正規化処理は、現行版ならそのまま返し、それ以外は登録済みコンバータを呼んで現行版に変換します。コンバータが未登録ならエラーになり、登録されていても戻り値は現行版でなければなりません。

バージョン番号は、変換が必要かどうかを判別するために使います。変換そのものは別途実装する必要があり、番号を付けるだけで将来の任意の版と互換になるわけではありません。

### 2.5 metrics と extras の分担

![図2. 診断情報とプラグイン固有の注釈](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-24.png)

**図2. 診断情報とプラグイン固有の注釈**

**1. Metrics**　例は `duration_ms: 12.5`、`num_contours: 3`、`mask_area: 240` です。定義と単位が一致する場合だけ比較します。

**2. Extras**　特徴マップ、検出器固有の信頼度、航空機注釈など任意のプラグインデータで、比較には項目の定義を揃える必要があります。

**3. ハフ変換の意味**　`hough_votes` は累積投票ではなく返された線分の数です。ハフ線分スコアは線分長の合計で、校正された確率ではありません。

`metrics` には、処理時間（ミリ秒）、輪郭数、マスク面積などの計測・診断値を格納します。`extras` は、プラグイン固有の特徴やフックが追加した注釈の格納先です。異なる検出器の値を比較する場合は、項目名だけでなく定義と単位も一致している必要があります。

Hough 検出器の `hough_votes` は、名前に反して累積投票数ではなく、検出した線分の本数です。既存のキー名は維持していますが、読み取り時はこの定義に従います。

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

標準 RAW ローダから渡される画像は、ビニング後の `uint16` 配列です。`DetectionContext` 自体が8ビットのグレースケールに限定されているわけではありません。`runtime_params` には `RuntimeParams` または辞書を指定します。`metadata` は必須項目ですが、空辞書でも構いません。

### 3.2 DetectionResult

必須項目は `is_candidate`、`score`、`lines`、`aspect_ratio`、`debug_image` で、`debug_image` には `None` も指定できます。`extras` と `metrics` はオブジェクトごとに別の空辞書で初期化し、スキーマバージョンの既定値は1です。スコアの意味は検出器ごとに異なり、Hough 検出器では信頼度ではなく線分長の総和を表します。

`to_dict()` はデバッグ画像を省きますが、metrics/extras はそのまま残します。JSON に変換できないオブジェクトが含まれる可能性もあるため、JSON として保存する場合は実装側で変換可能性を確認します。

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

**1. v1.5.x の形**　`detect(current, previous, roi, params)` は四つの位置引数を受け、`(flag, score, lines, aspect, debug)` を返します。

**2. 現在の契約**　`detect(DetectionContext)` は画像・ROI・実行パラメータ・メタデータ・スキーマ版を格納します。`DetectionResult` は名前付きフィールド・metrics・extras・スキーマ版を返します。古い実装には更新または明示的なアダプタが必要です。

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

OpenCV を使う検出器には NumPy 配列を渡し、テンソルを扱える検出器にはテンソルのまま渡すと、不要な変換を減らせます。PIL は画像の入出力を扱う場合に利用できます。いずれも、形状とデバイスの条件をローダと検出器で揃える必要があります。モデル固有の前処理やプロセス間転送のコストは、直接受け渡す場合にも残ります。

<a id="section-6"></a>

## 6. 互換性

### 6.1 移行方法

![図4. 旧形式の呼び出しに対応する補助メソッド](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-26.png)

**図4. 旧形式の呼び出しに対応する補助メソッド**

**1. 古い形の呼び出し**　`detect_legacy(current, previous, mask, params)` は新契約の検出器向けに context を作り、`DetectionResult` を返して非推奨警告を記録します。

**2. 現在の呼び出し側**　`DetectionContext` を作り `detect(context)` を呼び、`is_candidate`・`score`・`lines` を名前で読みます。

**3. メタデータと診断**　指定された current/previous の入れ子メタデータ、`metrics`、プラグイン固有の `extras` を使います。四引数の `detect` を実装したままのサブクラスは自動変換されず、更新またはラップが必要です。

`detect_legacy(current, previous, mask, params)` は、旧形式の引数から `DetectionContext` を作り、現行の検出器を呼び出すための補助メソッドです。戻り値は `DetectionResult` で、利用時には非推奨警告をログに記録します。

対応するのは旧形式の呼び出しであって、旧実装そのものではありません。4引数の `detect()` やタプル戻り値を使う派生クラスは、更新するか、明示的なアダプタで現行 API に合わせる必要があります。まずコンテキスト形式に移行し、その後にメタデータや診断情報を追加します。

### 6.2 BaseDetector のヘルパー

`build_runtime_params()` は、平坦な設定を `global` と検出器名の名前空間に整理し、`RuntimeParams` を渡した場合は辞書に変換します。`split_runtime_params()` は平坦な辞書も全体設定として受け付けますが、名前空間の値が不正な型なら拒否します。これらの補助メソッドを使うことで、検出器ごとに設定形式を変えずに済みます。

<a id="section-7"></a>

## 7. 実装例

以下は、検出器に必要な要素をまとめた最小限の実装例です。現行のデータ契約と設定型を使い、ABC の二つのメソッド、設定の統合、診断値の記録を実装しています。

例を簡潔にするため、判定にはハフ線分スコアだけを使います。標準検出器の面積・アスペクト比条件は含まれません。入力には、NumPy に変換できる2次元画像と、それに応じた閾値を指定してください。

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

ファイルの選別や画像変換、結果の確認、出力後の通知だけを追加するために、検出器やハンドラ全体を書き換えるのは手間がかかります。そこで、処理の決まった位置にフックを設け、その段階のデータを受け取れるようにしています。中心となる処理順はパイプライン側で管理します。

### 8.2 設計目標

フックは、探索で見つかったものの中から必要なものを選び、設定した順序で実行します。データを変換するフックは更新後の値を返し、結果を確認するだけのフックは `None` を返します。並列処理では、実行プロセスとインスタンスの生存期間によって状態を共有できる範囲が変わります。エラー時の動作は設定できますが、既定では例外を呼び出し元へ伝えます。

### 8.3 フック構成の概要

![図5. メインとワーカの境界を含むフックの流れ](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-05.png)

**図5. メインとワーカの境界を含むフックの流れ**

**1. 実行前の準備**　メインプロセスで `on_file_found` を呼び、読み込むファイルを選別します。その後、ROI とパラメータを準備します。

**2. 画像ペアの処理**　二つの画像を読み込み、`InputContext` のスキーマを正規化してから `on_image_loaded` を呼びます。続いて `DetectionContext` を構築して検出を行い、`DetectionResult` を正規化した後に `on_detection_complete` を呼びます。並列処理ではワーカ内で実行します。

**3. 結果の受け取りと保存**　メインプロセスで全結果に対して `on_detection_result` を呼びます。候補の場合は `save_candidate`、`on_output_saved`、`on_candidate_detected` の順に処理し、非候補では保存を省略します。最後に、そのペアの進捗を記録します。

**4. バッチ完了時の処理**　バッチ内の結果を `frame_index` 順に並べ、`on_batch_results_sorted`、`on_batch_complete` の順に呼びます。並列処理では、バッチの結果を受け取る順序は完了順です。

**5. 全体の終了処理**　`on_pipeline_complete` を呼んだ後、完了した全バッチの結果をフレーム順に並べて `on_all_detections_sorted` に渡します。航空機の拡張情報は、保存済みの候補詳細にこの段階で追記します。

**補足**　ここで示す画像フックは、画像ペアの検出処理で呼ばれます。初期 ROI の選択や自動推定用の標本読み込みは別の準備処理であり、同じフックを通るとは限りません。

### 8.4 2種類のフック

パイプラインフックは独立して登録するプラグイン、出力ライフサイクルフックは選ばれたハンドラのメソッドです。どちらも結果を観測できますが、設定、実行プロセス、戻り値契約が異なります。

#### 8.4.1 パイプラインフック（v1.6.6）

![図6. 保存済みの結果をフレーム順に並べた解析](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-28.png)

**図6. 保存済みの結果をフレーム順に並べた解析**

**1. 結果の受け取り**　並列処理では、バッチ B [5,6] の結果をバッチ A [1,2] より先に受け取る場合があります。

**2. 保存**　並べ替えより前に出力と進捗を記録しています。各バッチ内を並べ、画像・ROI 配列を含まない `SortedDetection` を蓄積します。

**3. 実行結果全体の並べ替え**　今回処理した結果を [1,2,5,6] の順に並べます。非候補も含めますが、フレーム番号を持たない失敗結果は除きます。

**4. 注釈**　候補ファイルと件数の記録後、`aircraft_trail` が extras に航空機らしさスコア・追跡 ID・判定根拠を追加します。再開時に前回の記録は再構築せず、Ctrl-C では最終解析を省略します。

| メソッド | 戻り値 / 目的 |
| --- | --- |
| `on_file_found(filepath)` | bool。正規化した絶対パスを採用・除外 |
| `on_image_loaded(InputContext)` | 更新した `InputContext` または対応する画像データ |
| `on_detection_complete(result, context)` | 正規化できる更新後の `DetectionResult` |
| `on_output_saved(OutputResult)` | None。保存省略を含むハンドラの結果を観測 |
| `on_batch_results_sorted(list[SortedDetection])` | バッチ内のフレーム順を保った更新リスト（v1.6.10） |
| `on_all_detections_sorted(list[SortedDetection])` | 全体のフレーム順に並べた更新リスト（v1.6.10） |

フレーム順の結果を扱うフックは、出力と進捗を記録した後、メインプロセスで実行します。並列処理ではバッチを完了順に受け取り、まず各バッチ内を並べます。逐次処理では1ペアを1バッチとして扱います。最後に全体を並べる対象は、今回の実行で処理した結果です。非候補も含めますが、画像インデックスのない失敗結果は除きます。

再開前の結果は復元せず、Ctrl-C で中断した場合は最終解析を省略します。この段階では候補ファイルと件数が既に記録されているため、フックではそれらを変更せず `extras` に注釈を加えます。組み込みの `aircraft_trail` も、軌跡の連続性に関する情報を付けるだけで候補判定は変えません。`likelihood_threshold` は現時点では使っていません。

#### 8.4.2 出力ハンドラフック（v1.6.4）

`on_detection_result(context_dict, result, filepath)` は候補を保存する前に呼ばれます。渡す辞書にはメタデータと実行時設定を含め、画像と ROI の配列は含めません。候補を保存し、出力保存フックを実行した後に、`on_candidate_detected(filename, saved, score, aspect_ratio)` を呼びます。`on_batch_complete()` と `on_pipeline_complete()` も、それぞれバッチと全体の終了時に実行します。これらのメソッド内の例外には、フックのエラー処理方針を適用します。

### 8.5 HookRegistry の設計

```python
from meteor_core.hooks import HookRegistry

names = HookRegistry.list_available()
hook = HookRegistry.create("aircraft_trail", {})
```

`register()` はプロセス内のクラス上書きを追加し、`discover()` は利用可能なクラスを探索します。どちらもパイプラインで全フックを自動有効化する操作ではありません。

#### 共通レジストリの理由

メインプロセスは、エントリーポイント `detect_meteors.hook`、`~/.detect_meteors/hook_plugins/` 内のファイル、実行時登録からフックのクラスを選びます。1.6.12 からは、`spawn` で起動したワーカも選択済みのクラスを使い、バッチごとにペア処理用のフックを生成します。実行時に登録したクラスをワーカで使うには、インポート可能である必要があります。詳細は [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]] を参照してください。

#### 実行プロセスとインスタンスの生存期間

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

![図7. フックのエラー処理](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-30.png)

**図7. フックのエラー処理**

**1. `raise`（既定）**　失敗を `MeteorHookError` に包んで伝播させ、処理を停止します。

**2. `warn`**　警告を記録し、最後に受け入れた値で続行します。フックが入力をその場で書き換えた場合、その変更は残ることがあります。

この方針はパイプラインフックと出力ライフサイクルコールバックの例外に適用します。1.6.12 からは、次のフックで戻り値が不正な場合にも適用します。

| フック | 受け付ける戻り値 |
| --- | --- |
| `on_image_loaded` | 正規化できる `InputContext`。中には対応する画像が必要です。従来どおり NumPy 配列、Pillow 画像、PyTorch テンソルを直接返すこともできます。 |
| `on_detection_complete` | スキーマバージョン1に正規化できる `DetectionResult`。 |
| `on_batch_results_sorted`、`on_all_detections_sorted` | スキーマバージョン1の `SortedDetection` だけを含むリスト。空リストも有効です。リストを返す際はフレーム順を保ちます。 |

フレーム順の結果について、パイプラインは各要素の型と版を検証し、順序はフック側で保ちます。検出器自体が互換性のない結果を返すと `MeteorDetectorCompatibilityError` で停止します。`on_detection_complete` の戻り値が不正な場合は `hook_error_mode` に従います。

v1.6.11 では並列処理の候補保存・`OutputResult` 正規化の失敗について、元の例外を呼び出し元へ伝播するよう修正しました。`save_candidate()` はコールバックではないため、`warn` でも保存失敗を抑制せず、当該候補を処理済みに記録しません。検出器単体の解析・調整ではフックを実行せず、有効なフック設定があれば、実行前に明示的に解除する必要があります。[[見逃し解析とパラメータ調整|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]] も参照してください。

### 8.8 フック実装例

以下の例では、`DataclassHook` に設定型を定義し、ファイル名による選別と各段階のログ記録を追加しています。可変値の既定値には `default_factory` を使います。外部への計測値送信は行いません。フック用ディレクトリに保存するか、エントリーポイントを定義するか、インポート可能なモジュールからクラスを登録します。

最終フックで加えた任意の `extras` が、すべて進捗ファイルに保存されるわけではありません。組み込みの進捗保存で専用の統合処理があるのは、候補詳細の `extras["aircraft"]` です。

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

### 8.9 フックを実装する際の要点

独立したフックプラグインと出力ハンドラのメソッドでは、登録方法も呼び出し位置も異なります。実装時は、返す値の規約に加え、実行プロセスと状態の共有範囲を明確にします。保存後にフレーム順で行う解析は、系列としての連続性を調べる用途に向いています。保存前のペア単位の候補調整とは、役割を分けて使います。

<a id="section-9"></a>

## 9. まとめ

### 検出器のデータ契約（v1.6.1）

入力と結果を dataclass にまとめることで、メソッドの引数を増やさずにメタデータや診断情報、スキーマバージョンを追加できます。画像の型変換は明示的に行い、スコアの意味は検出器ごとに定めます。旧 API からの移行には補助メソッドを使えますが、その適用範囲を確認する必要があります。

### フックシステム（v1.6.4 / v1.6.6）

フックでは、ファイル選別、データ変換、結果の確認、注釈の追加ができます。v1.6.10 で追加したフレーム順の結果を扱うフックでは、今回の実行結果をメインプロセスで系列として解析でき、航空機の軌跡の連続性も評価できます。ただし、保存済み出力の変更や、再開前の履歴の復元は行いません。

<a id="references"></a>

## 参考資料

### 関連文書

- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]]
- [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]]

- [docs/PLUGIN_AUTHOR_GUIDE_ja.md](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/PLUGIN_AUTHOR_GUIDE_ja.md)
- [docs/RELEASE_NOTES_1.6_ja.md](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/RELEASE_NOTES_1.6_ja.md)
- [meteor_core/schema.py](https://github.com/shin3tky/detect_meteors/blob/1.6.12/meteor_core/schema.py)
- [meteor_core/pipeline.py](https://github.com/shin3tky/detect_meteors/blob/1.6.12/meteor_core/pipeline.py)
- [meteor_core/hooks/base.py](https://github.com/shin3tky/detect_meteors/blob/1.6.12/meteor_core/hooks/base.py)

### PLUGIN_AUTHOR_GUIDE のフック説明

ガイドには探索、ファイル・画像・結果・出力のフック、順序付き結果のフックがあります。旧版の節番号に依存せず、版を固定したガイドで実装の詳細を確認してください。

### 外部資料

- [Python dataclasses](https://docs.python.org/3/library/dataclasses.html)
- [PEP604: Union types](https://peps.python.org/pep-0604/)

<a id="document-version"></a>

## 文書の版

確認版: 2026-11-11、ソフトウェア1.6.12。

前のページ: [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]]

### 改訂履歴

| 版 | 変更 |
| --- | --- |
| 2025-12 | 検出器契約と初期フックの概要 |
| 2026-10-06 | ソース照合、契約・例の修正、順序付きフック、日本語版 |
| 2026-11-07 | 1.6.11 の保存例外、インスタンス生存期間、解析の適用範囲、日英用語の統一 |
| 2026-11-11 | 1.6.12 のワーカでのフック選択、戻り値の検証、検出器の互換性エラー |

---

最終確認: 2026-11-11 · 対象ソフトウェア: 1.6.12
