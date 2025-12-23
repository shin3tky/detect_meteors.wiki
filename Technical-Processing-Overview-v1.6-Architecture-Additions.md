# Technical Processing Overview - v1.6 Architecture Additions

## Detector Contract Evolution for Extensibility and ML Readiness

### Abstract

Version 1.6.1 introduces a restructured detector contract to address limitations in the v1.5.x API that hindered detector extensibility and future ML integration. The core changes are `DetectionContext` and `DetectionResult` dataclasses that replace positional parameter passing with structured bundles, `ImageLike` type alias for multi-framework image support, and schema versioning for forward-compatible evolution. This document explains the design rationale, compares previous and new approaches, and describes the tradeoffs considered.

Development tooling was also modernized in v1.6.0 (pip/black/flake8 → uv/Ruff); see [RELEASE_NOTES_1.6](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.6.md) for details.

For the complete system architecture, see [[Technical Processing Overview|Technical Processing Overview]].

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
| **numpy-only images** | ML-based detectors must convert torch.Tensor → numpy → torch.Tensor round-trip |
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

**Rationale**: `@dataclass` provides the best balance of simplicity, extensibility, and IDE support without adding external dependencies. Plugin authors get autocomplete for all fields, and we can add methods like `to_dict()` for serialization.

### 2.2 Single Context Object vs Multiple Parameters

```
# Alternative A: Keep separate parameters, add more
def detect(self, current, previous, roi, params, metadata, config, ...):

# Alternative B: Single context object (chosen)
def detect(self, context: DetectionContext) -> DetectionResult:
```

**Why we chose Alternative B**:

1. **Signature stability**: Adding `temporal_context` or `camera_profile` in v2.0 requires no signature change
2. **Named access**: `context.metadata["focal_length"]` is clearer than remembering that metadata is the 5th argument
3. **Optional fields with defaults**: New fields can have defaults, so existing detectors ignore them
4. **Testing simplicity**: Create a `DetectionContext` fixture once, reuse across tests

### 2.3 Why ImageLike Union Type

Traditional OpenCV pipelines use `np.ndarray` exclusively. However:

```
┌─────────────────────────────────────────────────────────────────┐
│                    ML DETECTOR DATA FLOW                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Without ImageLike (v1.5.x):                                    │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐   │
│  │ Loader   │───▶│ numpy    │───▶│ torch    │───▶│ numpy    │   │
│  │ (torch)  │    │ convert  │    │ inference│    │ convert  │   │
│  └──────────┘    └──────────┘    └──────────┘    └──────────┘   │
│                       ▲                              │          │
│                       └──────── Wasteful copies ─────┘          │
│                                                                 │
│  With ImageLike (v1.6.x):                                       │
│  ┌──────────┐    ┌──────────────────────────────┐               │
│  │ Loader   │───▶│ torch.Tensor passed directly │               │
│  │ (torch)  │    │ to ML detector               │               │
│  └──────────┘    └──────────────────────────────┘               │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

**Design choice**: `ImageLike = Union[np.ndarray, torch.Tensor, PIL.Image.Image]`

- Detectors that need numpy call `ensure_numpy()` — one-line conversion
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
| `metrics` | Standard diagnostics (timing, counts) | ✓ Yes — normalized keys |
| `extras` | Detector-specific data (feature maps, debug info) | ✗ No — arbitrary structure |

**Why not a single `extra_data` dict?**

```
┌─────────────────────────────────────────────────────────────────┐
│                    BENCHMARKING SCENARIO                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Single dict (rejected):                                        │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ extras = {                                                  ││
│  │   "duration_ms": 12.5,        # Standard                    ││
│  │   "num_contours": 3,          # Standard                    ││
│  │   "yolo_confidence": 0.92,    # YOLO-specific               ││
│  │   "hough_accumulator": [...], # Hough-specific              ││
│  │ }                                                           ││
│  └─────────────────────────────────────────────────────────────┘│
│  Problem: How does benchmarking code know which keys are        │
│  comparable across detectors?                                   │
│                                                                 │
│  Separated dicts (chosen):                                      │
│  ┌─────────────────────────┐  ┌──────────────────────────────┐  │
│  │ metrics = {             │  │ extras = {                   │  │
│  │   "duration_ms": 12.5,  │  │   "yolo_confidence": 0.92,   │  │
│  │   "num_contours": 3,    │  │   "hough_accumulator": [...],│  │
│  │ }                       │  │ }                            │  │
│  └─────────────────────────┘  └──────────────────────────────┘  │
│  ▲ Always comparable          ▲ Detector-specific, ignored      │
│                                 in cross-detector comparison    │
└─────────────────────────────────────────────────────────────────┘
```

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
    
    current_image: ImageLike      	# Current frame (grayscale, 8-bit)
    previous_image: ImageLike     	# Previous frame for temporal differencing
    roi_mask: Any                 	# Region of interest mask
    runtime_params: Dict[str, Any]  # Namespaced parameters (see 3.3)
    metadata: Dict[str, Any]      	# EXIF data, file info, camera profile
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
| **Signature** | 4 positional params | Single `DetectionContext` |
| **Return type** | 5-element tuple | `DetectionResult` dataclass |
| **Image types** | `np.ndarray` only | `ImageLike` (numpy/torch/PIL) |
| **Parameters** | Flat dict | Namespaced `runtime_params` |
| **Metadata access** | Not available | `context.metadata` |
| **Diagnostics** | Not standardized | `result.metrics` |
| **Serialization** | Manual | `result.to_dict()` |
| **Version tracking** | None | `schema_version` field |

---

## 5. ImageLike and Type Conversion

### 5.1 ensure_numpy Utility

For detectors that need numpy arrays (e.g., OpenCV-based), a conversion utility handles all `ImageLike` variants:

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
| OpenCV operations | `np.ndarray` | Native format for cv2 functions |
| PyTorch inference | `torch.Tensor` | Avoid CPU-GPU transfer overhead |
| File I/O, thumbnails | `PIL.Image` | Rich format support, lazy loading |

---

## 6. Backward Compatibility

### 6.1 Migration Path

Existing code continues to work through the `detect_legacy` adapter:

```
┌──────────────────────────────────────────────────────────────────┐
│                      MIGRATION STAGES                            │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Stage 1: No changes required                                    │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ # Existing v1.5.x call — works via detect_legacy adapter    │ │
│  │ result = detector.detect_legacy(current, prev, mask, params)│ │
│  │ # Warning logged, but functionally correct                  │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  Stage 2: Adopt new signature (recommended)                      │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ context = DetectionContext(                                 │ │
│  │     current_image=current,                                  │ │
│  │     previous_image=previous,                                │ │
│  │     roi_mask=mask,                                          │ │
│  │     runtime_params=detector.build_runtime_params(params),   │ │
│  │     metadata={},                                            │ │
│  │ )                                                           │ │
│  │ result = detector.detect(context)                           │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                           │                                      │
│                           ▼                                      │
│  Stage 3: Utilize full capabilities                              │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ # Pass EXIF metadata for adaptive processing                │ │
│  │ context = DetectionContext(                                 │ │
│  │     ...,                                                    │ │
│  │     metadata=exif_data,                                     │ │
│  │ )                                                           │ │
│  │ result = detector.detect(context)                           │ │
│  │                                                             │ │
│  │ # Use structured output                                     │ │
│  │ log.info(f"Detected in {result.metrics['duration_ms']:.1f}ms")│
│  │ json.dumps(result.to_dict())  # Serialize for storage       │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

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

## 8. Summary

The v1.6.x detector contract addresses fundamental limitations in the v1.5.x API:

| v1.5.x Problem | v1.6.x Solution |
|----------------|-----------------|
| Rigid 4-parameter signature | `DetectionContext` dataclass with extensible fields |
| Tuple return with positional semantics | `DetectionResult` dataclass with named fields |
| numpy-only image type | `ImageLike` union supporting numpy, torch, PIL |
| No metadata access | `context.metadata` for EXIF and camera info |
| No standard diagnostics | `result.metrics` for comparable performance data |
| Breaking changes affect all plugins | `schema_version` enables gradual migration |

These changes prepare the architecture for ML-based detectors while maintaining full backward compatibility. Existing v1.5.x detector code continues to work through the `detect_legacy` adapter.

---

## References

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]] — Core algorithms and pipeline architecture
- [[v1.5 Architecture Additions|Technical Processing Overview v1.5 Architecture Additions]] — Plugin system foundation
- [Plugin Author Guide](https://github.com/shin3tky/detect_meteors/blob/main/PLUGIN_AUTHOR_GUIDE.md) — Detector development tutorial
- [Release Notes 1.6](https://github.com/shin3tky/detect_meteors/blob/main/RELEASE_NOTES_1.6.md) — Detailed changelog and migration instructions

### External References

- Python dataclasses: https://docs.python.org/3/library/dataclasses.html
- PEP 604 — Union Types: https://peps.python.org/pep-0604/

---

## Document Version

| Field | Value |
|-------|-------|
| Document Version | 1.0 |
| Last Updated | 2025-12-22 |
| Software Version | 1.6.1 |
| Predecessor | [[Technical Processing Overview v1.5 Architecture Additions]] |
