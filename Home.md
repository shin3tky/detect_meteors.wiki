# Detect Meteors Wiki

## Technical Documentation — v1.6.11

The technical pages describe the implementation at source tag `1.6.11` (2026-11-07). Feature-introduction versions remain in the historical sections.

- [[Technical Terminology and Notation|Technical Terminology]] — Shared definitions, units, and evaluation conventions
- [[System Architecture and Design Principles|System Architecture & Philosophy]]
- [[Image Processing Overview|Technical Processing Overview]] — Default detector and candidate decision rule
  - [[Automatic Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]] — Image-statistics heuristics
  - [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]] — NPF, EXIF, and optical assumptions
  - [[Sensor and Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]] — Sensor presets and fisheye estimate adjustments
  - [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]] — Interfaces, discovery, registries, and localization
  - [[Hook System Architecture|Technical Processing Overview Hook System Architecture]] — Data contracts, callback order, and process/instance lifetimes
  - [[Missed-Meteor Analysis and Parameter Tuning|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]] — New in 1.6.11: reproduction, bounded search, sequence comparison, and session export

## 日本語技術文書 — v1.6.11

以下のページでは、ソースタグ `1.6.11`（2026-11-07）の実装を説明します。本文に記載した各機能の導入バージョンは、その機能を初めて追加した版を示しています。

- [[技術用語・記号の統一規約|Technical Terminology (日本語)]] — 日英対応、単位、評価指標の定義
- [[システムアーキテクチャと設計方針|System Architecture & Philosophy (日本語)]]
- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]] — 標準検出器と候補判定規則
  - [[パラメータの自動推定（経験則）|Technical Processing Overview Auto‐Parameter Estimation (Empirical) (日本語)]] — 画像統計に基づく推定
  - [[撮影メタデータに基づくパラメータ推定（NPF ルール）|Technical Processing Overview Physics‐Based Optimization (NPF Rule) (日本語)]] — NPF、EXIF、光学モデルの前提
  - [[センサと光学系への対応|Technical Processing Overview Advanced Sensor & Optics Support (日本語)]] — センサプリセットと魚眼の推定値補正
  - [[プラグインアーキテクチャ|Technical Processing Overview Plugin System Architecture (日本語)]] — インターフェース、探索、レジストリ、国際化
  - [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]] — データ契約、呼び出し順、実行プロセスとインスタンス生存期間
  - [[見逃し解析とパラメータ調整|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning (日本語)]] — 1.6.11 追加: 元の判定の再現、範囲を決めた探索、系列比較、設定の保存

## Meteor Showers Calendar

- [[Meteor Showers Calendar|Meteor Showers Calendar]]
  - [[2027|Meteor Showers 2027]]
  - [[2026|Meteor Showers 2026]]
  - [[2025|Meteor Showers 2025]]
