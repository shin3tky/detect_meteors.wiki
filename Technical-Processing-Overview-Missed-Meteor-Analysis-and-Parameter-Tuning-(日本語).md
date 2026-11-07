# 見逃し解析とパラメータ調整（v1.6.11）

[[English|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]]

ソースタグ `1.6.11` に基づく技術解説です。用語は [[技術用語集|Technical Terminology (日本語)]] に従います。

## 目的と対象範囲

v1.6.11 では、検出器単体での候補判定の再現、計算予算付きパラメータ探索、画像系列での比較評価、解析結果と再実行用セッション設定の明示的な保存を追加しました。目視で流星と確認した光跡が標準検出器の形状条件を満たさなかった場合に、見逃しの要因を解析できます。候補判定規則は従来どおりであり、天体の同定や、機種・レンズを横断して適用できる閾値の学習を行う機能ではありません。

起動時の自動推定 `--auto-params` と、事後的な調整 `--tune-params` は別の処理です。解析モードでは `--auto-params` を受け付けず、まず元の実効設定を再現してから変更の影響を評価します。対応 Python は引き続き 3.12 と 3.13 です。以下のコマンドはソースルートで `uv sync --locked` を実行した環境を前提とし、入力パスは実際の撮影データに置き換えます。

## 1. 元の候補判定の再現

```bash
uv run detect-meteors \
  --analyze-image rawfiles/session/frame002.ORF \
  --reference-image rawfiles/session/frame001.ORF \
  --analysis-progress previous_run/progress.json \
  --verbose
```

`--reference-image` は直前フレームを明示します。代わりに `--analysis-sequence rawfiles/session` を指定すると、その系列内のファイル名順で直前の RAW を選択します。両オプションは排他的です。対象画像の親ディレクトリや通常検出の入力先から系列を推測することはありません。系列の先頭フレームには参照画像がありません。

`--analysis-progress` は任意指定で、記録済み検出パラメータと ROI を読み込み、進捗ファイルは更新しません。元のローダ設定を再現する場合は `--config` も指定します。対応する検出器は組み込み Hough 検出器のみです。設定に有効なフックが含まれる場合は受け付けないため、検出器単体の再現には `--hooks ""` で明示的に解除します。進捗ファイルだけでは、ローダ設定やフックの作用を復元できません。

パラメータの優先順位は、低い方から次のとおりです。

1. 組み込みの既定値。
2. `--config` のパイプライン設定。
3. 記録済み `params`。
4. 記録済み `processing_params`。
5. 明示的な検出パラメータのオプション。

ROI は記録済みの値を設定ファイルより優先し、`--roi` または `--no-roi` が両者を上書きします。両フラグは併用できません。実効値、設定の出所、不足項目への既定値の適用をレポートに記録します。解析時の検出パラメータ指定は `--option value` と `--option=value` の両形式に対応します。通常検出と起動時の自動推定では、上書き指定を確実に認識させるため、オプション名と値を別トークンにします。

要約には画像寸法、メタデータ、ROI、パラメータ、ハフ線分スコア、輪郭形状、不採用理由を表示します。`--verbose` は輪郭計測値と線分端点を追加表示し、`--locale ja` は表示ラベルを日本語にします。解析は候補のコピーや通常の進捗更新を行いません。レポートと画像の保存には `--analysis-output`、エラー診断の保存には別途 `--save-diagnostic` を指定します。

| 終了コード | 意味 |
| --- | --- |
| `0` | 画像ペアの計測が完了。採用・不採用のいずれも含む。 |
| `1` | 設定、入力、処理、保存のエラー。 |
| `2` | 不正なオプションの組み合わせ、または参照画像の欠如（`reference_missing`）。参照不足時は候補判定を行わない。 |

解析では、明示的な `--target`、`--progress-file`、`--debug-image`、情報表示専用モードなど、通常実行用のオプションを受け付けません。組み合わせの詳細は [コマンドリファレンス](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/COMMAND_OPTIONS.md) を参照してください。

## 2. 計測値と不採用理由の解釈

`HoughDetector.analyze(context)` は、処理後の二値マスク、ハフ線分、線分長の総和、全外部輪郭の計測値を `HoughAnalysis` に格納します。`HoughAnalysis.evaluate()` は計測値を変更せずに `CandidateThresholds` を適用します。通常の `detect(context)` も同じ処理を利用し、既存の `DetectionResult` 契約を維持します。

画像全体のハフ線分スコアを $S$、輪郭 $c$ の面積を $A_c$、アスペクト比を $R_c$ とすると、候補条件は従来どおり

$$
S\ge S_{\min}\quad\land\quad\exists c:\ A_c>A_{\min}\ \land\ R_c>R_{\min}
$$

です。アスペクト比は、非退化の最小面積外接矩形の長辺を `max(短辺, 1)` で除した値です。スコアは処理後の ROI マスク全体で計算し、合格した輪郭と線分を対応付ける処理はありません。そのため、高いスコアによってアスペクト比条件を迂回することはできません。

| 不採用理由の識別子 | 意味 |
| --- | --- |
| `no_contours` | 前処理後に外部輪郭が存在しない。 |
| `min_area` | 面積閾値を超える輪郭が存在しない。 |
| `invalid_geometry` | 面積条件を満たす全輪郭で、外接矩形のいずれかの辺長がゼロ。 |
| `min_aspect_ratio` | 面積条件と非退化条件を満たす輪郭のうち、アスペクト比閾値を超えるものが存在しない。 |
| `min_line_score` | 画像全体のハフ線分スコアが閾値未満。 |

輪郭に関する理由は段階的な条件評価に対応し、全輪郭の全不合格条件を網羅する一覧ではありません。スコアの不合格理由は輪郭の理由と併記される場合があります。`DetectionResult.aspect_ratio` は、面積条件を満たし有効な矩形を持つ輪郭の最大比率を保持し、該当する輪郭がなければゼロです。

## 3. 調整案の生成と系列比較

```bash
uv run detect-meteors \
  --analyze-image rawfiles/session/frame002.ORF \
  --reference-image rawfiles/session/frame001.ORF \
  --analysis-progress previous_run/progress.json \
  --tune-params \
  --tuning-config config_examples/parameter_tuning.yaml \
  --comparison-sequence rawfiles/session \
  --known-meteor rawfiles/session/frame002.ORF
```

調整用設定は、パイプライン設定とは別に探索範囲と計算予算を指定します。判定閾値の調整案は輪郭の実測面積・アスペクト比・スコアから導出し、厳密な `>` 境界を保持します。これらの変更では計測値を再利用します。任意の `measurement_grid` に有限個の整数値を指定すると、`diff_threshold`、`hough_threshold`、`hough_min_line_length`、`hough_max_line_gap` を変え、同じ読み込み済み画像・ROI から再計測します。グリッドには元の値も含めます。ROI は固定です。

| 調整設定 | 既定値 | 意味 |
| --- | --- | --- |
| `max_gate_relaxation` | `0.5` | 各判定閾値の下限を「基準値 × `1 - max_gate_relaxation`」とする。 |
| `max_measurements` | `8` | 基準条件を含む対象画像ペアの最大計測回数。 |
| `max_evaluations` | `256` | 基準条件を含む対象画像ペアの最大判定回数。 |
| `max_proposals` | `5` | 返す調整案の最大数。 |
| `max_comparison_pairs` | `100` | 系列比較に用いる完全な画像ペアの最大数。 |
| `max_comparison_measurements` | `600` | 系列比較全体での最大計測回数。 |
| `measurement_grid` | `{}` | 既定では計測パラメータのグリッド探索を行わない。 |

これらは計算予算と探索範囲であり、特定の撮影機材や観測地に対して校正された推奨値ではありません。実行回数、省略案、比較範囲の不足、停止理由を表示します。ハフ線分が存在しない、対象が既に候補である、範囲内に実行可能な変更がない場合には、調整案を返さないことがあります。調整案は自動適用しません。

任意の `--analysis-region X0,Y0,X1,Y1` は、読み込み後の画像座標で始点を含み終点を含まない矩形を指定し、その領域と計測結果を対応付けます。標準 RAW ローダではビニング後の座標です。輪郭は指定領域内の実際の前景画素と重なる必要があります。矩形全体が ROI 外なら `target_outside_roi`、部分的に重なる場合は固定 ROI 内の計測結果を使います。この対応付けだけで流星を同定することはできません。

初期の提案順序は、変更パラメータごとの `abs(変更後 - 変更前) / max(abs(変更前), 1)` の総和によります。系列比較では、返された案のみを共通の完全な隣接ペアで評価します。比較後は、既知正例フレームの不採用数、変更コスト、追加候補数が小さい順に優先します。探索は予算内に限られ、大域的最適性を保証しません。

`--known-meteor` は利用者が付与した正例フレームを表し、複数回指定できます。比較では候補への追加・候補からの脱落と、正例フレームの採用・不採用・未評価を示します。未処理フレームは未評価のまま扱います。追加候補数は偽陽性率ではなく、正例フレームの採用も、当該流星の像が判定の根拠となったことを保証しません。系列比較がなければ候補増加量、正例ラベルがなければ正例フレームの保持は未検証です。

## 4. 解析結果と選択したセッションの保存

調整案を確認した後、第3節の完全なコマンドに次のオプションを追加して再実行し、その実行で返された案の番号を指定します。

```bash
  --analysis-output analysis/review-001 \
  --analysis-proposal 1
```

この抜粋は既存コマンドへの追加部分であり、単独のコマンドではありません。保存先は未作成である必要があり、空ディレクトリやシンボリックリンクを含め既存パスは使用できません。比較によって提案順が変わるため、番号は現在の実行結果に対する1始まりの添字です。`baseline` は現在の実効設定を選択します。`--analysis-proposal` を省略した場合は解析結果のみを保存し、セッション設定は生成しません。

解析結果一式には次を含みます。

- `report.json`：形式 `detect_meteors.analysis`、スキーマバージョン `1`。正確な設定、出所、ROI、メタデータ、計測値、判定、探索予算・実行回数、比較範囲、実行環境、入力のフィンガープリントを記録。
- 可逆圧縮のマスク PNG と、基準条件・調整案のデバッグ PNG。不採用結果も含み、同一計測条件ではマスクを共有。
- `session.yaml`：基準設定または調整案を明示的に選択した場合のみ生成。

主対象画像、設定、元の進捗ファイルには SHA-256 とファイル同一性・変更状態を記録します。比較系列の画像は変更状態のみを記録し、`sha256: null` とします。PNG・設定ファイルにはサイズとハッシュを記録します。入力の変更や消失を検出すると保存は失敗します。参照画像がない状態でも終了コード `2` でレポートを保存できますが、再利用可能な選択済みセッションは生成できません。

通常検出は別途起動します。

```bash
uv run detect-meteors --config analysis/review-001/session.yaml
```

保存する `PipelineConfig` は、正確な閾値、実際の登録済みローダと直列化可能な設定、組み込み Hough 検出器、固定 ROI を保持します。有効なフックや独自出力ハンドラがある場合は、検出器単体と等価なセッションとして保存できません。取得不能なローダ設定や、直列化・復元で値と型を保持できない設定もエラーにします。

保存セッションはワーカ数1の逐次処理を使い、候補・デバッグ画像・進捗を `analysis/review-001/run` 配下の専用絶対パスに出力します。上書きは無効です。`roi_polygon` は読み込み後座標の整数頂点3点以上、または全画像を表す `null` を保持し、`enable_roi_selection: false` で再実行時の対話選択を無効にします。既存設定の既定値は引き続き `enable_roi_selection: true` です。通常実行の `--roi`／`--no-roi` は保存済み ROI を上書きします。セッション移動時には絶対パスを確認し、プラグイン固有の相対パスは作業ディレクトリを基準とすることに注意してください。

## 5. 信頼性・互換性・検証範囲

v1.6.11 では、並列処理での候補保存・`OutputResult` 正規化の失敗も修正しました。`hook_error_mode: warn` の場合も元の例外を呼び出し元へ伝播し、失敗した候補を処理済みとして記録しません。フックのエラー方針はコールバックの失敗に適用し、候補の永続化には適用しません。ワーカ内のバッチ失敗は従来の扱いを維持します。Bash とネイティブ Zsh の補完には、インストール済みコマンドと解析・調整・保存オプションを追加しました。

リリース時の検証記録では、期待失敗なしの681テスト成功、リファクタリング前後の実画像44ペアの一致、リポジトリ内の航空機・流星混在12フレームを用いた制御条件下の調整・保存・再実行を報告しています。これらは回帰確認と操作手順の検証であり、一般的な適合率・再現率のベンチマークではありません。報告の発端となった `P8136507.ORF` は、直前画像 `P8136506.ORF` がないため元の画像ペアとしては再現されていません。

実行時・開発用の依存パッケージも更新しました。バージョン比較と上流のセキュリティ修正の対象範囲は [v1.6.11 変更履歴](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/CHANGELOG_ja.md)、導入と補完設定は [インストールガイド](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/INSTALL_ja.md) を参照してください。

## 参考資料

- [[画像処理アルゴリズム概説|Technical Processing Overview (日本語)]]
- [[フックアーキテクチャ|Technical Processing Overview Hook System Architecture (日本語)]]
- [リリースノート](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/RELEASE_NOTES_1.6_ja.md)
- [設計・検証記録](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/parameter_analysis_1.6.11_ja.md)
- [コマンドリファレンス](https://github.com/shin3tky/detect_meteors/blob/1.6.11/docs/COMMAND_OPTIONS.md)
- [Hough 計測・判定実装](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/detectors/hough_analysis.py)
- [再現 API](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/analysis.py)、[調整](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/tuning.py)、[保存](https://github.com/shin3tky/detect_meteors/blob/1.6.11/meteor_core/analysis_reports.py)

---

最終確認: 2026-11-07 · 対象ソフトウェア: 1.6.11
