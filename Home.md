# Detect Meteors Wiki

## Technical Documentation — v1.6.13

The technical pages describe source tag `1.6.13`, released on November 16, 2026. This release automates distribution builds and post-publication verification and updates NumPy to 2.5.5. Ruff, ty, and coverage were also updated.

**Install v1.6.13** with uv and Python 3.12 or 3.13.

- **Source checkout.** Clone tag `1.6.13` and run `uv sync --locked` from the checkout. Confirm the installed version with `uv run detect-meteors --version`.
- **Wheel or source distribution.** Download the files from GitHub Release and [verify them against SHA256SUMS](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL.md#verify-release-downloads). For the wheel, create an environment with `uv venv --python 3.12` and install it with `uv pip install ./detect_meteors-1.6.13-py3-none-any.whl`. For the source distribution, extract it and run `uv sync --locked` from the extracted directory.

[GitHub Release](https://github.com/shin3tky/detect_meteors/releases/tag/1.6.13) · [SHA256SUMS](https://github.com/shin3tky/detect_meteors/releases/download/1.6.13/SHA256SUMS) · [Installation guide](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL.md) · [Upgrade guide](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL.md#upgrading-from-1612) · [Release notes](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/RELEASE_NOTES_1.6.md#version-1613)

- [[Technical Terminology and Notation|Technical Terminology]] — Shared definitions, units, and evaluation conventions
- [[System Architecture and Design Principles|System Architecture & Philosophy]]
- [[Image Processing Overview|Technical Processing Overview]] — Default detector and candidate decision rule
  - [[Automatic Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]] — Image-statistics heuristics
  - [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]] — NPF, EXIF, and optical assumptions
  - [[Sensor and Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]] — Sensor presets and fisheye estimate adjustments
  - [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]] — Plugin discovery, registries, and worker setup
  - [[Hook System Architecture|Technical Processing Overview Hook System Architecture]] — Data contracts, callback order, and return-value validation
  - [[Missed-Meteor Analysis and Parameter Tuning|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]] — Decision replay, bounded search, sequence comparison, and versioned session export

## 日本語技術文書 — v1.6.13

以下のページでは、2026年11月16日公開のソースタグ `1.6.13` の実装を説明します。この版では配布物のビルドと公開後の検証を自動化し、NumPy を 2.5.5 に更新しました。開発用の Ruff、ty、coverage も更新しました。

**v1.6.13 のインストール**には uv と Python 3.12 または 3.13 を使います。

- **Git で取得する場合。** タグ `1.6.13` をクローンし、そのディレクトリで `uv sync --locked` を実行します。`uv run detect-meteors --version` でインストールした版を確認できます。
- **wheel またはソース配布物を使う場合。** GitHub Release から取得し、[SHA256SUMS で検証](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL_ja.md#verify-release-downloads)します。wheel は `uv venv --python 3.12` で環境を作り、`uv pip install ./detect_meteors-1.6.13-py3-none-any.whl` でインストールします。ソース配布物は展開先で `uv sync --locked` を実行します。

[GitHub Release](https://github.com/shin3tky/detect_meteors/releases/tag/1.6.13) · [SHA256SUMS](https://github.com/shin3tky/detect_meteors/releases/download/1.6.13/SHA256SUMS) · [インストールガイド](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL_ja.md) · [更新手順](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/INSTALL_ja.md#upgrading-from-1612) · [リリースノート](https://github.com/shin3tky/detect_meteors/blob/1.6.13/docs/RELEASE_NOTES_1.6_ja.md#version-1613)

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
