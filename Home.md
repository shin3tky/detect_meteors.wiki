# Detect Meteors Wiki

## Install 2.1.1

📺 Detect Meteors 2.1.1 was released on November 21, 2026 (World Television Day). Use uv with Python 3.12, 3.13, or 3.14. [GitHub Release 2.1.1](https://github.com/shin3tky/detect_meteors/releases/tag/2.1.1) · [Release notes](https://github.com/shin3tky/detect_meteors/blob/main/docs/RELEASE_NOTES_2.1.md#version-211) · [Changelog](https://github.com/shin3tky/detect_meteors/blob/main/docs/CHANGELOG.md#v211)

The final audit rechecked the original 57 destinations and followed six new links to the two language versions of step 5. All 59 distinct page and section URLs resolved.
[Post-publication checks (developer guide)](https://github.com/shin3tky/detect_meteors/blob/main/docs/INSTALL_DEV.md#post-publication-documentation)

Before installing downloaded files, save both distributions and `SHA256SUMS` in the same directory. Verify them with `shasum -a 256 -c SHA256SUMS` on macOS or `sha256sum -c SHA256SUMS` on Linux. On Windows PowerShell, run `Get-FileHash -Algorithm SHA256` for each distribution and compare its hash with the corresponding entry. [Download SHA256SUMS](https://github.com/shin3tky/detect_meteors/releases/download/2.1.1/SHA256SUMS)

- **Source checkout.** Check out the release tag and install from the lockfile.

  ```bash
  git clone --branch 2.1.1 --single-branch https://github.com/shin3tky/detect_meteors.git
  cd detect_meteors
  uv sync --locked
  uv run detect-meteors --version
  ```

- **Source distribution.** Extract `detect_meteors-2.1.1.tar.gz`, then run the last two commands above from the directory containing `pyproject.toml`. The source distribution and the checkout both include the configuration examples. [Download the source distribution](https://github.com/shin3tky/detect_meteors/releases/download/2.1.1/detect_meteors-2.1.1.tar.gz)
- **Wheel.** In a directory outside a project checkout, create a virtual environment and install the wheel. [Download the wheel](https://github.com/shin3tky/detect_meteors/releases/download/2.1.1/detect_meteors-2.1.1-py3-none-any.whl)

  ```bash
  uv venv --python 3.14
  uv pip install ./detect_meteors-2.1.1-py3-none-any.whl
  uv run detect-meteors --version
  ```

The version command should report `2.1.1`.

### Switch detection configurations

From the checkout or extracted source distribution, put the aircraft sample in `rawfiles/2024GEMINI_AIRCRAFT/`. Start with the conventional setting, then change the file passed to `--config`. Relative paths in the YAML files are resolved from the working directory. [Get the sample RAW files](https://github.com/shin3tky/detect_meteors/blob/main/docs/INSTALL.md#sample-raw-images)

```bash
uv run detect-meteors --config config_examples/hough_legacy_sample.yaml --debug-image
```

| Workflow | File in `config_examples/` |
| --- | --- |
| Conventional absolute-difference Hough (default) | [hough_legacy_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_legacy_sample.yaml) |
| Align the previous frame to stars in the ROI, then run absolute-difference Hough | [hough_registered_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_registered_sample.yaml) |
| Run Hough on positive differences without alignment | [hough_positive_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_positive_sample.yaml) |
| Run experimental FRT retry on pairs rejected by unaligned positive-difference Hough | [hough_frt_retry_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_frt_retry_sample.yaml) |

Select `hough_legacy_sample.yaml` again to return to conventional detection. The examples share the input, ROI, and Hough thresholds. Each writes candidates, debug images, and progress to its own paths. For your own RAW sequence, copy an example and update `target_folder` and `roi_polygon`. [Configuration and migration details](https://github.com/shin3tky/detect_meteors/blob/main/docs/RELEASE_NOTES_2.1.md#switching-configurations-and-upgrading)

Stellar registration adds preprocessing time. FRT retry adds run time and memory use per worker. The 2025LEO comparison produced more false positives with FRT retry. [Registration workflow (Japanese)](https://github.com/shin3tky/detect_meteors/blob/main/docs/star_registration_workflow_ja.md) · [FRT results and cost (Japanese)](https://github.com/shin3tky/detect_meteors/blob/main/docs/frt_retry_workflow_ja.md)

## Technical Documentation — v1.6.13

The technical pages below describe the implementation at source tag `1.6.13`. [GitHub Release 1.6.13](https://github.com/shin3tky/detect_meteors/releases/tag/1.6.13)

- [[Technical Terminology and Notation|Technical Terminology]] — Shared definitions, units, and evaluation conventions
- [[System Architecture and Design Principles|System Architecture & Philosophy]]
- [[Image Processing Overview|Technical Processing Overview]] — Default detector and candidate decision rule
  - [[Automatic Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]] — Image-statistics heuristics
  - [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]] — NPF, EXIF, and optical assumptions
  - [[Sensor and Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]] — Sensor presets and fisheye estimate adjustments
  - [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]] — Plugin discovery, registries, and worker setup
  - [[Hook System Architecture|Technical Processing Overview Hook System Architecture]] — Data contracts, callback order, and return-value validation
  - [[Missed-Meteor Analysis and Parameter Tuning|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]] — Decision replay, bounded search, sequence comparison, and versioned session export

## 2.1.1 のインストール

📺 Detect Meteors 2.1.1 は2026年11月21日（世界テレビ・デー）に正式公開しました。uv と Python 3.12、3.13、3.14 のいずれかを使います。 [GitHub Release 2.1.1](https://github.com/shin3tky/detect_meteors/releases/tag/2.1.1) · [リリースノート](https://github.com/shin3tky/detect_meteors/blob/main/docs/RELEASE_NOTES_2.1_ja.md#version-211) · [変更履歴](https://github.com/shin3tky/detect_meteors/blob/main/docs/CHANGELOG_ja.md#v211)

最終点検では、既存57件を再確認し、手順5の日英2箇所への追加6リンクもたどりました。重複を除く59件すべてで、目的のページや見出しに到達しました。
[公開後の確認（開発者向けガイド）](https://github.com/shin3tky/detect_meteors/blob/main/docs/INSTALL_DEV_ja.md#post-publication-documentation)

配布物をダウンロードした場合は、インストール前に両配布物と `SHA256SUMS` を同じフォルダに置きます。macOS では `shasum -a 256 -c SHA256SUMS`、Linux では `sha256sum -c SHA256SUMS` で検証できます。Windows PowerShell では配布物ごとに `Get-FileHash -Algorithm SHA256` を実行し、対応するファイルの記載値と照合します。 [SHA256SUMS をダウンロード](https://github.com/shin3tky/detect_meteors/releases/download/2.1.1/SHA256SUMS)

- **Git で取得する場合。** タグをクローンし、ロックファイルに従ってインストールします。

  ```bash
  git clone --branch 2.1.1 --single-branch https://github.com/shin3tky/detect_meteors.git
  cd detect_meteors
  uv sync --locked
  uv run detect-meteors --version
  ```

- **ソース配布物を使う場合。** `detect_meteors-2.1.1.tar.gz` を展開し、`pyproject.toml` があるディレクトリで上記の最後の2コマンドを実行します。設定例はGitのチェックアウトとソース配布物の両方に含まれます。 [ソース配布物をダウンロード](https://github.com/shin3tky/detect_meteors/releases/download/2.1.1/detect_meteors-2.1.1.tar.gz)
- **wheel を使う場合。** プロジェクトのチェックアウト外に仮想環境を作り、wheel をインストールします。 [wheel をダウンロード](https://github.com/shin3tky/detect_meteors/releases/download/2.1.1/detect_meteors-2.1.1-py3-none-any.whl)

  ```bash
  uv venv --python 3.14
  uv pip install ./detect_meteors-2.1.1-py3-none-any.whl
  uv run detect-meteors --version
  ```

版番号の表示が `2.1.1` であることを確認してください。

### 検出設定の切り替え

チェックアウトまたは展開したソースのルートに、航空機サンプルを `rawfiles/2024GEMINI_AIRCRAFT/` として配置します。まず従来設定で実行し、試したい処理に応じて `--config` に渡すファイルを替えます。YAML 内の相対パスはコマンドを実行したディレクトリが基準です。 [サンプルRAWの取得手順](https://github.com/shin3tky/detect_meteors/blob/main/docs/INSTALL_ja.md#サンプル-raw-画像)

```bash
uv run detect-meteors --config config_examples/hough_legacy_sample.yaml --debug-image
```

| 処理 | `config_examples/` 内の設定ファイル |
| --- | --- |
| 従来の絶対差分ハフ（既定） | [hough_legacy_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_legacy_sample.yaml) |
| ROI内の恒星に合わせて直前画像を回転・平行移動し、絶対差分ハフで検出 | [hough_registered_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_registered_sample.yaml) |
| 位置合わせなしで、現在画像が明るくなった正の差分だけをハフ検出に使用 | [hough_positive_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_positive_sample.yaml) |
| 位置合わせなしの正の差分ハフで棄却したペアをFRTで再検査（実験用） | [hough_frt_retry_sample.yaml](https://github.com/shin3tky/detect_meteors/blob/2.1.1/config_examples/hough_frt_retry_sample.yaml) |

従来の検出に戻すには `hough_legacy_sample.yaml` を指定します。4つの設定例は入力、ROI、ハフ閾値が共通で、候補・デバッグ画像・進捗ファイルは設定ごとに別の場所に保存されます。手元のRAW画像を使う場合は、設定例をコピーして `target_folder` と `roi_polygon` を撮影系列に合わせて変更してください。 [設定の切り替えと移行の詳細](https://github.com/shin3tky/detect_meteors/blob/main/docs/RELEASE_NOTES_2.1_ja.md#設定の切り替えと移行)

恒星位置合わせを追加すると処理時間が増え、FRT再検査では処理時間とワーカーあたりのメモリ使用量が増えます。2025LEOの比較ではFRT再検査によって偽陽性も増えました。 [位置合わせの仕組みと使い方](https://github.com/shin3tky/detect_meteors/blob/main/docs/star_registration_workflow_ja.md) · [FRTの検証結果と処理負荷](https://github.com/shin3tky/detect_meteors/blob/main/docs/frt_retry_workflow_ja.md)

## 日本語技術文書 — v1.6.13

以下の技術ページはソースタグ `1.6.13` 時点の実装を説明しています。 [GitHub Release 1.6.13](https://github.com/shin3tky/detect_meteors/releases/tag/1.6.13)

- [[技術用語・記号の統一規約|Technical Terminology (日本語)]] — 日英対応、単位、評価指標の定義
- [[システムアーキテクチャと設計方針|System Architecture & Philosophy (日本語)]]
- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]] — 標準検出器と候補判定規則
  - [[パラメータの自動推定（経験則）|Technical Processing Overview Auto‐Parameter Estimation (Empirical) (日本語)]] — 画像統計に基づく推定
  - [[撮影メタデータに基づくパラメータ推定（NPF ルール）|Technical Processing Overview Physics‐Based Optimization (NPF Rule) (日本語)]] — NPF、EXIF、光学モデルの前提
  - [[センサと光学系への対応|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]] — センサプリセットと魚眼の推定値補正
  - [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]] — プラグインの探索、レジストリ、並列ワーカでの構成
  - [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]] — データ契約、呼び出し順、戻り値の検証
  - [[見逃し解析とパラメータ調整|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]] — 元の判定の再現、範囲を決めた探索、系列比較、形式の版番号付きセッション設定の保存

## Development Research Reports / 開発実験の技術報告

- [[Preprocessing and Detection Algorithms for Meteor Trails in Consecutive Night-Sky Photographs|Meteor Detection Algorithm Comparison]] — Research report with mathematical derivations, OpenCV examples, RAW evidence, and statistical analysis
- [[連続する星景写真から流星を検出するための前処理と検出アルゴリズムの比較|Meteor Detection Algorithm Comparison (日本語)]] — 2.0.1開発実験の数理、OpenCV実装例、RAW比較図、統計評価

## Meteor Showers Calendar

- [[Meteor Showers Calendar|Meteor Showers Calendar]]
  - [[2027|Meteor Showers 2027]]
  - [[2026|Meteor Showers 2026]]
  - [[2025|Meteor Showers 2025]]
