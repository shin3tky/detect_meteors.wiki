# Technical Processing Overview: Hook System Architecture

## Detector Contract Evolution for Extensibility and ML Readiness

### Abstract

Version 1.6.x introduces significant architectural enhancements to support detector extensibility, ML integration, and pipeline observability. The key additions include:

- **v1.6.1**: Restructured detector contract with ``DetectionContext`` and ``DetectionResult`` dataclasses, ``ImageLike`` type alias for multi-framework support, and schema versioning for forward-compatible evolution
- **v1.6.4**: Output Handler lifecycle hooks (``on_detection_result``, ``on_candidate_detected``) for real-time notifications and telemetry
- **v1.6.6**: Pipeline Hook System with ``HookRegistry`` for centralized hook discovery and execution across the processing pipeline

This document explains the design rationale, compares previous and new approaches, and describes the tradeoffs considered for both the detector contract evolution and the hook architecture.

Development tooling was also modernized in v1.6.0 (pip/black/flake8 → uv/Ruff); see [RELEASE_NOTES_1.6](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.6.md) for details.

For the complete system architecture, see [[Technical Processing Overview|Technical Processing Overview]].

---

## Table of Contents

**Part I: Detector Contract Evolution (v1.6.1)**
1. [Problem Statement](#1-problem-statement)
2. [Design Decisions](#2-design-decisions)
3. [Contract Specifications](#3-contract-specifications)
4. [Before/After Comparison](#4-beforeafter-comparison)
5. [ImageLike and Type Conversion](#5-imagelike-and-type-conversion)
6. [Backward Compatibility](#6-backward-compatibility)
7. [Implementation Example](#7-implementation-example)

**Part II: Hook System Architecture (v1.6.4 / v1.6.6)**
8. [Hook System Architecture](#8-hook-system-architecture-v164--v166)

**Appendix**
9. [Summary](#9-summary)
10. [References](#references)
11. [Document Version](#document-version)

---

## 1. Problem Statement

### 1.1 Limitations of the v1.5.x Detector API

The v1.5.x detector interface used positional parameters:

```python
# v1.5.x signature
def detect(
    self,
    current_image: np.ndarray,
    previous_image: np.ndarray,
    roi_mask: np.ndarray,
    params: Dict[str, Any],
) -> Tuple[bool, float, List, float, Optional[np.ndarray]]:
```

This design created several problems for detector authors and the framework itself:

| Problem | Impact |
|---------|--------|
| **Rigid signature** | Adding a new input (e.g., EXIF metadata) requires changing all detector implementations |
| **Unstructured output** | Tuple return forces callers to remember positional semantics; no room for optional diagnostics |
| **numpy-only images** | ML-based detectors must convert ``torch.Tensor`` → ``numpy`` → ``torch.Tensor`` round-trip |
| **No versioning** | Schema changes break all plugins simultaneously with no migration path |
| **Flat parameters** | No namespace separation between global and detector-specific settings |

### 1.2 Design Goals for v1.6.x

1. **Extensibility without breakage**: Add new fields to inputs/outputs without changing existing detector code
2. **Structured contracts**: Replace tuples with named fields for clarity and IDE support
3. **ML framework interoperability**: Accept PyTorch tensors and PIL images natively
4. **Gradual migration**: Provide adapters so existing code continues to work
5. **Future-proof versioning**: Enable schema evolution across major versions

---

## 2. Design Decisions

### 2.1 Why Dataclasses Over Alternatives

We evaluated several approaches for structuring detector inputs and outputs:

| Approach | Pros | Cons | Decision |
|----------|------|------|----------|
| **Positional args** (v1.5.x) | Simple, familiar | Rigid, error-prone, no extensibility | Rejected |
| **TypedDict** | Lightweight, dict-compatible | No default values, no methods, weak runtime validation | Rejected |
| **Pydantic model** | Rich validation, serialization | Heavy dependency, complex for simple use cases | Rejected |
| **@dataclass** | Stdlib, defaults, methods, IDE support, minimal overhead | Slightly more boilerplate than dict | **Chosen** |
| **NamedTuple** | Immutable, lightweight | No default values in older Python, no methods | Rejected |

**Rationale**: ``@dataclass`` provides the best balance of simplicity, extensibility, and IDE support without adding external dependencies. Plugin authors get autocomplete for all fields, and we can add methods like ``to_dict()`` for serialization.

### 2.2 Single Context Object vs Multiple Parameters

```
# Alternative A: Keep separate parameters, add more
def detect(self, current, previous, roi, params, metadata, config, ...):

# Alternative B: Single context object (chosen)
def detect(self, context: DetectionContext) -> DetectionResult:
```

**Why we chose Alternative B**:

1. **Signature stability**: Adding ``temporal_context`` or ``camera_profile`` in v2.0 requires no signature change
2. **Named access**: ``context.metadata["focal_length"]`` is clearer than remembering that metadata is the 5th argument
3. **Optional fields with defaults**: New fields can have defaults, so existing detectors ignore them
4. **Testing simplicity**: Create a ``DetectionContext`` fixture once, reuse across tests

### 2.3 Why ImageLike Union Type

Traditional OpenCV pipelines use ``np.ndarray`` exclusively. However:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ML DETECTOR DATA FLOW                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Without ImageLike (v1.5.x):                                                │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐               │
│  │ Loader   │───▶│ numpy    │───▶│ torch    │───▶│ numpy    │               │
│  │ (torch)  │    │ convert  │    │ inference│    │ convert  │               │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘               │
│                       ▲                              │                      │
│                       └──────── Wasteful copies ─────┘                      │
│                                                                             │
│  With ImageLike (v1.6.x):                                                   │
│  ┌──────────┐    ┌──────────────────────────────┐                           │
│  │ Loader   │───▶│ torch.Tensor passed directly │                           │
│  │ (torch)  │    │ to ML detector               │                           │
│  └──────────┘    └──────────────────────────────┘                           │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Figure 1**: Data flow comparison between v1.5.x numpy-only approach and v1.6.x ``ImageLike`` approach. The new design eliminates wasteful format conversions for ML detectors.

**Design choice**: ``ImageLike = Union[np.ndarray, torch.Tensor, PIL.Image.Image]``

- Detectors that need numpy call ``ensure_numpy()`` — one-line conversion
- ML detectors can use tensors directly without round-trip conversion
- PIL support enables direct web/file I/O integration

**Tradeoff accepted**: Detectors must handle type checking or use the conversion utility. This is a small burden compared to the performance gain for ML pipelines.

### 2.4 Schema Versioning Strategy

Rather than breaking all plugins on major changes, we embed version information:

```python
@dataclass
class DetectionContext:
    # ... fields ...
    schema_version: int = 1  # Increment on breaking changes

@dataclass  
class DetectionResult:
    # ... fields ...
    schema_version: int = 1
```

**Why embed version in the dataclass, not externally?**

1. **Self-describing**: A serialized result carries its own version
2. **Migration logic**: Pipeline can dispatch to version-specific handlers
3. **Gradual rollout**: v1 and v2 detectors can coexist during transition

**Future migration example**:

```python
def process_result(result: DetectionResult):
    if result.schema_version == 1:
        result = migrate_v1_to_v2(result)
    # Process with v2 schema
```

### 2.5 metrics vs extras: Separation of Concerns

We split detector output data into two dictionaries:

| Field | Purpose | Cross-detector comparison |
|-------|---------|---------------------------|
| ``metrics`` | Standard diagnostics (timing, counts) | ✓ Yes — normalized keys |
| ``extras`` | Detector-specific data (feature maps, debug info) | ✗ No — arbitrary structure |

**Why not a single ``extra_data`` dict?**

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BENCHMARKING SCENARIO                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Single dict (rejected):                                                    │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ extras = {                                                          │    │
│  │   "duration_ms": 12.5,        # Standard                            │    │
│  │   "num_contours": 3,          # Standard                            │    │
│  │   "yolo_confidence": 0.92,    # YOLO-specific                       │    │
│  │   "hough_accumulator": [...], # Hough-specific                      │    │
│  │ }                                                                   │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│  Problem: How does benchmarking code know which keys are                    │
│  comparable across detectors?                                               │
│                                                                             │
│  Separated dicts (chosen):                                                  │
│  ┌───────────────────────────┐  ┌─────────────────────────────────────┐     │
│  │ metrics = {               │  │ extras = {                          │     │
│  │   "duration_ms": 12.5,    │  │   "yolo_confidence": 0.92,          │     │
│  │   "num_contours": 3,      │  │   "hough_accumulator": [...],       │     │
│  │ }                         │  │ }                                   │     │
│  └───────────────────────────┘  └─────────────────────────────────────┘     │
│  ▲ Always comparable            ▲ Detector-specific, ignored                │
│                                   in cross-detector comparison              │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Figure 2**: Comparison of single dict vs separated dicts approach. The separated design enables consistent cross-detector benchmarking by distinguishing standard ``metrics`` from detector-specific ``extras``.

---

## 3. Contract Specifications

### 3.1 DetectionContext

```python
from dataclasses import dataclass
from typing import Any, Dict, Union
import numpy as np

ImageLike = Union["np.ndarray", "torch.Tensor", "Image.Image"]
DETECTION_CONTEXT_SCHEMA_VERSION = 1

@dataclass
class DetectionContext:
    """Bundles all inputs required for meteor detection."""
    
    current_image: ImageLike        # Current frame (grayscale, 8-bit)
    previous_image: ImageLike       # Previous frame for temporal differencing
    roi_mask: Any                   # Region of interest mask
    runtime_params: Dict[str, Any]  # Namespaced parameters (see 3.3)
    metadata: Dict[str, Any]        # EXIF data, file info, camera profile
    schema_version: int = DETECTION_CONTEXT_SCHEMA_VERSION
```

### 3.2 DetectionResult

```python
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

DETECTION_RESULT_SCHEMA_VERSION = 1

@dataclass
class DetectionResult:
    """Structured output from detector execution."""
    
    is_candidate: bool                          # Meteor candidate detected?
    score: float                                # Detection confidence
    lines: List[Tuple[int, int, int, int]]      # Line segments (x1, y1, x2, y2)
    aspect_ratio: float                         # Max contour aspect ratio
    debug_image: Optional[Any]                  # Visualization for debugging
    extras: Dict[str, Any] = field(default_factory=dict)   # Detector-specific
    metrics: Dict[str, Any] = field(default_factory=dict)  # Standard diagnostics
    schema_version: int = DETECTION_RESULT_SCHEMA_VERSION

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to JSON-compatible dictionary."""
        return {
            "is_candidate": self.is_candidate,
            "score": self.score,
            "lines": self.lines,
            "aspect_ratio": self.aspect_ratio,
            "extras": self.extras,
            "metrics": self.metrics,
            "schema_version": self.schema_version,
        }
```

### 3.3 runtime_params Namespacing

Parameters are organized into namespaces to prevent collisions between global settings and detector-specific overrides:

```python
runtime_params = {
    "global": {
        "diff_threshold": 30,
        "min_area": 100,
        "hough": {"threshold": 50, "min_line_length": 30},
    },
    "detector": {
        "my_custom": {  # Detector-specific namespace
            "custom_threshold": 0.8,
        },
    },
}
```

**Why namespacing?**

- A user can set global defaults while overriding specific values for one detector
- Detectors don't accidentally read each other's custom parameters
- Configuration files remain organized and readable

---

## 4. Before/After Comparison

### 4.1 Detector Implementation

```python
# ═══════════════════════════════════════════════════════════════════
# v1.5.x APPROACH
# ═══════════════════════════════════════════════════════════════════

class HoughDetectorV15:
    def detect(
        self,
        current_image: np.ndarray,
        previous_image: np.ndarray,
        roi_mask: np.ndarray,
        params: Dict[str, Any],
    ) -> Tuple[bool, float, List, float, Optional[np.ndarray]]:
        # Extract parameters from flat dict
        threshold = params.get("diff_threshold", 30)
        
        # ... detection logic ...
        
        # Return tuple — caller must remember order
        return (is_candidate, score, lines, aspect_ratio, debug_image)


# ═══════════════════════════════════════════════════════════════════
# v1.6.x APPROACH
# ═══════════════════════════════════════════════════════════════════

class HoughDetectorV16(BaseDetector):
    def detect(self, context: DetectionContext) -> DetectionResult:
        # Type-safe image access with optional conversion
        current = ensure_numpy(context.current_image)
        previous = ensure_numpy(context.previous_image)
        
        # Namespaced parameter access
        global_params, detector_params = self.split_runtime_params(
            context.runtime_params
        )
        threshold = global_params.get("diff_threshold", 30)
        
        # Access EXIF metadata if available
        focal_length = context.metadata.get("focal_length")
        
        # ... detection logic ...
        
        # Structured return with diagnostics
        return DetectionResult(
            is_candidate=is_candidate,
            score=score,
            lines=lines,
            aspect_ratio=aspect_ratio,
            debug_image=debug_image,
            metrics={"duration_ms": elapsed, "num_contours": len(contours)},
        )
```

### 4.2 Key Differences Summary

| Aspect | v1.5.x | v1.6.x |
|--------|--------|--------|
| **Signature** | 4 positional params | Single ``DetectionContext`` |
| **Return type** | 5-element tuple | ``DetectionResult`` dataclass |
| **Image types** | ``np.ndarray`` only | ``ImageLike`` (numpy/torch/PIL) |
| **Parameters** | Flat dict | Namespaced ``runtime_params`` |
| **Metadata access** | Not available | ``context.metadata`` |
| **Diagnostics** | Not standardized | ``result.metrics`` |
| **Serialization** | Manual | ``result.to_dict()`` |
| **Version tracking** | None | ``schema_version`` field |

---

## 5. ImageLike and Type Conversion

### 5.1 ensure_numpy Utility

For detectors that need numpy arrays (e.g., OpenCV-based), a conversion utility handles all ``ImageLike`` variants:

```python
# meteor_core/utils.py

def ensure_numpy(image: Any) -> np.ndarray:
    """Convert ImageLike to numpy array.
    
    Handles np.ndarray (passthrough), torch.Tensor (detach + cpu + numpy),
    and PIL.Image (np.array conversion).
    
    Raises:
        TypeError: If image type is not supported
    """
    if isinstance(image, np.ndarray):
        return image
    if _HAS_PIL and isinstance(image, Image.Image):
        return np.array(image)
    if _HAS_TORCH and isinstance(image, torch.Tensor):
        return image.detach().cpu().numpy()
    raise TypeError(f"Unsupported image type: {type(image)}")
```

### 5.2 When to Use Each Type

| Use Case | Recommended Type | Reason |
|----------|------------------|--------|
| OpenCV operations | ``np.ndarray`` | Native format for cv2 functions |
| PyTorch inference | ``torch.Tensor`` | Avoid CPU-GPU transfer overhead |
| File I/O, thumbnails | ``PIL.Image`` | Rich format support, lazy loading |

---

## 6. Backward Compatibility

### 6.1 Migration Path

Existing code continues to work through the ``detect_legacy`` adapter:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           MIGRATION STAGES                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Stage 1: No changes required                                               │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ # Existing v1.5.x call — works via detect_legacy adapter            │    │
│  │ result = detector.detect_legacy(current, prev, mask, params)        │    │
│  │ # Warning logged, but functionally correct                          │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                           │                                                 │
│                           ▼                                                 │
│  Stage 2: Adopt new signature (recommended)                                 │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ context = DetectionContext(                                         │    │
│  │     current_image=current,                                          │    │
│  │     previous_image=previous,                                        │    │
│  │     roi_mask=mask,                                                  │    │
│  │     runtime_params=detector.build_runtime_params(params),           │    │
│  │     metadata={},                                                    │    │
│  │ )                                                                   │    │
│  │ result = detector.detect(context)                                   │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                           │                                                 │
│                           ▼                                                 │
│  Stage 3: Utilize full capabilities                                         │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ # Pass EXIF metadata for adaptive processing                        │    │
│  │ context = DetectionContext(                                         │    │
│  │     ...,                                                            │    │
│  │     metadata=exif_data,                                             │    │
│  │ )                                                                   │    │
│  │ result = detector.detect(context)                                   │    │
│  │                                                                     │    │
│  │ # Use structured output                                             │    │
│  │ log.info(f"Detected in {result.metrics['duration_ms']:.1f}ms")      │    │
│  │ json.dumps(result.to_dict())  # Serialize for storage               │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Figure 3**: Three-stage migration path from v1.5.x to v1.6.x. Each stage is backward-compatible, allowing gradual adoption of new features.

### 6.2 Helper Methods in BaseDetector

```python
class BaseDetector(ABC):
    def build_runtime_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Wrap flat params into namespaced structure."""
        detector_name = self.plugin_name or DEFAULT_DETECTOR_NAME
        return {"global": params, "detector": {detector_name: params}}

    def split_runtime_params(
        self, runtime_params: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Extract (global_params, detector_params) from runtime_params."""
        global_params = runtime_params.get("global", runtime_params)
        detector_params = {}
        detector_group = runtime_params.get("detector")
        if isinstance(detector_group, dict):
            detector_params = detector_group.get(
                self.plugin_name or DEFAULT_DETECTOR_NAME, {}
            )
        return global_params, detector_params
```

---

## 7. Implementation Example

A complete detector implementation demonstrating all v1.6.x features:

```python
from meteor_core.detectors.base import BaseDetector
from meteor_core.schema import DetectionContext, DetectionResult
from meteor_core.utils import ensure_numpy
import time
import numpy as np
import cv2


class ExampleDetector(BaseDetector):
    """Example detector demonstrating v1.6.x contract."""
    
    plugin_name = "example"
    name = "Example Detector"
    version = "1.0.0"

    def detect(self, context: DetectionContext) -> DetectionResult:
        start_time = time.perf_counter()
        
        # 1. Convert ImageLike to numpy for OpenCV
        current = ensure_numpy(context.current_image)
        previous = ensure_numpy(context.previous_image)
        roi_mask = ensure_numpy(context.roi_mask)
        
        # 2. Extract namespaced parameters
        global_params, detector_params = self.split_runtime_params(
            context.runtime_params
        )
        merged = {**global_params, **detector_params}
        
        # 3. Access metadata if available
        if "focal_length" in context.metadata:
            # Adjust parameters based on lens characteristics
            pass
        
        # 4. Detection logic
        diff = cv2.absdiff(current, previous)
        _, mask = cv2.threshold(
            diff, merged.get("diff_threshold", 30), 255, cv2.THRESH_BINARY
        )
        cv2.bitwise_and(mask, roi_mask, dst=mask)
        
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        
        lines = self._detect_lines(mask, merged)
        is_candidate = len(lines) > 0
        score = float(len(lines)) * 10.0
        
        # 5. Build result with standard metrics
        duration_ms = (time.perf_counter() - start_time) * 1000.0
        
        return DetectionResult(
            is_candidate=is_candidate,
            score=score,
            lines=lines,
            aspect_ratio=self._max_aspect_ratio(contours),
            debug_image=cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR) if is_candidate else None,
            extras={
                # Detector-specific data (not compared across detectors)
                "algorithm": "temporal_diff_hough",
            },
            metrics={
                # Standard diagnostics (comparable across detectors)
                "duration_ms": duration_ms,
                "num_contours": len(contours),
                "mask_area": int(np.count_nonzero(mask)),
                "hough_votes": len(lines),
            },
        )

    def _detect_lines(self, mask: np.ndarray, params: dict) -> list:
        # Hough transform implementation
        ...

    def _max_aspect_ratio(self, contours) -> float:
        # Aspect ratio calculation
        ...
```

---

## 8. Hook System Architecture (v1.6.4 / v1.6.6)

The Hook System provides a mechanism for extending pipeline behavior without modifying core processing logic. This addresses the need for observability, telemetry, and custom integrations in production deployments.

### 8.1 Problem Statement

Before v1.6.4, extending pipeline behavior required:

| Extension Need | v1.5.x Approach | Limitation |
|----------------|-----------------|------------|
| Real-time notifications | Subclass Output Handler, override ``save_candidate`` | Tight coupling, breaks when base changes |
| Progress tracking | Poll filesystem for output files | Inaccurate, high latency |
| Telemetry collection | Wrap pipeline in external monitoring | No access to internal metrics |
| File filtering | Pre-process file list before pipeline | Separate tool, breaks workflow |

### 8.2 Design Goals

1. **Loose coupling**: Hooks don't modify core pipeline logic
2. **Discoverability**: Automatic detection via entry points and plugin directories
3. **Multiprocessing-safe**: Hooks work correctly with parallel worker processes
4. **Fail-safe**: Hook errors don't crash the pipeline (configurable)
5. **Composable**: Multiple hooks can be chained in order

### 8.3 Hook Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────────────┐
│              Detection Pipeline (with Hook Insertion Points)                 │
├──────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐            │
│  │ 1. Initialize│───▶│ 2. Collect   │───▶│ 3. ROI Selection     │            │
│  │    Pipeline  │    │    Files     │    │    (if enabled)      │            │
│  └──────────────┘    └──────────────┘    └──────────────────────┘            │
│         │                  │                      │                          │
│         │                  │                      ▼                          │
│         │                  │          ┌──────────────────────────┐           │
│         │                  │          │ 4. Process Batches       │           │
│         │                  │          │    (parallel/sequential) │           │
│         │                  │          └──────────────────────────┘           │
│         │                  │                      │                          │
│         │                  │                      ▼                          │
│  ┌──────────────────────┐  │   ┌─────────────────────────────────┐           │
│  │ ★ Hook:              │◀─┘   │ ★ Hook: on_image_loaded         │           │
│  │   on_file_found      │      │   Transform image/metadata      │           │
│  │   Filter files       │      └─────────────────────────────────┘           │
│  └──────────────────────┘                  │                                 │
│                                            ▼                                 │
│                                 ┌────────────────────┐                       │
│                                 │ Detector           │                       │
│                                 │ detect(context)    │                       │
│                                 └────────────────────┘                       │
│                                            │                                 │
│                                            ▼                                 │
│                                 ┌─────────────────────────────────┐          │
│                                 │ ★ Hook: on_detection_complete   │          │
│                                 │   Adjust score/candidate flag   │          │
│                                 └─────────────────────────────────┘          │
│                                            │                                 │
│                                            ▼                                 │
│                                 ┌────────────────────┐                       │
│                                 │ Output Handler     │                       │
│                                 │ save_candidate()   │                       │
│                                 └────────────────────┘                       │
│                                            │                                 │
│                                            ▼                                 │
│                                 ┌─────────────────────────────────┐          │
│                                 │ ★ Hook: on_output_saved         │          │
│                                 │   Telemetry/notifications       │          │
│                                 └─────────────────────────────────┘          │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

**Figure 4**: Hook insertion points in the detection pipeline. Each hook (★) provides an opportunity to intercept, filter, transform, or observe data without modifying the core processing sequence.

### 8.4 Two Hook Categories

The hook system consists of two distinct categories:

| Category | Introduced | Scope | Error Behavior |
|----------|------------|-------|----------------|
| **Pipeline Hooks** | v1.6.6 | Pipeline-level, registered via ``HookRegistry`` | Configurable (``hook_error_mode``) |
| **Output Handler Hooks** | v1.6.4 | Per-handler, defined as methods | Must never raise exceptions |

#### 8.4.1 Pipeline Hooks (v1.6.6)

Pipeline hooks are centrally managed via ``HookRegistry`` and invoked at specific points during processing.

| Hook | Signature | Return | Description |
|------|-----------|--------|-------------|
| ``on_file_found`` | ``(filepath: str) -> bool`` | ``True`` to keep, ``False`` to drop | Filter files before loading |
| ``on_image_loaded`` | ``(context: InputContext) -> InputContext`` | Updated context | Transform image/metadata after load |
| ``on_detection_complete`` | ``(result: DetectionResult, context: DetectionContext) -> DetectionResult`` | Updated result | Adjust scoring or candidate flags |
| ``on_output_saved`` | ``(result: OutputResult) -> None`` | None | Read-only notification after save |

#### 8.4.2 Output Handler Hooks (v1.6.4)

Output handlers can define lifecycle methods that receive per-frame notifications:

| Hook | Signature | Status | Description |
|------|-----------|--------|-------------|
| ``on_detection_result`` | ``(context, result, filepath) -> None`` | ✅ Invoked | Per-frame inspection, logging |
| ``on_candidate_detected`` | ``(filename, saved, score, aspect_ratio) -> None`` | ✅ Invoked | Real-time notifications |
| ``on_batch_complete`` | ``(processed_count, detected_count, batch_size) -> None`` | ⏳ Reserved | Progress reporting |
| ``on_pipeline_complete`` | ``(total_processed, total_detected, elapsed_seconds) -> None`` | ⏳ Reserved | Final summary |

**Invocation order (per frame)**:
1. ``on_detection_result()`` — immediately after detector returns
2. ``save_candidate()`` — only if ``result.is_candidate`` is ``True``
3. ``on_candidate_detected()`` — after ``save_candidate()`` returns

### 8.5 HookRegistry Design

The ``HookRegistry`` provides centralized hook discovery and management:

```python
from meteor_core.hooks import HookRegistry

# Discovery (automatic on first use)
HookRegistry.discover()

# Manual registration (single-process only)
HookRegistry.register(MyHook)

# List available hooks
names = HookRegistry.list_available()

# Create configured instance
hook = HookRegistry.create("my_hook", {"option": "value"})
```

#### Why a Centralized Registry?

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         HOOK DISCOVERY FLOW                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌───────────────────┐   ┌──────────────────┐   ┌─────────────────────┐     │
│  │  Entry Points     │   │ Plugin Directory │   │   Runtime           │     │
│  │  (installed pkg)  │   │ (~/.detect_      │   │   Registration      │     │
│  │                   │   │  meteors/hook_   │   │                     │     │
│  │ detect_meteors.   │   │  plugins/*.py)   │   │ HookRegistry.       │     │
│  │ hook              │   │                  │   │ register()          │     │
│  └─────────┬─────────┘   └────────┬─────────┘   └──────────┬──────────┘     │
│            │                      │                        │                │
│            └───────────┬──────────┴────────────────────────┘                │
│                        │                                                    │
│                        ▼                                                    │
│             ┌─────────────────────┐                                         │
│             │    HookRegistry     │                                         │
│             │  (unified lookup)   │                                         │
│             └─────────────────────┘                                         │
│                        │                                                    │
│                        ▼                                                    │
│             ┌─────────────────────┐                                         │
│             │    Hook Execution   │                                         │
│             │  (ordered, per-     │                                         │
│             │   frame invocation) │                                         │
│             └─────────────────────┘                                         │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Figure 5**: Hook discovery flow through three registration mechanisms. ``HookRegistry`` unifies discovery from entry points, plugin directories, and runtime registration.

**Multiprocessing consideration**: Runtime registration via ``HookRegistry.register()`` is single-process only and does not propagate to worker processes. For production usage with ``num_workers > 1``, hooks must be discovered via entry points or the plugin directory.

### 8.6 Hook Configuration

Hooks can be configured via ``PipelineConfig.hooks``:

```python
from meteor_core.schema import PipelineConfig, DetectionParams

config = PipelineConfig(
    target_folder="./raw",
    output_folder="./candidates",
    debug_folder="./debug",
    params=DetectionParams(),
    hooks=[
        {"name": "my_hook", "config": {"mode": "strict"}},
        "other_hook",  # Uses default config
    ],
    hook_error_mode="warn",  # or "raise" (default)
)
```

| Field | Type | Default | Description |
|-------|------|---------|-------------|
| ``hooks`` | ``List[str \| dict] \| None`` | ``None`` | Hook names or ``{name, config}`` dicts |
| ``hook_error_mode`` | ``str`` | ``"raise"`` | ``"warn"`` logs errors, ``"raise"`` propagates |

**Configuration precedence**:
- ``None`` → Hooks skipped entirely
- ``[]`` → Empty list, no hooks invoked
- ``["hook1", "hook2"]`` → Invoke hooks in order with default configs

### 8.7 Error Handling Strategy

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         HOOK ERROR HANDLING                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Pipeline Hooks (configurable via hook_error_mode):                         │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ hook_error_mode="raise" (default):                                  │    │
│  │   Hook exception → Pipeline stops, error propagated                 │    │
│  │                                                                     │    │
│  │ hook_error_mode="warn" (recommended for production):                │    │
│  │   Hook exception → Log warning, continue processing                 │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  Output Handler Hooks (strict policy):                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │ MUST NEVER raise exceptions — wrap in try/except:                   │    │
│  │                                                                     │    │
│  │ def on_candidate_detected(self, filename, saved, ...):              │    │
│  │     try:                                                            │    │
│  │         self._send_notification(filename)                           │    │
│  │     except Exception as e:                                          │    │
│  │         logger.warning(f"Notification failed: {e}")                 │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Figure 6**: Error handling policies for the two hook categories. Pipeline hooks support configurable behavior; output handler hooks require internal exception handling.

### 8.8 Hook Implementation Example

```python
"""Example pipeline hook for file filtering and telemetry."""
from dataclasses import dataclass
from typing import Dict, Any
import logging

from meteor_core.hooks import BaseHook, HookRegistry
from meteor_core.schema import InputContext, DetectionResult, DetectionContext, OutputResult

logger = logging.getLogger("meteor_core.hooks.example")


@dataclass
class TelemetryHookConfig:
    """Configuration for telemetry hook."""
    exclude_patterns: list = None
    metrics_endpoint: str = ""


class TelemetryHook(BaseHook):
    """Example hook demonstrating all pipeline hook points."""

    plugin_name = "telemetry"
    name = "Telemetry Hook"
    version = "1.0.0"
    ConfigType = TelemetryHookConfig

    def __init__(self, config: TelemetryHookConfig = None):
        super().__init__(config)
        self._patterns = config.exclude_patterns or []
        logger.debug(f"TelemetryHook initialized: patterns={self._patterns}")

    def on_file_found(self, filepath: str) -> bool:
        """Filter files based on exclude patterns."""
        for pattern in self._patterns:
            if pattern in filepath:
                logger.debug(f"Excluding file: {filepath} (pattern: {pattern})")
                return False
        return True

    def on_image_loaded(self, context: InputContext) -> InputContext:
        """Log image load and optionally enrich metadata."""
        logger.debug(f"Image loaded: {context.filepath}")
        # Can modify context.metadata or return new InputContext
        return context

    def on_detection_complete(
        self,
        result: DetectionResult,
        context: DetectionContext,
    ) -> DetectionResult:
        """Log detection metrics and optionally adjust scoring."""
        logger.debug(
            f"Detection complete: is_candidate={result.is_candidate}, "
            f"score={result.score:.2f}"
        )
        # Can modify result or return new DetectionResult
        return result

    def on_output_saved(self, result: OutputResult) -> None:
        """Send telemetry when output is saved."""
        if result.saved and self.config.metrics_endpoint:
            # Send metrics to external endpoint
            logger.info(f"Output saved: {result.output_path}")


# Register the hook
HookRegistry.register(TelemetryHook)
```

### 8.9 Design Decisions Summary

| Decision | Rationale |
|----------|-----------|
| **Two hook categories** | Output handlers need per-instance hooks (Slack, file, etc.); pipeline hooks are global |
| **HookRegistry pattern** | Consistent with ``LoaderRegistry``/``DetectorRegistry``; familiar plugin pattern |
| **Configurable error mode** | Development prefers ``"raise"`` for debugging; production prefers ``"warn"`` for resilience |
| **Discovery-based multiprocessing** | Entry points and plugin directories work across process boundaries; runtime registration is single-process |
| **Return values for transform hooks** | ``on_image_loaded`` and ``on_detection_complete`` can modify data; ``on_file_found`` returns filter decision; ``on_output_saved`` is read-only |
| **Dataclass configs** | Consistent with plugin architecture; IDE support, validation, defaults |

---

## 9. Summary

The v1.6.x architecture additions address fundamental limitations and prepare the system for advanced use cases:

### Detector Contract Evolution (v1.6.1)

| v1.5.x Problem | v1.6.x Solution |
|----------------|-----------------|
| Rigid 4-parameter signature | ``DetectionContext`` dataclass with extensible fields |
| Tuple return with positional semantics | ``DetectionResult`` dataclass with named fields |
| numpy-only image type | ``ImageLike`` union supporting numpy, torch, PIL |
| No metadata access | ``context.metadata`` for EXIF and camera info |
| No standard diagnostics | ``result.metrics`` for comparable performance data |
| Breaking changes affect all plugins | ``schema_version`` enables gradual migration |

### Hook System (v1.6.4 / v1.6.6)

| Need | Solution |
|------|----------|
| Real-time notifications | ``on_candidate_detected`` output handler hook |
| Per-frame inspection | ``on_detection_result`` with serialized context |
| File filtering | ``on_file_found`` pipeline hook |
| Image preprocessing | ``on_image_loaded`` pipeline hook |
| Score adjustment | ``on_detection_complete`` pipeline hook |
| Output telemetry | ``on_output_saved`` pipeline hook |
| Centralized management | ``HookRegistry`` with discovery and configuration |
| Multiprocessing support | Entry point and plugin directory discovery |

These changes prepare the architecture for ML-based detectors and production deployments while maintaining full backward compatibility. Existing v1.5.x detector code continues to work through the ``detect_legacy`` adapter.

---

## References

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]] — Core algorithms and pipeline architecture
- [[Plugin System Architecture|Technical Processing Overview Plugin System Architecture]] — Plugin architecture and internationalization
- [Plugin Author Guide](https://github.com/shin3tky/detect_meteors/blob/main/PLUGIN_AUTHOR_GUIDE.md) — Plugin and hook development tutorial
- [Release Notes 1.6](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.6.md) — Detailed changelog and migration instructions

### Hook System References (from PLUGIN_AUTHOR_GUIDE)

- Section 1.5: Hook Discovery (Pipeline)
- Section 1.6: File Discovery Hook (``on_file_found``)
- Section 1.7: Image Load Hook (``on_image_loaded``)
- Section 1.8: Detection Result Hook (``on_detection_complete``)
- Section 1.9: Output Saved Hook (``on_output_saved``)

### External References

- Python dataclasses: https://docs.python.org/3/library/dataclasses.html
- PEP 604 — Union Types: https://peps.python.org/pep-0604/

---

## Document Version

| Field | Value |
|-------|-------|
| Document Version | 1.2 |
| Last Updated | 2025-12-29 |
| Software Version | 1.6.6 |
| Predecessor | [[Technical Processing Overview Plugin System Architecture]] |

### Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2025-12-22 | Initial release (Detector contract evolution, v1.6.1) |
| 1.1 | 2025-12-27 | Added Hook System architecture (v1.6.4/v1.6.6) |
| 1.2 | 2025-12-29 | Notation standardization, figure captions, backtick consistency |
