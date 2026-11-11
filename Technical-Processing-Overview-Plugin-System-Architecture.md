# Technical Processing Overview: Plugin System Architecture

[[日本語|Technical Processing Overview Plugin System Architecture (日本語)]]

Reviewed against v1.6.12 (source tag: `1.6.12`). Version numbers attached to features describe their introduction, not the current API contract.

Terminology and notation follow the [[Technical Terminology|Technical Terminology]] page. Code identifiers and existing page URLs retain their spelling.

Figures are schematic illustrations. The numbered notes specify the operations, exact values and applicable conditions.

## Plugin Architecture and Internationalization

### Abstract

Versions 1.5.6–1.5.13 introduced modular plugins, typing improvements, ABC-based interfaces, registries, diagnostics, and localization. The historical milestones are retained here, while code examples use the 1.6.12 contract. Old tuple or array-returning examples should not be copied as new plugin APIs. See [[Technical Processing Overview|Technical Processing Overview]].

## 1. Introduction

### 1.1 Evolution from v1.5.3

| Version | Addition |
| --- | --- |
| 1.5.6 | Input/detector/output plugins |
| 1.5.7 | TypedDict-based static descriptions |
| 1.5.8–1.5.9 | flake8/Black and project configuration |
| 1.5.10 | ABC interfaces |
| 1.5.11–1.5.12 | Case-insensitive registries and diagnostics |
| 1.5.13 | Localized UI |
| 1.6.0–1.6.1 | Ruff/uv and dataclass contracts |
| 1.6.8 | ty type checking |
| 1.6.12 | Worker plugin and converter selection, versioned pipeline files, and detector result compatibility errors |

### 1.2 Document Scope

This page covers plugin categories, configuration, discovery, registries, error reporting, and localization. The detector context/result contract and pipeline hooks are explained in [[Hook System Architecture|Technical Processing Overview Hook System Architecture]].

### 1.3 System Architecture

![Figure 1. Plugin classes, registries, and contracts](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-03.png)

**Figure 1. Plugin classes, registries, and contracts**

**1 — Input.** `BaseInputLoader.load(filepath)` returns `InputContext`; `LoaderRegistry` selects the loader (default: `raw`).

**2 — Detector.** `BaseDetector.detect(context)` returns `DetectionResult`; `DetectorRegistry` selects the detector (default: `hough`).

**3 — Output.** `BaseOutputHandler.save_candidate(...)` returns `OutputResult`; `OutputHandlerRegistry` selects the handler (default: `file`).

Discovery checks built-ins, sorted entry points, then sorted local files. Runtime registrations override name lookup only in their own process. `MeteorDetectionPipeline` coordinates the named plugins and versioned contracts.

**Diagram notes.** Registry-mediated plugin selection. Hooks are a separate extension category using `HookRegistry`.

## 2. Plugin Architecture Design (v1.5.6)

### 2.1 Design Goals

Separate loading, detection, and persistence; discover third-party implementations by name; share interface defaults; and check configurations at creation. Type hints assist static analysis and IDEs. They do not compile Python code or validate every field at runtime. Dataclass and optional Pydantic helper bases provide different configuration checks.

### 2.2 Plugin Categories

![Figure 2. Built-ins and possible extensions](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-35.png)

**Figure 2. Built-ins and possible extensions**

**1 — Input.** Built-in `RawImageLoader` (`raw`); possible extensions include FITS, processed images and video-derived files, with their own format/metadata/config semantics.

**2 — Detection.** Built-ins are `HoughDetector` (`hough`) and `SimpleThresholdDetector`; learned models, templates or temporal analysis are possible extensions with detector-specific image layouts and score meanings.

**3 — Output.** Built-in `FileOutputHandler` (`file`); databases, cloud persistence or notifications are possible extensions returning `OutputResult`. Progress stays with the pipeline. Dashed extensions are not installed capabilities; streams can also require file-collection changes.

Built-in input is `RawImageLoader` (`raw`), built-in detectors are `HoughDetector` (`hough`) and `SimpleThresholdDetector` (`simple_threshold`), and built-in output is `FileOutputHandler` (`file`). FITS/video loading, learned detectors, databases, cloud storage, and notifications are possible extensions, not automatically available services. The file-oriented pipeline may need more changes for continuous streams.

### 2.3 Discovery Mechanisms

Discovery populates a cache of classes. Resolution chooses a class by name; construction supplies its configuration. These are separate operations.

#### Discovery Order

![Figure 3. Deterministic discovery: the first valid name wins](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-36.png)

**Figure 3. Deterministic discovery: the first valid name wins**

**1 — Built-ins.** Discover `raw`, `hough`, `simple_threshold` and `file` first.

**2 — Packages.** Sort entry points by name in `detect_meteors.input`, `.detector` and `.output`.

**3 — Local files.** Sort filenames under `~/.detect_meteors/input_plugins/`, `detector_plugins/` and `output_plugins/`.

**4 — Cache.** Require the category subclass and a nonempty `plugin_name`. The first valid name wins; later duplicates warn without replacing it. Runtime registration is a separate lookup override.

Built-ins → entry points sorted by name → local `.py` files sorted by filename. Later duplicate plugin names are warned about and ignored. Entry-point groups are `detect_meteors.input`, `detect_meteors.detector`, and `detect_meteors.output`; local directories are `~/.detect_meteors/input_plugins`, `detector_plugins`, and `output_plugins`. Classes must meet the category’s subclass/name contract, not merely have an arbitrary `plugin_name` attribute.

#### Resolution Priority

![Figure 4. Name resolution uses a separate runtime override](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-37.png)

**Figure 4. Name resolution uses a separate runtime override**

**1 — Normalize.** `Registry.get(name)` lowercases the plugin name.

**2 — Runtime map.** If the current process has a runtime registration, return that class.

**3 — Discovery.** Otherwise return the discovered class or raise `KeyError` with available names.

**4 — Construct.** `Registry.create(name, config)` resolves the class, coerces config and constructs the instance.

`Registry.get()` checks runtime registrations first, then discovered plugins. A runtime registration overrides a discovered name in that process's registry.

### 2.4 Worker Setup (v1.6.12)

For parallel runs, the main process resolves the input loader, detector, and hook classes before submitting batches. A spawned worker loads those selected classes, including importable runtime overrides and local plugin files, and installs the captured schema converter tables. It restores serialized loader and detector state and creates pair hook instances for each batch. The output handler runs in the main process.

Define worker classes in importable modules and register module-level converter functions before starting the run. Keep local plugin files accessible and unchanged throughout processing, and make loader and detector state serializable. A changed local source, an import failure, or an unserializable state produces a configuration error. [Worker setup implementation](https://github.com/shin3tky/detect_meteors/blob/1.6.12/meteor_core/_worker_plugins.py)

## 3. Input Loader Plugins

### 3.1 Interface Definition

`BaseInputLoader[ConfigType]` requires `load(filepath: str) -> InputContext`. `get_info()` returns descriptive plugin information. `DataclassInputLoader` and `PydanticInputLoader` validate the declared configuration type. Metadata-only extraction is an optional separate `BaseMetadataExtractor` capability.

### 3.2 RawImageLoader (Default)

The default loader averages the RAW mosaic into a 2×2-binned `uint16` image and returns it with path, metadata, and loader information. Optional normalization returns `float32` in [0,1]. RAW support depends on LibRaw and the file contents; a listed extension does not guarantee every camera/CFA layout is supported.

### 3.3 Custom Loader Development

This example requires Astropy as an extra dependency and returns the current contract. It copies data before the FITS file closes. Pixel range, ROI geometry, file collection, and detector thresholds must be configured for the new format; adding the loader alone does not make the CLI collect arbitrary file extensions.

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

## 4. Detector Plugins

### 4.1 Interface Definition

`BaseDetector.detect(context: DetectionContext) -> DetectionResult` is the current contract. The ABC also requires `compute_line_score(mask, hough_params)`. `build_runtime_params()` wraps flat parameters; `split_runtime_params()` obtains global and plugin-specific settings. Base `validate_params()` checks that parameters are a dictionary; detector-specific validation belongs to the implementation.

### 4.2 HoughDetector (Default)

The default detector uses differencing, binary thresholding, ROI masking, opening, whole-mask Hough segment-length scoring, and contour filtering in that order. It returns diagnostics and an optional candidate debug image. See [[Technical Processing Overview|Technical Processing Overview]] for the exact acceptance test.

The v1.6.11 `HoughDetector.analyze()` and `HoughAnalysis.evaluate()` methods are built-in Hough analysis APIs. They add no abstract method to `BaseDetector` and do not automatically enable analysis/tuning for other detectors. See [[Missed-Meteor Analysis and Parameter Tuning|Technical Processing Overview Missed-Meteor Analysis and Parameter Tuning]].

### 4.3 Custom Detector Development

A custom detector must declare a nonempty `plugin_name`, a supported `ConfigType`, and both abstract methods. A learned detector can return confidence as its own score, but consumers must not assume scores are comparable with Hough segment-length scores. Model loading, tensor layout, normalization, weights, and inference dependencies are plugin responsibilities. The runnable current-contract example is in [[Hook System Architecture|Technical Processing Overview Hook System Architecture]], section 7.

### 4.4 Incompatible Detector Results (v1.6.12)

The pipeline normalizes the detector's return to `DetectionResult` schema version 1. An incompatible return type, unsupported version without a converter, or failed conversion raises `MeteorDetectorCompatibilityError`, a subclass of `MeteorConfigError`. The affected pair stays unrecorded. See [[Resume Capability|System Architecture & Philosophy#resume-capability]] for retrying the pair and handling records from older versions.

## 5. Output Handler Plugins

### 5.1 Interface Definition

`save_candidate(source_path, filename, debug_image=None, roi_polygon=None) -> OutputResult` reports whether and where output was saved. `save_debug_image(debug_image, filename, roi_polygon=None) -> str` returns the debug path. The ABC requires both. Optional lifecycle methods observe detection results, candidates, batches, and pipeline completion.

### 5.2 FileOutputHandler (Default)

The file handler copies the source candidate and saves debug images with optional ROI overlays. It can skip existing files unless overwrite is enabled. Its result separates `saved`, `output_path`, and `debug_path`; do not test the dataclass’s truthiness as a save flag. Progress JSON is managed separately by `ProgressManager`.

### 5.3 Custom Handler Development

Subclassing the file handler preserves both save methods and `FileOutputConfig`. This example adds logging without changing persistence. A network notifier could use the same lifecycle method, handling its own transport errors; no notification service is enabled by this example.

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

## 6. Type Safety and ABC Migration (v1.5.7, v1.5.10)

### 6.1 TypedDict Implementation (v1.5.7)

TypedDict describes dictionary keys for static type checkers. It does not validate instances at runtime. Historical TypedDict examples must be distinguished from current `DetectionResult`, which is a dataclass. Current contracts add named attributes, defaults, methods, and schema versions.

### 6.2 Protocol to ABC Migration (v1.5.10)

![Figure 5. Protocol and ABC: different interface contracts](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-38.png)

**Figure 5. Protocol and ABC: different interface contracts**

**1 — Protocol.** Structural compatibility uses matching methods/attributes without required inheritance; protocols can define methods/defaults and provide limited `@runtime_checkable` checks.

**2 — ABC.** This project requires explicit inheritance and implemented abstract methods for instantiation; default methods can be shared and registries check subclasses. Both support static tools; neither validates every data field.

Protocols describe structural compatibility; ABCs require explicit inheritance and prevent instantiating a class with unimplemented abstract methods. Both can provide methods and defaults, and `@runtime_checkable` protocols can support limited runtime checks. IDE support is not exclusive to ABCs. This project uses ABC subclass checks to make discovery and plugin validation explicit.

## 7. Registry System (v1.5.11-1.5.12)

### 7.1 Unified Registry Pattern

Registries inherit `PluginRegistryBase` for discovery caching, runtime registration, removal, and listing. Category subclasses supply validation and instance construction. `discover(force=True)` refreshes discovered classes; runtime overrides are separate.

### 7.2 Case-Insensitive Lookup (v1.5.11)

```python
from meteor_core.inputs import LoaderRegistry
from meteor_core.detectors import DetectorRegistry

assert LoaderRegistry.get("raw") is LoaderRegistry.get("RAW")
assert DetectorRegistry.get("hough") is DetectorRegistry.get("HOUGH")
```

### 7.3 Configuration Coercion

![Figure 6. Configuration coercion before construction](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-39.png)

**Figure 6. Configuration coercion before construction**

**1 — `None`.** Construct `ConfigType()`; missing required fields can raise an error.

**2 — Dataclass.** Coerce a mapping into the declared dataclass type; annotations alone do not validate every numeric constraint.

**3 — Pydantic.** Coerce a mapping into a validated model.

**4 — Matching instance.** Pass it through unchanged.

**5 — Incompatible value.** Raise a configuration error before plugin construction.

`None` uses a zero-argument `ConfigType()` when available; a mapping is converted to the declared dataclass or Pydantic model; an already matching instance passes through. Required fields must still be supplied. Unknown fields and incompatible types are rejected or handled according to the config contract; dataclass type hints alone do not validate every numeric value. Pydantic support is optional at the module level.

## 8. Error Handling and Diagnostics (v1.5.12)

### 8.1 Exception Hierarchy

![Figure 7. Exception hierarchy and diagnostic context](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-40.png)

**Figure 7. Exception hierarchy and diagnostic context**

**1 — Hierarchy.** `MeteorError` has load, validation, hook, config, output and progress subclasses. `MeteorUnsupportedFormatError` derives from `MeteorLoadError`; `MeteorWriteError` derives from `MeteorOutputError`.

**2 — Diagnostics.** Message, filepath, original error and context feed `get_diagnostic_info()` → `DiagnosticInfo` → `format_for_issue()`. The report is generated locally and is not submitted automatically.

Errors carry context, file path when applicable, and an original exception. `get_diagnostic_info()` and `format_for_issue()` expose structured diagnostics.

### 8.2 Logging

Modules use Python logging with per-module loggers. Debug records describe internal work; info records normal events; warnings recoverable issues; errors failures. Parameterized logging delays string interpolation. Logging an event is distinct from persisting detector `metrics` or producing a diagnostic report.

### 8.3 Diagnostic Reporting

`DiagnosticInfo` includes software/Python/platform information, timestamp, applicable file details, error type/text, original error information, dependency versions, and extra context. It formats Markdown suitable for an issue report; generated values describe the actual run. Labels can be localized, while exception text may remain English. A report is not automatically sent anywhere.

## 9. Internationalization (v1.5.13)

### 9.1 Localization Policy

![Figure 8. Localization boundaries](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-41.png)

**Figure 8. Localization boundaries**

**1 — Localizable.** Catalogs translate available progress text, prompts, user summaries, warning/error labels and diagnostic headings.

**2 — Stable.** Plugin/config names, file names, paths, code symbols and catalog keys stay consistent. Logs and exception text are generally English; report labels can translate.

Progress, prompts, summaries, and user-facing warning/error labels can be localized. Internal logs, exception text, identifiers, and filesystem names generally stay stable in English. Diagnostic report headings can also be localized; they are not English-only. Technical identifiers remain unchanged in examples, while surrounding explanations can use Japanese terminology.

### 9.2 Locale Selection

![Figure 9. Locale selection, then message fallback](https://raw.githubusercontent.com/wiki/shin3tky/detect_meteors/images/technical-walkthrough/figure-42.png)

**Figure 9. Locale selection, then message fallback**

**1 — Selection.** CLI `--locale`, then `DETECT_METEORS_LOCALE`, then English default; no automatic operating-system-locale step.

**2 — Message fallback.** Normalize, then try full locale → language-only → English, for example `ja_JP` → `ja-jp` → `ja` → `en`.

**3 — Missing key.** Return the key itself if no catalog supplies it. Direct `get_message()` calls must specify their desired locale.

CLI `--locale` → `DETECT_METEORS_LOCALE` environment variable → English. There is no automatic operating-system-locale step. Message lookup normalizes case and separators, tries the full locale, then its language, then English. `get_message()` itself defaults to English; it does not independently read the environment. If a key is absent everywhere, the key itself is returned.

### 9.3 Message Catalog Format

```yaml
ui:
  run:
    summary: "{count, plural, =0 {Complete! No candidates extracted} one {Found # candidate} other {Found # candidates}}"
```

Catalogs live under `meteor_core/locales/<locale>/messages.yaml`. A lightweight formatter supports the project’s ICU-style plural/placeholder subset; it is not a complete ICU MessageFormat engine. Preserve keys and interpolation fields when translating.

### 9.4 Adding New Languages

Create `meteor_core/locales/<language>/__init__.py` and `messages.yaml`, translate from the English keys, and test with `--locale <language>`. Verify packaged resources and plural behavior; adding a catalog does not automatically add every language’s CLDR plural category to the formatter. Missing keys fall back to English.

### 9.5 API Usage

```python
from meteor_core.i18n import get_message

message = get_message("ui.pipeline.found_files", locale="ja", count=42)
summary = get_message("ui.run.summary", locale="en", count=1)
```

Pass the desired locale explicitly in direct API use. The same key resolves to translated text when available.

## 10. Summary

Plugins separate file loading, detection, and output; registries combine deterministic discovery with process-local overrides. Current extensions should return versioned dataclass contracts, validate their configuration, and document image/score semantics. Localization improves user-facing messages without changing technical identifiers.

## References

### Plugin Development

- [docs/PLUGIN_AUTHOR_GUIDE.md](https://github.com/shin3tky/detect_meteors/blob/1.6.12/docs/PLUGIN_AUTHOR_GUIDE.md)
- [Python Packaging entry points](https://packaging.python.org/en/latest/specifications/entry-points/)

### Type System

- [Python typing](https://docs.python.org/3/library/typing.html)
- [PEP589: TypedDict](https://peps.python.org/pep-0589/)
- [Python dataclasses](https://docs.python.org/3/library/dataclasses.html)

### Internationalization

- [meteor_core/i18n.py](https://github.com/shin3tky/detect_meteors/blob/1.6.12/meteor_core/i18n.py)
- [ICU MessageFormat reference](https://unicode-org.github.io/icu/userguide/format_parse/messages/) — broader specification; the project implements a subset.

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]]
- [[Metadata-Informed Parameter Estimation (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]]
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]
- [[Hook System Architecture|Technical Processing Overview Hook System Architecture]]

## Document Version

Reviewed edition: 2026-11-11, software 1.6.12.

Predecessor: [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]]

Successor: [[Hook System Architecture|Technical Processing Overview Hook System Architecture]]

---

Last reviewed: 2026-11-11 · Software version: 1.6.12
