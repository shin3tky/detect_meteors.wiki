# Detect Meteors Wiki

## Technical Documentation — v1.6.12

The technical pages describe source tag `1.6.12`, released on November 11, 2026. This release adds versioned pipeline files, carries the main process's plugin and converter selections into parallel workers, and validates hook returns. It reports incompatible detector results so failed pairs can be retried.

Download the wheel or source distribution from the release page and verify it against `SHA256SUMS` before installation. [GitHub Release](https://github.com/shin3tky/detect_meteors/releases/tag/1.6.12) · [Upgrade guide](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/INSTALL.md#upgrading-from-1611) · [Release notes](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/RELEASE_NOTES_1.6.md#version-1612)

- [[Technical Terminology and Notation|Technical Terminology]] — Shared definitions, units, and evaluation conventions
- [[System Architecture and Design Principles|System Architecture & Philosophy]]
- [[Image Processing Overview|Technical Processing Overview]] — Default detector and candidate decision rule
  - [[Automatic Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]] — Image-statistics heuristics
  - [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]] — NPF, EXIF, and optical assumptions
  - [[Sensor and Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]] — Sensor presets and fisheye estimate adjustments
  - [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]] — Plugin discovery, registries, and worker setup
  - [[Hook System Architecture|Technical Processing Overview Hook System Architecture]] — Data contracts, callback order, and return-value validation
  - [[Missed-Meteor Analysis and Parameter Tuning|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]] — Decision replay, bounded search, sequence comparison, and versioned session export

## 日本語技術文書 — v1.6.12

以下のページでは、2026年11月11日公開のソースタグ `1.6.12` の実装を説明します。この版では、パイプライン設定ファイルに形式の版番号を付けられます。並列ワーカにはメインプロセスで選んだプラグインとコンバータを引き継ぎます。また、画像や検出結果を扱うフックの戻り値を検証します。検出結果に互換性がない場合は、対象フレームを特定できるエラーを表示し、修正後に再処理できるようにします。

wheel またはソース配布物は GitHub Release から取得できます。インストール前に `SHA256SUMS` で検証してください。 [GitHub Release](https://github.com/shin3tky/detect_meteors/releases/tag/1.6.12) · [更新手順](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/INSTALL_ja.md#upgrading-from-1611) · [リリースノート](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/RELEASE_NOTES_1.6_ja.md#version-1612)

- [[技術用語・記号の統一規約|Technical Terminology (日本語)]] — 日英対応、単位、評価指標の定義
- [[システムアーキテクチャと設計方針|System Architecture & Philosophy (日本語)]]
- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]] — 標準検出器と候補判定規則
  - [[パラメータの自動推定（経験則）|Technical Processing Overview Auto‐Parameter Estimation (Empirical) (日本語)]] — 画像統計に基づく推定
  - [[撮影メタデータに基づくパラメータ推定（NPF ルール）|Technical Processing Overview Physics‐Based Optimization (NPF Rule) (日本語)]] — NPF、EXIF、光学モデルの前提
  - [[センサと光学系への対応|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]] — センサプリセットと魚眼の推定値補正
  - [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]] — プラグインの探索、レジストリ、並列ワーカでの構成
  - [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]] — データ契約、呼び出し順、戻り値の検証
  - [[見逃し解析とパラメータ調整|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]] — 元の判定の再現、範囲を決めた探索、系列比較、形式の版番号付きセッション設定の保存

## Meteor Showers Calendar

- [[Meteor Showers Calendar|Meteor Showers Calendar]]
  - [[2027|Meteor Showers 2027]]
  - [[2026|Meteor Showers 2026]]
  - [[2025|Meteor Showers 2025]]
