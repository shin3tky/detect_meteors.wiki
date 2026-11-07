# 画像処理アルゴリズム概説: プラグインアーキテクチャ

[[English|Technical Processing Overview Plugin System Architecture]]

このページは v1.6.11（ソースタグ: `1.6.11`）の実装に基づく技術解説です。各節に記した導入バージョンは履歴を表します。

用語と記号は [[技術用語集|Technical Terminology (日本語)]] に従います。コード識別子と既存ページの URL は従来の表記を保持します。

図は処理を概念的に示す模式図です。各番号に対応する本文で、演算、数値、適用条件を定義します。

## プラグイン構成と国際化

### 概要

v1.5.6〜1.5.13で、モジュール化したプラグイン、型の改善、ABC ベースのインターフェース、レジストリ、診断、翻訳を導入しました。ここでは導入時期を記録しながら、コード例には現行1.6.11の契約を使います。古いタプルや配列を返す例を、新しいプラグイン API としてコピーしないでください。[[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]] も参照してください。

## 1. はじめに

### 1.1 v1.5.3からの発展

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

### 1.2 文書の範囲

このページはプラグインの種類、設定、探索、レジストリ、エラー報告、翻訳を対象にします。検出器の入力・結果契約とパイプラインフックは [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]] で説明します。

### 1.3 構成

![図1. プラグインのクラス・レジストリ・契約](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-03.png)

**図1. プラグインのクラス・レジストリ・契約**

**1 — 入力。** `BaseInputLoader.load(filepath)` が `InputContext` を返します。`LoaderRegistry` がローダを選び、標準は `raw` です。

**2 — 検出。** `BaseDetector.detect(context)` が `DetectionResult` を返します。`DetectorRegistry` が検出器を選び、標準は `hough` です。

**3 — 出力。** `BaseOutputHandler.save_candidate(...)` が `OutputResult` を返します。`OutputHandlerRegistry` がハンドラを選び、標準は `file` です。

組み込み、名前順のエントリーポイント、ファイル名順のローカルファイルを探索します。実行時登録による名前検索の上書きは、そのプロセス内だけで有効です。`MeteorDetectionPipeline` が名前付きプラグインとバージョン付き契約を調整します。

**図の補足。** レジストリによるプラグインの選択。フックは `HookRegistry` を使う別の拡張カテゴリです。

## 2. プラグイン設計（v1.5.6）

### 2.1 設計目標

読み込み、検出、永続化を分け、第三者実装を名前で探索し、既定のメソッドを共有して生成時に設定を確認します。型注釈は静的解析と IDE を助けますが、Python のコンパイルや、実行時の全フィールド検証を行うものではありません。dataclass 用と任意の Pydantic 用の基底クラスは、それぞれ異なる設定検証を提供します。

### 2.2 プラグインの種類

![図2. 組み込み実装と拡張例](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-35.png)

**図2. 組み込み実装と拡張例**

**1 — 入力。** 組み込みは `RawImageLoader`（`raw`）です。FITS・処理済み画像・動画由来ファイルは拡張例で、形式・メタデータ・設定の意味を各ローダが定めます。

**2 — 検出。** 組み込みは `HoughDetector`（`hough`）と `SimpleThresholdDetector` です。学習モデル・テンプレート・時系列解析は拡張例で、画像配置とスコアの意味は検出器ごとに異なります。

**3 — 出力。** 組み込みは `FileOutputHandler`（`file`）です。データベース・クラウド保存・通知は `OutputResult` を返す拡張例です。進捗管理はパイプラインに残ります。破線の拡張はインストール済み機能ではなく、ストリームにはファイル収集の変更も必要となり得ます。

組み込み入力は `RawImageLoader` (`raw`)、検出器は `HoughDetector` (`hough`) と `SimpleThresholdDetector` (`simple_threshold`)、出力は `FileOutputHandler` (`file`) です。FITS・動画の読み込み、学習検出器、データベース、クラウド保存、通知は拡張例であり、自動的に利用できるサービスではありません。連続ストリームには、ファイルを前提にしたパイプラインの変更も必要になることがあります。

### 2.3 探索の仕組み

探索は利用可能なクラスのキャッシュを構築します。名前解決は名前に対応するクラスの選択、インスタンス生成は設定を渡したオブジェクトの構築を指し、それぞれ異なる操作です。

#### 探索順

![図3. 決まった探索順: 同名クラスでは最初の有効な実装を採用](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-36.png)

**図3. 決まった探索順: 同名クラスでは最初の有効な実装を採用**

**1 — 組み込み。** `raw`・`hough`・`simple_threshold`・`file` を最初に探索します。

**2 — パッケージ。** `detect_meteors.input`・`.detector`・`.output` のエントリーポイントを名前順に探索します。

**3 — ローカルファイル。** `~/.detect_meteors/input_plugins/`・`detector_plugins/`・`output_plugins/` 内をファイル名順に探索します。

**4 — キャッシュ。** カテゴリーのサブクラスかつ空でない `plugin_name` を要求します。同名は最初の有効なものを採用し、後の重複は上書きせず警告します。実行時登録は別の名前検索上書きです。

組み込み → 名前順のエントリーポイント → ファイル名順のローカル `.py` の順です。後から見つかった重複名は警告して無視します。エントリーポイント群は `detect_meteors.input`、`detect_meteors.detector`、`detect_meteors.output`、ローカルディレクトリは `~/.detect_meteors/input_plugins`、`detector_plugins`、`output_plugins` です。クラスはカテゴリの継承と名前の契約を満たす必要があり、任意の `plugin_name` 属性だけでは不十分です。

#### 名前解決の優先順位

![図4. 名前解決では実行時登録を別に優先](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-37.png)

**図4. 名前解決では実行時登録を別に優先**

**1 — 正規化。** `Registry.get(name)` が名前を小文字にします。

**2 — 実行時登録。** 現在のプロセスの登録マップにあれば、そのクラスを返します。

**3 — 探索済みクラス。** なければ探索済みクラスを返すか、利用可能名を含む `KeyError` を送出します。

**4 — 構築。** `Registry.create(name, config)` がクラスの名前解決・設定の変換・インスタンスの構築を行います。

`Registry.get()` は実行時登録を先に確認し、その後に探索済みプラグインを確認します。実行時登録は探索済みの同名実装を上書きでき、プロセス内だけに有効です。起動されたワーカで確実に取得するには、エントリーポイントかローカルプラグインファイルを使います。

## 3. 入力ローダのプラグイン

### 3.1 インターフェース

`BaseInputLoader[ConfigType]` は `load(filepath: str) -> InputContext` を要求します。`get_info()` はプラグインの情報を返します。`DataclassInputLoader` と `PydanticInputLoader` は宣言された設定型を確認します。メタデータだけの抽出は、別の任意機能 `BaseMetadataExtractor` です。

### 3.2 RawImageLoader（標準）

標準ローダは RAW モザイクを2×2平均して `uint16` 画像にし、パス、メタデータ、ローダ情報とともに返します。画素値の正規化を指定すると [0,1] の `float32` を返します。RAW の対応は LibRaw とファイルの内容に依存し、拡張子が一覧にあっても、すべての機種や CFA 配列に対応する保証はありません。

### 3.3 独自ローダの作成

この例は追加依存の Astropy を必要とし、現在の契約を返します。FITS ファイルを閉じる前にデータをコピーします。新しい形式に対して画素範囲、ROI の形、ファイル収集、検出閾値を設定する必要があり、ローダを追加するだけで CLI が任意の拡張子を収集するわけではありません。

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

現行契約は `BaseDetector.detect(context: DetectionContext) -> DetectionResult` です。ABC は `compute_line_score(mask, hough_params)` も要求します。`build_runtime_params()` は平坦な設定を包み、`split_runtime_params()` は全体とプラグイン固有の設定を取り出します。基底の `validate_params()` は辞書であることを確認し、検出器固有の検証は実装側が行います。

### 4.2 HoughDetector（標準）

標準検出器は、差分、二値化、ROI マスク、オープニング、マスク全体のハフ線分スコア、輪郭選別の順に処理し、診断情報と任意の候補デバッグ画像を返します。正確な採用条件は [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]] を参照してください。

v1.6.11 の `HoughDetector.analyze()` と `HoughAnalysis.evaluate()` は、組み込み Hough 検出器固有の解析 API です。`BaseDetector` に新しい抽象メソッドを要求する変更ではなく、他の検出器が解析・調整に自動対応するわけではありません。詳細は [[見逃し解析とパラメータ調整|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]] を参照してください。

### 4.3 独自検出器の作成

独自検出器は空でない `plugin_name`、対応する `ConfigType`、両方の抽象メソッドを宣言します。学習検出器は信頼度を自分のスコアとして返せますが、利用側がハフ線分長と比較可能だと仮定してはいけません。モデル読み込み、テンソル配置、正規化、重み、推論の依存関係はプラグインの責務です。現行契約の実行可能な例は [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]] の第7節にあります。

## 5. 出力ハンドラのプラグイン

### 5.1 インターフェース

`save_candidate(source_path, filename, debug_image=None, roi_polygon=None) -> OutputResult` は保存の有無と保存先を報告します。`save_debug_image(debug_image, filename, roi_polygon=None) -> str` はデバッグ画像のパスを返します。ABC は両方を要求します。任意のライフサイクルメソッドで、検出結果、候補、バッチ、完了を観測できます。

### 5.2 FileOutputHandler（標準）

ファイルハンドラは元の候補ファイルをコピーし、必要なら ROI を重ねたデバッグ画像を保存します。上書きが無効なら既存ファイルを省略できます。結果は `saved`、`output_path`、`debug_path` を分けて持ち、dataclass 自体の真偽を保存フラグとして使ってはいけません。進捗 JSON は別に `ProgressManager` が管理します。

### 5.3 独自ハンドラの作成

ファイルハンドラを継承すれば、両方の保存メソッドと `FileOutputConfig` を保持できます。この例は永続化を変えずにログを追加します。外部通知も同じライフサイクルメソッドで実装できますが、通信エラーは自身で処理してください。この例は外部通知サービスを有効にしません。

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

TypedDict は静的型検査器に辞書のキーと値の型を記述します。実行時にインスタンスを検証するものではありません。過去の TypedDict 例と、dataclass である現在の `DetectionResult` は区別してください。現在の契約は名前で参照可能な属性、既定値、メソッド、スキーマバージョンを持ちます。

### 6.2 Protocol から ABC への移行（v1.5.10）

![図5. Protocol と ABC: 異なるインターフェース契約](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-38.png)

**図5. Protocol と ABC: 異なるインターフェース契約**

**1 — Protocol。** 継承を要求せず、メソッド・属性の一致で構造的互換性を表します。メソッドや既定動作も定義でき、`@runtime_checkable` の実行時検査には限界があります。

**2 — ABC。** 本プロジェクトは明示的な継承と抽象メソッドの実装を要求します。未実装ならインスタンスを生成できず、既定メソッドは共有でき、レジストリはサブクラスを検査します。両者とも静的ツールを支援しますが、全データフィールドを検証するわけではありません。

Protocol は構造上の互換性を記述し、ABC は明示的な継承を要求して、抽象メソッドが未実装のクラスの生成を防ぎます。どちらもメソッドと既定実装を持てて、`@runtime_checkable` の Protocol には限定的な実行時検査もあります。IDE 支援も ABC だけの機能ではありません。このプロジェクトは探索とプラグイン検証を明示するため、ABC の継承を確認します。

## 7. レジストリ（v1.5.11〜1.5.12）

### 7.1 共通のレジストリ方式

レジストリは `PluginRegistryBase` から、探索キャッシュ、実行時登録、削除、一覧を継承します。カテゴリごとの派生クラスが検証と生成を提供します。`discover(force=True)` は探索済みクラスを更新します。実行時上書きは別に保持します。

### 7.2 大文字・小文字を区別しない検索（v1.5.11）

```python
from meteor_core.inputs import LoaderRegistry
from meteor_core.detectors import DetectorRegistry

assert LoaderRegistry.get("raw") is LoaderRegistry.get("RAW")
assert DetectorRegistry.get("hough") is DetectorRegistry.get("HOUGH")
```

### 7.3 設定型への変換

![図6. 生成前の設定型への変換](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-39.png)

**図6. 生成前の設定型への変換**

**1 — `None`。** `ConfigType()` を作ります。必須フィールドがなければエラーになり得ます。

**2 — Dataclass。** マッピングを宣言した dataclass 型へ変換します。型注釈だけで全数値制約を検証するわけではありません。

**3 — Pydantic。** マッピングを検証済みモデルへ変換します。

**4 — 型が一致するインスタンス。** そのまま渡します。

**5 — 非互換の値。** プラグインの構築前に設定エラーを送出します。

`None` は可能なら引数なしの `ConfigType()` を使い、マッピングは宣言した dataclass や Pydantic モデルへ変換し、既に型が一致するインスタンスはそのまま使います。必須フィールドは依然として指定が必要です。未知の項目や互換性のない型は設定契約に応じて拒否・処理します。dataclass の型注釈だけで全数値を検証するわけではありません。モジュール上の Pydantic 対応は任意です。

## 8. エラー処理と診断（v1.5.12）

### 8.1 例外の階層

![図7. 例外の階層と診断用の文脈](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-40.png)

**図7. 例外の階層と診断用の文脈**

**1 — 階層。** `MeteorError` の下に読み込み・検証・フック・設定・出力・進捗の例外があります。`MeteorUnsupportedFormatError` は `MeteorLoadError`、`MeteorWriteError` は `MeteorOutputError` を継承します。

**2 — 診断。** メッセージ・パス・元の例外・context から `get_diagnostic_info()` → `DiagnosticInfo` → `format_for_issue()` と進みます。報告書はローカルで作り、自動投稿しません。

例外は文脈、該当するファイルパス、元の例外を保持します。`get_diagnostic_info()` と `format_for_issue()` から構造化した診断情報を得られます。

### 8.2 ログの記録

モジュールごとのロガーで Python の logging を使います。debug は内部動作、info は通常のイベント、warning は復旧可能な問題、error は失敗を記録します。引数を渡すログ形式は文字列の展開を遅延します。イベントのログ記録は、検出器の `metrics` の保存や診断レポート生成とは別です。

### 8.3 診断レポート

`DiagnosticInfo` はソフトウェア・Python・OS の情報、時刻、該当するファイル情報、例外の種類と本文、元の例外、依存パッケージの版、追加文脈を持ちます。Issue 報告向けの Markdown に整形し、値は実行時の情報を示します。見出しは翻訳できますが、例外本文は英語のままの場合があります。レポートが自動送信されることはありません。

## 9. 国際化（v1.5.13）

### 9.1 翻訳の方針

![図8. 翻訳する内容の境界](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-41.png)

**図8. 翻訳する内容の境界**

**1 — 翻訳対象。** カタログの翻訳がある進捗文言、プロンプト、利用者向け要約、警告・エラーのラベル、診断見出しを翻訳します。

**2 — 固定する識別子。** プラグイン・設定名、ファイル名、パス、コードのシンボル、カタログキーは維持します。ログと例外文は一般に英語で、報告書のラベルは翻訳できます。

進捗、プロンプト、概要、ユーザー向けの警告・エラーのラベルは翻訳できます。内部ログ、例外本文、識別子、ファイル名は原則として英語のまま安定させます。診断レポートの見出しも翻訳でき、英語限定ではありません。例の技術識別子は保持し、周囲の説明は日本語で記述できます。

### 9.2 ロケールの選択

![図9. ロケールの選択とメッセージのフォールバック](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-42.png)

**図9. ロケールの選択とメッセージのフォールバック**

**1 — 選択。** CLI の `--locale`、環境変数 `DETECT_METEORS_LOCALE`、英語の既定値の順です。OS の言語設定を自動参照する段階はありません。

**2 — メッセージのフォールバック。** 正規化後、完全なロケール→言語のみ→英語を試します。例は `ja_JP` → `ja-jp` → `ja` → `en` です。

**3 — キーがない場合。** どのカタログにもなければキー自体を返します。直接の `get_message()` 呼び出しには必要なロケールを渡します。

CLI の `--locale` → 環境変数 `DETECT_METEORS_LOCALE` → 英語の順です。OS ロケールを自動選択する段階はありません。メッセージ検索は大文字小文字と区切り文字を正規化し、ロケール全体、言語部分、英語の順に探します。`get_message()` 自体の既定は英語で、独自に環境変数を読むわけではありません。どこにもキーがなければキー自体を返します。

### 9.3 メッセージカタログ

```yaml
ui:
  run:
    summary: "{count, plural, =0 {完了！抽出された候補はありませんでした} other {完了！候補を # 件抽出しました}}"
```

カタログは `meteor_core/locales/<locale>/messages.yaml` にあります。軽量フォーマッタがプロジェクトで使う ICU 形式の複数形・プレースホルダーの一部に対応し、完全な ICU MessageFormat エンジンではありません。翻訳ではキーと埋め込み項目を保持してください。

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

プラグインは読み込み・検出・出力を分離し、レジストリは決まった探索順とプロセス内の上書きを組み合わせます。現在の拡張はバージョン付き dataclass 契約を返し、設定を確認し、画像とスコアの意味を記述してください。翻訳は技術識別子を変えずにユーザー向けの表示を改善します。

## 参考資料

### プラグイン開発

- [docs/PLUGIN_AUTHOR_GUIDE_ja.md](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/PLUGIN_AUTHOR_GUIDE_ja.md)
- [Python Packaging のエントリーポイント仕様](https://packaging.python.org/en/latest/specifications/entry-points/)

### 型システム

- [Python typing](https://docs.python.org/3/library/typing.html)
- [PEP589: TypedDict](https://peps.python.org/pep-0589/)
- [Python dataclasses](https://docs.python.org/3/library/dataclasses.html)

### 国際化

- [meteor_core/i18n.py](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/i18n.py)
- [ICU MessageFormat の参考資料](https://unicode-org.github.io/icu/userguide/format_parse/messages/) — より広い仕様であり、プロジェクトの実装はその一部です。

### 関連文書

- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]]
- [[パラメータの自動推定（経験則）|Technical Processing Overview Auto‐Parameter Estimation (Empirical) (日本語)]]
- [[撮影メタデータに基づくパラメータ推定（NPF ルール）|Technical Processing Overview Physics‐Based Optimization (NPF Rule) (日本語)]]
- [[センサと光学系への対応|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]]
- [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]]

## 文書の版

確認版: 2026-11-07、ソフトウェア1.6.11。

前のページ: [[センサと光学系への対応|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]]

次のページ: [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]]

---

最終確認: 2026-11-07 · 対象ソフトウェア: 1.6.11
