# Technical Processing Overview: Hook System Architecture

[[日本語|Technical Processing Overview Hook System Architecture (日本語)]]



## Detector Contract Evolution for Extensibility and ML Readiness

### Abstract

v1.6.1 introduced context/result dataclasses, `ImageLike`, diagnostics, and schema versions. v1.6.4 added output lifecycle methods; v1.6.6 added registry-managed pipeline hooks. v1.6.10 added lightweight ordered-result hooks and aircraft annotations. This page explains the design and current execution semantics, including multiprocessing and compatibility limits. Tooling moved to uv/Ruff in v1.6.0 and added ty in v1.6.8.

## Table of Contents

1. [Problem Statement](#section-1)
2. [Design Decisions](#section-2)
3. [Contract Specifications](#section-3)
4. [Before/After Comparison](#section-4)
5. [ImageLike and Type Conversion](#section-5)
6. [Backward Compatibility](#section-6)
7. [Implementation Example](#section-7)
8. [Hook Architecture](#section-8)
9. [Summary](#section-9)

[References](#references) · [Document Version](#document-version)

<a id="section-1"></a>

## 1. Problem Statement

### 1.1 Limitations of the v1.5.x Detector API

The old call supplied current image, previous image, ROI, and a flat parameter dictionary, then returned a 5-element tuple. New input fields required signature changes, callers depended on tuple order, and diagnostics had no common container. NumPy-oriented contracts complicated direct tensor use.

### 1.2 Design Goals for v1.6.x

Use named context/result fields; keep method signatures stable as metadata evolves; support explicit image conversion; provide scoped parameters and optional diagnostics; and register schema converters where needed. These mechanisms aid migration but cannot make arbitrary old implementations compatible automatically.

<a id="section-2"></a>

## 2. Design Decisions

### 2.1 Why Dataclasses Over Alternatives

Dataclasses offer standard-library field declarations, generated initializers, defaults, and methods without a mandatory validation-model dependency. TypedDict is useful for static dictionary structure; Pydantic adds runtime validation; NamedTuple can have methods and defaults but tuple-style records are less convenient for this evolving mutable contract. Dataclasses themselves do not enforce field types at runtime.

### 2.2 Single Context Object vs Multiple Parameters

`detect(context)` provides named access to images, ROI, parameters, and metadata. Adding an optional context field need not change the detector signature, although callers and converters still need compatible construction. The pipeline’s metadata is nested under `current` and `previous`, with file/frame fields alongside them; use `context.metadata["current"]` for current-image EXIF when supplied.

### 2.3 Why ImageLike Union Type

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ FORMAT ROUND-TRIP TO AVOID                                                             │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Tensor loader -> NumPy conversion -> tensor inference -> NumPy result                  │
│ Unnecessary conversions may copy data or move it between devices                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ ImageLike WITH A COMPATIBLE LOADER / DETECTOR PAIR                                     │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Tensor loader ------------------------> Tensor detector                                │
│                          direct compatible image representation                        │
│                                                                                        │
│ OpenCV detector -> ensure_numpy(): tensor.detach().cpu().numpy()                       │
│ PIL image ------> ensure_numpy(): np.array(image)                                      │
│ NumPy array ----> ensure_numpy(): unchanged                                            │
│                                                                                        │
│ Shape, dtype, channel order and device still need an agreed contract.                  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 1. Image types can travel directly between compatible plugins**

`ImageLike` names NumPy arrays, optional PyTorch tensors, and PIL images. It permits a compatible loader/detector pair to exchange tensors directly; it does not guarantee zero copies or automatic GPU support. The default detector still converts to NumPy and uses OpenCV. Dtype, shape, channel order, range, and device remain part of the plugin contract.

### 2.4 Schema Versioning Strategy

Contracts carry `schema_version`, currently 1. Normalizers return current-version records unchanged or dispatch a registered converter for a different version. Unregistered versions fail, and converters must return the current version. Version tags enable controlled migration; they do not implement migration by themselves or guarantee arbitrary forward compatibility.

### 2.5 metrics vs extras: Separation of Concerns

```text
┌────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ metrics                                │      │ extras                                 │
├────────────────────────────────────────┤      ├────────────────────────────────────────┤
│ duration_ms: 12.5                      │      │ model feature maps                     │
│ num_contours: 3                        │      │ detector-specific confidence           │
│ mask_area: 240                         │      │ aircraft annotations                   │
│                                        │      │                                        │
│ Compare only when definitions          │      │ Arbitrary plugin data                  │
│ and units agree                        │      │ No universal comparability             │
└────────────────────────────────────────┘      └────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ HOUGH METRIC NAME VERSUS MEANING                                                       │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ hough_votes = number of returned segments, not accumulator votes                       │
│ Hough score = total segment length, not calibrated confidence.                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 2. Diagnostics and plugin-specific annotations**

`metrics` holds diagnostics with agreed meanings, such as duration in milliseconds, contour count, and mask area. `extras` holds plugin-specific features and hook annotations. Meaningful cross-detector comparison still requires matching units and definitions. The Hough metric `hough_votes` is the number of returned segments, not accumulator votes; its historical key name must not be mistaken for its meaning.

<a id="section-3"></a>

## 3. Contract Specifications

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

The default RAW path supplies binned `uint16` data, not an inherently 8-bit grayscale contract. `runtime_params` accepts `RuntimeParams` or a dictionary; `metadata` is required, though it can be empty.

### 3.2 DetectionResult

Required fields are `is_candidate`, `score`, `lines`, `aspect_ratio`, and `debug_image` (which can be `None`). `extras` and `metrics` default to independent dictionaries; schema version defaults to 1. Score is detector-defined: Hough uses total segment length, not confidence. `to_dict()` omits the debug image but retains metrics/extras, which may contain non-JSON objects. JSON compatibility is the author’s responsibility.

### 3.3 runtime_params Namespacing

```python
runtime_params = {
    "global": {"diff_threshold": 8, "min_area": 10},
    "detector": {"example": {"custom_threshold": 0.8}},
}
```

`split_runtime_params()` returns the global dictionary and the current plugin’s dictionary. The detector decides how to merge them; Hough uses plugin settings to override global keys. Both flat Hough keys and supported nested `hough` keys can be read, but a complete parameter set is still needed.

<a id="section-4"></a>

## 4. Before/After Comparison

### 4.1 Detector Implementation

```text
┌────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ v1.5.x CALL SHAPE                      │      │ CURRENT CONTRACT                       │
├────────────────────────────────────────┤      ├────────────────────────────────────────┤
│ detect(current, previous,              │      │ detect(DetectionContext)               │
│        roi, params)                    │      │ Images + ROI + runtime params          │
│ Four positional inputs                 │      │ + metadata + schema version            │
│                                        │      │                                        │
│ Tuple return:                          │      │ DetectionResult:                       │
│ flag, score, lines,                    │      │ named fields + metrics                 │
│ aspect, debug                          │      │ + extras + schema version              │
└────────────────────────────────────────┘      └────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ THE CONTRACT CHANGE IS EXPLICIT                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Old detector implementations need updating or an explicit adapter.                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 3. Positional calls become a named context and result**

Old callers passed four positional inputs and unpacked a tuple. Current implementations accept `DetectionContext`, split runtime settings, convert images as needed, and return `DetectionResult`. This enables optional metadata and diagnostics without expanding the method signature. See the complete example in section 7.

### 4.2 Key Differences Summary

| Aspect | Old contract | Current contract |
| --- | --- | --- |
| Input | Four positional arguments | One context |
| Output | Five-element tuple | Named result fields |
| Images | NumPy-oriented | Explicit ImageLike variants |
| Parameters | Flat dictionary | Global/plugin namespaces |
| Metadata | No common slot | Context metadata |
| Diagnostics | Ad hoc | metrics/extras |
| Versioning | No schema tag | Versioned contracts |

<a id="section-5"></a>

## 5. ImageLike and Type Conversion

### 5.1 ensure_numpy Utility

`ensure_numpy()` returns NumPy arrays unchanged, converts PIL images with `np.array`, and tensors with `detach().cpu().numpy()` when PyTorch is available. Unsupported types raise `TypeError`. GPU tensors require transfer to CPU; channel layout, dtype, and contiguity are not automatically normalized. `ensure_tensor()` similarly requires PyTorch and a compatible input.

### 5.2 When to Use Each Type

Use NumPy for OpenCV, tensors for a compatible tensor-based detector, and PIL where image I/O is useful. Direct tensor exchange can avoid unnecessary format conversions when both plugins agree on shape/device; it does not remove model-specific preprocessing or process-transfer costs.

<a id="section-6"></a>

## 6. Backward Compatibility

### 6.1 Migration Path

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. OLD-SHAPED CALL TO A NEW-CONTRACT DETECTOR                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ detect_legacy(current, previous, mask, params)                                         │
│ -> build DetectionContext -> detect(context) -> DetectionResult                        │
│ The adapter logs a deprecation warning                                                 │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. UPDATE CALLERS TO THE CURRENT CONTRACT                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Build DetectionContext -> call detect(context)                                         │
│ Read result.is_candidate / score / lines by name                                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ 3. ADD METADATA AND DIAGNOSTICS                                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Use nested current/previous metadata when supplied                                     │
│ Read result.metrics and plugin-specific extras                                         │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ OLD IMPLEMENTATION IS A DIFFERENT CASE                                                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ A subclass still implementing detect(current,previous,roi,params)                      │
│ is not automatically adapted by detect_legacy. Update or wrap it.                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 4. Migration distinguishes old-shaped calls from old implementations**

`detect_legacy(current, previous, mask, params)` adapts an old-shaped **call** to a new-contract detector and returns `DetectionResult`, logging a deprecation warning. It does not wrap an old subclass whose own `detect()` still expects four arguments or returns a tuple. Such implementations must be updated or explicitly adapted before using the current pipeline. Adopt the context contract first, then add metadata/diagnostics.

### 6.2 Helper Methods in BaseDetector

`build_runtime_params()` wraps flat settings in `global` and the current detector namespace, or converts a `RuntimeParams` object to a dictionary. `split_runtime_params()` also accepts a flat dictionary for global settings and rejects invalid namespace types. Using these helpers avoids inventing a different parameter layout for each detector.

<a id="section-7"></a>

## 7. Implementation Example

This complete minimal detector demonstrates the current contract, configuration type, both ABC methods, parameter merge, and diagnostics. It deliberately uses only a line-score decision; it is not a replacement reproducing the default detector’s area/aspect tests. Supply 2D NumPy-compatible images and appropriate thresholds.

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

## 8. Hook System Architecture (v1.6.4 / v1.6.6)

The current pipeline also includes the v1.6.10 sorted hooks described below.

### 8.1 Problem Statement

Filtering files, transforming images, inspecting results, and reporting output should not require replacing an entire detector or handler. Defined hook boundaries provide access to the relevant contract while preserving the main processing sequence.

### 8.2 Design Goals

Hooks are optional, discoverable, ordered, and configurable. Transform hooks return updated data; observer hooks return `None`. Multiprocessing affects where instances live and where state is shared. Error policy is configurable; the default is to raise, not silently continue.

### 8.3 Hook Architecture Overview

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: discovery and setup                                                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Collect files -> on_file_found -> keep/drop                                            │
│ ROI selection and parameter setup                                                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PAIR PROCESSING (worker when parallel)                                                 │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Load current + previous -> normalize InputContext                                      │
│ on_image_loaded -> DetectionContext -> detector                                        │
│ Normalize DetectionResult -> on_detection_complete                                     │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: output and progress                                                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ on_detection_result (every returned result)                                            │
│ is_candidate? YES -> save_candidate -> OutputResult                                    │
│                    -> on_output_saved -> on_candidate_detected                         │
│               NO  -> skip candidate saving                                             │
│ Record progress for the pair                                                           │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: completed batch                                                          │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Sort this batch by frame_index -> on_batch_results_sorted                              │
│ on_batch_complete                                                                      │
│ Parallel batches arrive in completion order                                            │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ MAIN PROCESS: end of this invocation                                                   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ on_pipeline_complete -> on_all_detections_sorted                                       │
│ Final list is sorted across all completed batches                                      │
│ Merge aircraft extras into existing candidate details                                  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 5. Hook lifecycle with main-process and worker boundaries**

**Diagram notes.** Invocation locations and order. Initial ROI loading is a separate setup step; hooks are not a guarantee that every startup/sample load passes through the pair-processing path.

### 8.4 Two Hook Categories

Pipeline hooks are independently registered plugins. Output lifecycle hooks are methods of the selected handler. Both can observe results, but configuration, process placement, and return contracts differ.

#### 8.4.1 Pipeline Hooks (v1.6.6)

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PARALLEL BATCHES COMPLETE                                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Arrival example: batch B [5,6] -> batch A [1,2]                                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ OUTPUT AND PROGRESS ALREADY RECORDED                                                   │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Sort each batch internally -> on_batch_results_sorted                                  │
│ Append lightweight SortedDetection records (no image/ROI arrays)                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ END OF CURRENT INVOCATION                                                              │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Sort all current records: [1,2,5,6] -> on_all_detections_sorted                        │
│ Includes non-candidates; omit failed pairs with no frame indices                       │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ ANNOTATION, NOT RETROACTIVE CANDIDATE FILTERING                                        │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ aircraft_trail adds likelihood, track ID and evidence in extras                        │
│ Candidate files and counts are already recorded                                        │
│ Resume does not reconstruct previous-run records; Ctrl-C skips final analysis          │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 6. Ordered results after persistence**

| Method | Return / purpose |
| --- | --- |
| `on_file_found(filepath)` | bool: keep/drop normalized absolute file path |
| `on_image_loaded(InputContext)` | Updated context after loading/normalization |
| `on_detection_complete(result, context)` | Updated normalized DetectionResult |
| `on_output_saved(OutputResult)` | None; observe handler return, including skipped saves |
| `on_batch_results_sorted(list[SortedDetection])` | Updated list in the same batch order (v1.6.10) |
| `on_all_detections_sorted(list[SortedDetection])` | Updated list in global frame order (v1.6.10) |

Sorted hooks run in the main process after output/progress. Parallel batch arrival remains completion order, with sorting only within each batch. Sequential batches contain one pair. Final sorting covers results processed in the current invocation, including non-candidates, excluding failures without frame indices; resume does not reconstruct earlier results and Ctrl-C skips final analysis. Sorted hooks should annotate `extras`, not try to reverse candidate saving or counts. The built-in `aircraft_trail` annotates continuity and does not change candidate decisions; its `likelihood_threshold` is currently unused.

#### 8.4.2 Output Handler Hooks (v1.6.4)

`on_detection_result(context_dict, result, filepath)` runs before candidate saving. The dictionary omits image/ROI arrays and includes metadata/runtime settings. `on_candidate_detected(filename, saved, score, aspect_ratio)` runs after saving and output-saved hooks. `on_batch_complete()` and `on_pipeline_complete()` are invoked in the current pipeline; they are not merely reserved methods. Their exceptions follow pipeline hook error policy.

### 8.5 HookRegistry Design

```python
from meteor_core.hooks import HookRegistry

names = HookRegistry.list_available()
hook = HookRegistry.create("aircraft_trail", {})
```

`register()` adds a process-local class override; `discover()` finds available classes. Neither operation automatically enables every hook for a pipeline.

#### Why a Centralized Registry?

```text
┌──────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────────────┐
│ ENTRY POINTS             │   │ LOCAL FILES              │   │ RUNTIME MAP              │
├──────────────────────────┤   ├──────────────────────────┤   ├──────────────────────────┤
│ Installed packages       │   │ ~/.detect_meteors/       │   │ HookRegistry.register()  │
│ detect_meteors.hook      │   │ hook_plugins/*.py        │   │ Current process only     │
└──────────────────────────┘   └──────────────────────────┘   └──────────────────────────┘
              │                              │                              │
              └──────────────────────────────┬──────────────────────────────┘
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ HookRegistry                                                                           │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Lookup name -> configuration -> selected ordered hook instances                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ PROCESS PLACEMENT                                                                      │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Parallel pair hooks: worker-local instances / state                                    │
│ Output and sorted-result hooks: main process                                           │
│ Worker discovery must not rely on inheriting a runtime registration.                   │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 7. Hook discovery and process-local state**

Entry points (`detect_meteors.hook`), `~/.detect_meteors/hook_plugins/`, and runtime overrides use the same lookup pattern as other plugins. For parallel processing, use discoverable classes rather than relying on a runtime registration being inherited by spawned workers. Stateful per-pair hooks have worker-local state; final sorted hooks supply an ordered main-process view.

### 8.6 Hook Configuration

```python
from meteor_core.schema import PipelineConfig, DetectionParams, HookConfig

config = PipelineConfig(
    target_folder="./rawfiles", output_folder="./candidates",
    debug_folder="./debug_masks", params=DetectionParams(),
    hooks=[HookConfig(name="aircraft_trail", config={})],
    hook_error_mode="raise",
)
```

`None` or `[]` invokes no hooks. Ordered names/dictionaries are normalized to `HookConfig`. Accepted error modes are `raise` and `warn`; default is `raise`. Configuration files support the same hook names/configurations.

### 8.7 Error Handling Strategy

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ HOOK FAILURE                                                                           │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ Pipeline plugin hooks and output lifecycle methods use the error policy                │
└────────────────────────────────────────────────────────────────────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────┐      ┌────────────────────────────────────────┐
│ raise (default)                        │      │ warn                                   │
├────────────────────────────────────────┤      ├────────────────────────────────────────┤
│ Wrap as MeteorHookError                │      │ Log a warning                          │
│ Propagate failure                      │      │ Continue processing                    │
│ Processing stops                       │      │                                        │
│                                        │      │ Does not roll back                     │
│ Use when skipping an                   │      │ changes made before failure            │
│ essential hook is invalid              │      │ Choose intentionally                   │
└────────────────────────────────────────┘      └────────────────────────────────────────┘
┌────────────────────────────────────────────────────────────────────────────────────────┐
│ NOTIFICATION-ONLY EXTENSIONS                                                           │
├────────────────────────────────────────────────────────────────────────────────────────┤
│ A notifier can also catch its own transport failures.                                  │
│ Transform and filter failures may change the validity of results.                      │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

**Figure 8. Hook errors: propagate or warn and continue**

`raise` wraps a hook failure in `MeteorHookError` and propagates it; `warn` logs and continues. For notification-only hooks, local exception handling can preserve results. For essential filters or transformations, silently skipping a failure may invalidate the run, so choose policy deliberately. “Warn” does not roll back changes a hook made before failing.

### 8.8 Hook Implementation Example

This example has a declared configuration type, stores it through `DataclassHook`, and supplies safe mutable defaults. It filters filenames and logs lifecycle events; it does not send external telemetry. Save it in the hook directory or declare an entry point for worker discovery. Arbitrary sorted `extras` are not automatically persisted by the built-in progress writer; the current special merge covers `extras["aircraft"]` for candidate details.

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

### 8.9 Design Decisions Summary

Separate plugin hooks from handler methods; resolve hooks consistently; configure error behavior; preserve transform return contracts; and make process/state placement explicit. Sorted post-processing provides temporal context after persistence, with different capabilities from per-pair candidate adjustment.

<a id="section-9"></a>

## 9. Summary

### Detector Contract Evolution (v1.6.1)

Named dataclasses stabilize method signatures and carry metadata, diagnostics, and versions. Image conversion is explicit, scores remain detector-specific, and adapters have defined limits.

### Hook System (v1.6.4 / v1.6.6)

Optional hooks filter, transform, observe, and annotate. v1.6.10’s ordered results enable current-run temporal analysis in the main process, including aircraft continuity annotations. They do not replace saved outputs or restore pre-resume history.

<a id="references"></a>

## References

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]]
- [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]

- [docs/PLUGIN_AUTHOR_GUIDE.md](https://github.com/shin3tky/detect_meteors/blob/7625b0a/docs/PLUGIN_AUTHOR_GUIDE.md)
- [docs/RELEASE_NOTES_1.6.md](https://github.com/shin3tky/detect_meteors/blob/7625b0a/docs/RELEASE_NOTES_1.6.md)
- [meteor_core/schema.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/schema.py)
- [meteor_core/pipeline.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/pipeline.py)
- [meteor_core/hooks/base.py](https://github.com/shin3tky/detect_meteors/blob/7625b0a/meteor_core/hooks/base.py)

### Hook System References (from PLUGIN_AUTHOR_GUIDE)

The guide includes discovery, file/image/result/output hooks, and sorted-result hooks. Consult the version-pinned guide for implementation details, rather than relying on section numbers from a previous edition.

### External References

- [Python dataclasses](https://docs.python.org/3/library/dataclasses.html)
- [PEP604: Union types](https://peps.python.org/pep-0604/)

<a id="document-version"></a>

## Document Version

Reviewed edition:2026-10-06, software 1.6.10.

Predecessor: [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]]

### Revision History

| Edition | Changes |
| --- | --- |
| 2025-12 | Detector contract and initial hook overview |
| 2026-10-06 | Source review, corrected contracts/examples, sorted hook semantics, Japanese edition |

---

Last reviewed: 2026-10-06 · Software version: 1.6.10
