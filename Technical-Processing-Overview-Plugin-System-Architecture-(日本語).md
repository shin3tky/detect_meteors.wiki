# 画像処理アルゴリズム概説: プラグインアーキテクチャ

[[English|Technical Processing Overview Plugin System Architecture]]

本ページでは、ソースタグ `1.6.13` の実装を説明します。各節のバージョン番号は、その機能を初めて導入した版を示します。

用語・記号の定義は [[技術用語集|Technical Terminology (日本語)]] を参照してください。

図は処理の概略を示したものです。具体的な演算や数値、適用条件は、図の番号に対応する説明に記載しています。

## プラグイン構成と国際化

### 概要

v1.5.6〜1.5.13では、入力・検出・出力をプラグインとして分離し、型注釈、ABC によるインターフェース、レジストリ、診断機能、日本語表示を順次導入しました。本ページでは導入の経緯も示しますが、コード例は 1.6.13 のデータ契約に合わせています。旧版のタプルや配列を返す実装は、そのまま現行 API には使えません。検出処理全体は [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]] を参照してください。

## 1. はじめに

### 1.1 導入の経緯

| バージョン | 追加内容 |
| --- | --- |
| 1.5.6 | 入力・検出・出力のプラグイン |
| 1.5.7 | TypedDict による静的な記述 |
| 1.5.8–1.5.9 | flake8/Black とプロジェクト設定 |
| 1.5.10 | ABC のインターフェース |
| 1.5.11–1.5.12 | 大文字小文字を区別しないレジストリと診断 |
| 1.5.13 | UI の翻訳 |
| 1.6.0–1.6.1 | Ruff/uv と dataclass 契約 |
| 1.6.8 | ty による型検査 |
| 1.6.12 | ワーカへのプラグインとコンバータの引き継ぎ、設定ファイルの版管理、検出結果の互換性エラー |

### 1.2 本ページで扱う内容

このページはプラグインの種類、設定、探索、レジストリ、エラー報告、翻訳を対象にします。検出器の入力・結果契約とパイプラインフックは [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]] で説明します。

### 1.3 構成

![図1. プラグインのクラス・レジストリ・契約](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-03.png)

**図1. プラグインのクラス・レジストリ・契約**

**1. 入力**　`BaseInputLoader.load(filepath)` が `InputContext` を返します。`LoaderRegistry` がローダを選び、標準は `raw` です。

**2. 検出**　`BaseDetector.detect(context)` が `DetectionResult` を返します。`DetectorRegistry` が検出器を選び、標準は `hough` です。

**3. 出力**　`BaseOutputHandler.save_candidate(...)` が `OutputResult` を返します。`OutputHandlerRegistry` がハンドラを選び、標準は `file` です。

プラグインは、組み込み実装、名前順に並べたエントリーポイント、ファイル名順に並べたローカルファイルの順で探索します。実行時に登録したクラスは名前検索で優先されますが、その登録は同じプロセス内でのみ有効です。`MeteorDetectionPipeline` が各プラグインを呼び出し、バージョン付きのデータ契約に従ってデータを受け渡します。

**補足**　レジストリによるプラグインの選択。フックは `HookRegistry` を使う別の拡張カテゴリです。

## 2. プラグイン設計（v1.5.6）

### 2.1 設計目標

読み込み・検出・永続化を別々に差し替えられるようにし、外部の実装も名前で選択できる構成にしています。基底クラスには共通の処理をまとめ、インスタンス生成時に設定を確認します。

型注釈は静的解析や IDE での開発支援に用います。Python のコンパイルや実行時の全フィールド検証を行う仕組みではありません。設定検証の方法は、dataclass 用と、Pydantic を利用する場合の基底クラスとで異なります。

### 2.2 プラグインの種類

![図2. 組み込み実装と拡張例](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-35.png)

**図2. 組み込み実装と拡張例**

**1. 入力**　組み込みは `RawImageLoader`（`raw`）です。FITS・処理済み画像・動画由来ファイルは拡張例で、形式・メタデータ・設定の意味を各ローダが定めます。

**2. 検出**　組み込みは `HoughDetector`（`hough`）と `SimpleThresholdDetector` です。学習モデル・テンプレート・時系列解析は拡張例で、画像配置とスコアの意味は検出器ごとに異なります。

**3. 出力**　組み込みは `FileOutputHandler`（`file`）です。データベース・クラウド保存・通知は `OutputResult` を返す拡張例です。進捗管理はパイプラインに残ります。破線の拡張はインストール済み機能ではなく、ストリームにはファイル収集の変更も必要となり得ます。

組み込み入力は `RawImageLoader` (`raw`)、検出器は `HoughDetector` (`hough`) と `SimpleThresholdDetector` (`simple_threshold`)、出力は `FileOutputHandler` (`file`) です。FITS・動画の読み込み、学習検出器、データベース、クラウド保存、通知は拡張例であり、自動的に利用できるサービスではありません。連続ストリームには、ファイルを前提にしたパイプラインの変更も必要になることがあります。

### 2.3 探索の仕組み

プラグインを利用する処理は、探索・名前解決・インスタンス生成の三段階に分かれます。まず探索で利用可能なクラスをキャッシュし、次に名前からクラスを選び、最後に設定を渡してインスタンスを生成します。

#### 探索順

![図3. プラグインの探索順と重複名の扱い](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-36.png)

**図3. プラグインの探索順と重複名の扱い**

**1. 組み込み**　`raw`・`hough`・`simple_threshold`・`file` を最初に探索します。

**2. パッケージ**　`detect_meteors.input`・`.detector`・`.output` のエントリーポイントを名前順に探索します。

**3. ローカルファイル**　`~/.detect_meteors/input_plugins/`・`detector_plugins/`・`output_plugins/` 内をファイル名順に探索します。

**4. キャッシュへの登録**　対象カテゴリのサブクラスであり、`plugin_name` が空でないクラスを登録します。同名のクラスが複数あれば最初の有効な実装を採用し、後のものは警告して無視します。実行時登録による上書きは、これとは別に管理します。

探索順は、組み込み実装、名前順のエントリーポイント、ファイル名順のローカル `.py` ファイルです。同名の実装が後から見つかっても、探索済みのクラスは置き換えません。

エントリーポイント群は `detect_meteors.input`、`detect_meteors.detector`、`detect_meteors.output`、ローカルディレクトリは `~/.detect_meteors/input_plugins`、`detector_plugins`、`output_plugins` です。登録対象のクラスは、カテゴリに対応する基底クラスを継承し、名前の条件も満たす必要があります。`plugin_name` 属性だけを定義しても登録対象にはなりません。

#### 名前解決の優先順位

![図4. 名前検索で実行時登録を優先する仕組み](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-37.png)

**図4. 名前検索で実行時登録を優先する仕組み**

**1. 正規化**　`Registry.get(name)` が名前を小文字にします。

**2. 実行時登録**　現在のプロセスの登録マップにあれば、そのクラスを返します。

**3. 探索済みクラス**　なければ探索済みクラスを返すか、利用可能名を含む `KeyError` を送出します。

**4. 構築**　`Registry.create(name, config)` がクラスの名前解決・設定の変換・インスタンスの構築を行います。

`Registry.get()` は、まず実行時に登録したクラスを探し、なければ探索済みのクラスを探します。実行時登録は、そのプロセスのレジストリで同名の実装より優先されます。

### 2.4 並列ワーカでのプラグイン構成（v1.6.12）

並列処理では、メインプロセスが入力ローダ、検出器、フックのクラスを決めてからバッチを送ります。`spawn` で起動したワーカは、実行時に登録したクラスやローカルファイルの実装も含め、選択されたクラスを読み込み、引き継いだスキーマコンバータの登録内容を使います。ローダと検出器の状態はバッチごとに復元し、ペア処理のフックもバッチごとに生成します。出力ハンドラはメインプロセスで動きます。

ワーカが使うクラスはインポート可能なモジュールに定義し、コンバータはモジュールの直下で定義して実行前に登録します。処理中はローカルのプラグインファイルを利用できる状態に保ち、内容を変更しないでください。ローダと検出器の状態は直列化できる必要があります。ローカルファイルの変更、インポートの失敗、直列化できない状態は設定エラーになります。 [ワーカでの構成の実装](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/_worker_plugins.py)

## 3. 入力ローダのプラグイン

### 3.1 インターフェース

入力ローダでは、`BaseInputLoader[ConfigType]` を継承し、`load(filepath: str) -> InputContext` を実装します。プラグインの情報は `get_info()` で取得できます。`DataclassInputLoader` と `PydanticInputLoader` は、宣言した設定型の確認を行います。メタデータだけを読み取る機能を設ける場合は、任意で `BaseMetadataExtractor` も実装できます。

### 3.2 RawImageLoader（標準）

標準ローダは RAW モザイクを2×2平均して `uint16` 画像にし、パス、メタデータ、ローダ情報とともに返します。画素値の正規化を指定すると [0,1] の `float32` を返します。RAW の対応は LibRaw とファイルの内容に依存し、拡張子が一覧にあっても、すべての機種や CFA 配列に対応する保証はありません。

### 3.3 独自ローダの作成

以下は Astropy を使って FITS を読み込む例です。FITS ファイルを閉じた後も使えるようにデータをコピーし、現行の `InputContext` を返します。Astropy は別途インストールする必要があります。

新しい画像形式を扱う際は、画素値の範囲、ROI の座標系、検出閾値に加え、ファイル収集の方法も決める必要があります。ローダを登録するだけでは、CLI の収集対象に任意の拡張子が加わるわけではありません。

```python
from dataclasses import dataclass
import numpy as np
from meteor_core.inputs.base import DataclassInputLoader
from meteor_core.schema import InputContext

@dataclass
class FITSLoaderConfig:
    hdu_index: int = 0

class FITSLoader(DataclassInputLoader[FITSLoaderConfig]):
    plugin_name = "fits"
    ConfigType = FITSLoaderConfig

    def load(self, filepath: str) -> InputContext:
        from astropy.io import fits
        with fits.open(filepath) as hdul:
            data = np.array(hdul[self.config.hdu_index].data, dtype=np.float32)
        if data.ndim != 2:
            raise ValueError("Expected a two-dimensional FITS image")
        return InputContext(
            image_data=data, filepath=filepath,
            metadata={"format": "FITS"}, loader_info=self.get_info(),
        )
```

## 4. 検出器のプラグイン

### 4.1 インターフェース

検出器の現行インターフェースは `BaseDetector.detect(context: DetectionContext) -> DetectionResult` です。ABC の抽象メソッドである `compute_line_score(mask, hough_params)` も実装します。

`build_runtime_params()` は平坦な設定を共通形式にまとめ、`split_runtime_params()` は全体設定とプラグイン固有設定を取り出します。基底クラスの `validate_params()` が確認するのは辞書であることまでなので、検出器固有の条件は各実装で検証します。

### 4.2 HoughDetector（標準）

標準検出器は、差分、二値化、ROI マスク、オープニング、マスク全体のハフ線分スコア、輪郭選別の順に処理し、診断情報と任意の候補デバッグ画像を返します。正確な採用条件は [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]] を参照してください。

v1.6.11 で加えた `HoughDetector.analyze()` と `HoughAnalysis.evaluate()` は、組み込み Hough 検出器専用の解析 API です。`BaseDetector` の抽象メソッドは増えていないため、既存の検出器プラグインを変更する必要はありません。ただし、ほかの検出器がこの解析・調整機能をそのまま利用できるわけではありません。詳細は [[見逃し解析とパラメータ調整|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]] を参照してください。

### 4.3 独自検出器の作成

独自の検出器を作る際は、空でない `plugin_name`、対応する `ConfigType`、二つの抽象メソッドを定義します。学習モデルの信頼度をスコアとして返すこともできますが、その値をハフ線分長と直接比較することはできません。モデルの読み込み、テンソル配置、正規化、重み、推論に必要な依存パッケージは、プラグイン側で管理します。現行インターフェースに沿った実行例は、[[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]] の第7節にあります。

### 4.4 検出結果の互換性エラー（v1.6.12）

パイプラインは、検出器の戻り値をスキーマバージョン1の `DetectionResult` に正規化します。戻り値の型が不正な場合、版に対応するコンバータがない場合、変換に失敗した場合は、`MeteorConfigError` のサブクラスである `MeteorDetectorCompatibilityError` を送出します。該当ペアは進捗に記録しません。修正後の再処理や旧版の記録の扱いは [[再開機能|System Architecture & Philosophy (日本語)#resume-capability]] を参照してください。

## 5. 出力ハンドラのプラグイン

### 5.1 インターフェース

`save_candidate(source_path, filename, debug_image=None, roi_polygon=None) -> OutputResult` は、保存できたかどうかと保存先を返します。`save_debug_image(debug_image, filename, roi_polygon=None) -> str` は、デバッグ画像を保存してそのパスを返します。出力ハンドラを作るには、この二つを実装する必要があります。検出結果の受け取りや候補・バッチ・全体の終了時に処理を追加する場合は、対応するライフサイクルメソッドも実装します。

### 5.2 FileOutputHandler（標準）

標準のファイルハンドラは、候補の元ファイルをコピーし、必要に応じて ROI を重ねたデバッグ画像を保存します。上書きが無効で同名ファイルが既にある場合は、保存を省略できます。

戻り値では `saved`、`output_path`、`debug_path` を個別に確認します。保存できたかどうかの判定には `saved` を使い、dataclass オブジェクト自体の真偽値は使いません。進捗 JSON は、出力ハンドラとは別に `ProgressManager` が管理します。

### 5.3 独自ハンドラの作成

以下の例では `FileOutputHandler` を継承し、既存の保存処理と `FileOutputConfig` を使いながら、候補検出時のログだけを追加しています。同じライフサイクルメソッドに外部通知を実装することもできますが、その場合の通信エラーは通知処理側で扱います。このコード例自体はログ出力のみを行います。

```python
import logging
from meteor_core.outputs.file_handler import FileOutputHandler

logger = logging.getLogger(__name__)

class LoggingFileHandler(FileOutputHandler):
    plugin_name = "logging_file"

    def on_candidate_detected(
        self, filename, saved, score=0.0, aspect_ratio=0.0
    ):
        logger.info(
            "Candidate %s: saved=%s score=%.2f aspect=%.2f",
            filename, saved, score, aspect_ratio,
        )
```

## 6. 型と ABC への移行（v1.5.7、v1.5.10）

### 6.1 TypedDict の導入（v1.5.7）

TypedDict は、辞書にどのキーがあり、それぞれの値がどの型かを静的型検査器に伝えるために使います。実行時の検証は行いません。現在の `DetectionResult` は dataclass なので、旧版の TypedDict による例とは使い方が異なります。属性名での参照、既定値、メソッド、スキーマバージョンを備えています。

### 6.2 Protocol から ABC への移行（v1.5.10）

![図5. Protocol と ABC によるインターフェースの定義](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-38.png)

**図5. Protocol と ABC によるインターフェースの定義**

**1. Protocol**　メソッドと属性の構造によって互換性を表すため、明示的な継承は必要ありません。既定のメソッドも定義できます。`@runtime_checkable` を使えば限定的な実行時検査も行えます。

**2. ABC**　本プロジェクトでは、対応する ABC を継承し、抽象メソッドを実装したクラスを登録します。未実装のままではインスタンスを生成できません。既定メソッドの共有や静的解析は Protocol と同様に可能ですが、全フィールドの検証まで行うわけではありません。

Protocol では、基底クラスを継承していなくても、メソッドや属性の構造が合えば互換とみなせます。ABC は明示的な継承を前提とし、抽象メソッドが未実装のクラスはインスタンス化できません。本プロジェクトのレジストリは、探索対象を明確にするために ABC の継承を確認します。

どちらもメソッドや既定実装を定義でき、静的解析や IDE の支援を受けられます。Protocol の `@runtime_checkable` には限定的な実行時検査がありますが、いずれの方式も全データフィールドの妥当性を検証するものではありません。

## 7. レジストリ（v1.5.11〜1.5.12）

### 7.1 共通のレジストリ方式

各レジストリは `PluginRegistryBase` を継承し、探索結果のキャッシュ、実行時登録、登録解除、一覧取得を共通化しています。カテゴリごとの派生クラスは、そのカテゴリに固有の検証とインスタンス生成を行います。`discover(force=True)` で探索結果を更新しても、別管理の実行時登録は保持します。

### 7.2 大文字・小文字を区別しない検索（v1.5.11）

```python
from meteor_core.inputs import LoaderRegistry
from meteor_core.detectors import DetectorRegistry

assert LoaderRegistry.get("raw") is LoaderRegistry.get("RAW")
assert DetectorRegistry.get("hough") is DetectorRegistry.get("HOUGH")
```

### 7.3 設定型への変換

![図6. インスタンス生成前の設定型の変換](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-39.png)

**図6. インスタンス生成前の設定型の変換**

**1. `None` の場合**　引数なしで `ConfigType()` を生成します。必須フィールドが指定されていなければ、エラーになる場合があります。

**2. Dataclass**　マッピングを宣言した dataclass 型へ変換します。型注釈だけで全数値制約を検証するわけではありません。

**3. Pydantic**　マッピングを検証済みモデルへ変換します。

**4. 型が一致するインスタンス**　そのまま渡します。

**5. 非互換の値**　プラグインの構築前に設定エラーを送出します。

設定が `None` の場合は、引数なしで `ConfigType()` を生成します。マッピングの場合は宣言した dataclass または Pydantic モデルに変換し、既に対応する型のインスタンスならそのまま使います。必須フィールドがあれば、呼び出し側で指定する必要があります。未知の項目や非互換な型の扱いは、設定型の規約に従います。

dataclass の型注釈だけでは、すべての数値制約までは検証しません。Pydantic を使うかどうかは、モジュール単位で選択できます。

## 8. エラー処理と診断（v1.5.12）

### 8.1 例外の階層

![図7. 例外クラスの継承関係と診断情報](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-40.png)

**図7. 例外クラスの継承関係と診断情報**

**1. 階層**　`MeteorError` の下に読み込み・検証・フック・設定・出力・進捗の例外があります。`MeteorUnsupportedFormatError` は `MeteorLoadError`、`MeteorWriteError` は `MeteorOutputError` を継承します。

**2. 診断**　メッセージ・パス・元の例外・context から `get_diagnostic_info()` → `DiagnosticInfo` → `format_for_issue()` と進みます。報告書はローカルで作り、自動投稿しません。

例外は文脈、該当するファイルパス、元の例外を保持します。`get_diagnostic_info()` と `format_for_issue()` から構造化した診断情報を得られます。

### 8.2 ログの記録

ログには Python の logging を使い、モジュールごとにロガーを設けています。debug は内部動作、info は通常のイベント、warning は復旧可能な問題、error は失敗の記録に使います。メッセージと引数を分けて渡す形式では、文字列の展開を必要になるまで遅らせられます。なお、ログへの記録、検出器の `metrics` の保存、診断レポートの生成はそれぞれ別の処理です。

### 8.3 診断レポート

`DiagnosticInfo` には、実行時のソフトウェア・Python・OS・依存パッケージのバージョン、時刻、該当ファイル、例外の種類と本文、元の例外、補足情報を格納します。これを Issue 報告用の Markdown に整形できます。見出しは翻訳できますが、例外本文は英語のままの場合があります。生成したレポートを自動送信する機能はありません。

## 9. 国際化（v1.5.13）

### 9.1 翻訳の方針

![図8. 翻訳する項目と綴りを変えない項目](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-41.png)

**図8. 翻訳する項目と綴りを変えない項目**

**1. 翻訳対象**　カタログの翻訳がある進捗文言、プロンプト、利用者向け要約、警告・エラーのラベル、診断見出しを翻訳します。

**2. 固定する識別子**　プラグイン・設定名、ファイル名、パス、コードのシンボル、カタログキーは維持します。ログと例外文は一般に英語で、報告書のラベルは翻訳できます。

進捗メッセージ、プロンプト、実行結果の要約、警告・エラーのラベル、診断レポートの見出しは、翻訳カタログに従って表示します。一方、内部ログと例外本文は原則として英語で記録し、プラグイン名、設定名、識別子、ファイル名などの綴りは変えません。コード例でも識別子をそのまま使い、その役割を日本語で説明します。

### 9.2 ロケールの選択

![図9. ロケールの選択とメッセージのフォールバック](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-42.png)

**図9. ロケールの選択とメッセージのフォールバック**

**1. 選択**　CLI の `--locale`、環境変数 `DETECT_METEORS_LOCALE`、英語の既定値の順です。OS の言語設定を自動参照する段階はありません。

**2. メッセージのフォールバック**　正規化後、地域を含むロケール名→言語名のみ→英語を試します。例は `ja_JP` → `ja-jp` → `ja` → `en` です。

**3. キーがない場合**　どのカタログにもなければキー自体を返します。直接の `get_message()` 呼び出しには必要なロケールを渡します。

CLI の `--locale` → 環境変数 `DETECT_METEORS_LOCALE` → 英語の順です。OS ロケールを自動選択する段階はありません。メッセージ検索は大文字小文字と区切り文字を正規化し、地域を含むロケール名、言語名のみ、英語の順に探します。`get_message()` 自体の既定は英語で、独自に環境変数を読むわけではありません。どこにもキーがなければキー自体を返します。

### 9.3 メッセージカタログ

```yaml
ui:
  run:
    summary: "{count, plural, =0 {完了！抽出された候補はありませんでした} other {完了！候補を # 件抽出しました}}"
```

翻訳カタログは `meteor_core/locales/<locale>/messages.yaml` に置きます。表示には軽量フォーマッタを使い、本プロジェクトで必要な ICU 形式の複数形とプレースホルダーに対応しています。ただし、ICU MessageFormat の仕様全体を実装したものではありません。翻訳時はキーと埋め込み項目を変更しないでください。

### 9.4 新しい言語の追加

`meteor_core/locales/<language>/__init__.py` と `messages.yaml` を作り、英語のキーを基に翻訳して `--locale <language>` で確認します。パッケージへの同梱と複数形の動作も確認してください。カタログの追加だけで、全言語の CLDR 複数形カテゴリがフォーマッタへ追加されるわけではありません。未翻訳キーは英語へフォールバックします。

### 9.5 API の使用

```python
from meteor_core.i18n import get_message

message = get_message("ui.pipeline.found_files", locale="ja", count=42)
summary = get_message("ui.run.summary", locale="en", count=1)
```

API を直接使う場合は目的のロケールを明示します。同じキーから、翻訳があればその本文を得られます。

## 10. まとめ

プラグインは、読み込み・検出・出力を独立して拡張するための仕組みです。レジストリは決まった順序で実装を探索し、必要に応じて同じプロセス内の登録で上書きします。新たに実装する場合は、バージョン付きの dataclass を返し、設定の検証方法と、扱う画像・スコアの意味を明記します。国際化では、技術的な識別子を変えずに利用者向けの表示を翻訳します。

## 参考資料

### プラグイン開発

- [docs/PLUGIN_AUTHOR_GUIDE_ja.md](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/PLUGIN_AUTHOR_GUIDE_ja.md)
- [Python Packaging のエントリーポイント仕様](https://packaging.python.org/en/latest/specifications/entry-points/)

### 型システム

- [Python typing](https://docs.python.org/3/library/typing.html)
- [PEP589: TypedDict](https://peps.python.org/pep-0589/)
- [Python dataclasses](https://docs.python.org/3/library/dataclasses.html)

### 国際化

- [meteor_core/i18n.py](https://github.com/shin3tky/detect_meteors/blob/1.6.13/meteor_core/i18n.py)
- [ICU MessageFormat の参考資料](https://unicode-org.github.io/icu/userguide/format_parse/messages/) — より広い仕様であり、プロジェクトの実装はその一部です。

### 関連文書

- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]]
- [[パラメータの自動推定（経験則）|Technical Processing Overview Auto‐Parameter Estimation (Empirical) (日本語)]]
- [[撮影メタデータに基づくパラメータ推定（NPF ルール）|Technical Processing Overview Physics‐Based Optimization (NPF Rule) (日本語)]]
- [[センサと光学系への対応|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]]
- [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]]

## 文書の版

確認版: 2026-11-16、ソフトウェア1.6.13。

前のページ: [[センサと光学系への対応|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]]

次のページ: [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]]

---

最終確認: 2026-11-16 · 対象ソフトウェア: 1.6.13
