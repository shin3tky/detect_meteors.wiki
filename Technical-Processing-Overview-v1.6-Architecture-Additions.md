# Technical Processing Overview - v1.6 Architecture Additions

## Detector Contract Evolution and Toolchain Modernization

### Abstract

Version 1.6.0 through 1.6.1 introduced significant architectural enhancements focused on detector contract evolution, multi-framework image support, and development workflow modernization. This document describes the development toolchain migration to uv/Ruff (v1.6.0), and the introduction of `DetectionContext`/`DetectionResult` dataclasses with schema versioning, `ImageLike` type alias for ML framework interoperability, standardized `metrics` and `extras` fields, and backward-compatible migration path (v1.6.1). These enhancements prepare the plugin architecture for machine learning-based detectors while maintaining full backward compatibility.

For the complete system architecture, see [[Technical Processing Overview|Technical Processing Overview]].

---

## 1. Introduction

### 1.1 Evolution from v1.5.13

Version 1.5.13 completed the internationalization (i18n) system for multi-language CLI support. Version 1.6.x focuses on detector contract evolution and development workflow improvements:

| Version | Focus Area | Key Contribution |
|---------|-----------|------------------|
| v1.6.0 | Toolchain Modernization | pip/black/flake8 → uv/Ruff migration |
| v1.6.1 | Detector Contract | DetectionContext, DetectionResult |
| v1.6.1 | Schema Versioning | Future-proof migration support |
| v1.6.1 | ML Framework Support | torch.Tensor, PIL.Image interoperability with ImageLike |

### 1.2 Document Scope

This document covers:
- Development toolchain modernization (uv/Ruff)
- `DetectionContext` and `DetectionResult` dataclasses
- `ImageLike` type alias and multi-framework support
- Schema versioning for plugin contracts
- `metrics` and `extras` fields usage
- Backward compatibility and migration path

### 1.3 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    DETECTOR CONTRACT EVOLUTION (v1.6.x)                     │
└─────────────────────────────────────────────────────────────────────────────┘

                        ┌──────────────────────────┐
                        │  MeteorDetectionPipeline │
                        └─────────────┬────────────┘
                                      │
                                      ▼
                          ┌───────────────────────┐
                          │   DetectionContext    │
                          │  (Input Bundle)       │
                          ├───────────────────────┤
                          │ • current_image       │──┐
                          │ • previous_image      │──┤  ImageLike
                          │ • roi_mask            │  │  (np.ndarray |
                          │ • runtime_params      │  │   torch.Tensor |
                          │ • metadata            │  │   PIL.Image)
                          │ • schema_version      │──┘
                          └───────────┬───────────┘
                                      │
                                      ▼
                          ┌───────────────────────┐
                          │     BaseDetector      │
                          ├───────────────────────┤
                          │ • detect(context)     │ ← New signature
                          │ • detect_legacy(...)  │ ← Backward compat
                          │ • build_runtime_params│
                          │ • split_runtime_params│
                          └───────────┬───────────┘
                                      │
                                      ▼
                          ┌───────────────────────┐
                          │   DetectionResult     │
                          │  (Output Bundle)      │
                          ├───────────────────────┤
                          │ • is_candidate        │
                          │ • score               │
                          │ • lines               │
                          │ • aspect_ratio        │
                          │ • debug_image         │
                          │ • extras: {}          │ ← Detector-specific
                          │ • metrics: {}         │ ← Standard diagnostics
                          │ • schema_version      │
                          └───────────────────────┘
```

---

## 2. Development Toolchain Modernization (v1.6.0)

### 2.1 Migration Overview

Version 1.6.0 modernizes the development toolchain for faster, unified workflow:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      TOOLCHAIN MIGRATION (v1.6.0)                           │
└─────────────────────────────────────────────────────────────────────────────┘

  BEFORE (v1.5.x)                          AFTER (v1.6.x)
  ┌─────────────────────────┐              ┌─────────────────────────┐
  │ pip / pip-tools         │              │ uv                      │
  │ (Package management)    │      →       │ (10-100× faster)        │
  └─────────────────────────┘              └─────────────────────────┘

  ┌─────────────────────────┐              ┌─────────────────────────┐
  │ black                   │              │ ruff format             │
  │ (Code formatting)       │      →       │ (Rust-based)            │
  └─────────────────────────┘              └─────────────────────────┘

  ┌─────────────────────────┐              ┌─────────────────────────┐
  │ flake8 + .flake8        │              │ ruff check              │
  │ (Linting)               │      →       │ (Unified config)        │
  └─────────────────────────┘              └─────────────────────────┘

  Configuration:
  ┌─────────────────────────┐              ┌─────────────────────────┐
  │ .flake8                 │              │ pyproject.toml          │
  │ setup.py / setup.cfg    │      →       │ (Single file)           │
  └─────────────────────────┘              └─────────────────────────┘
```

### 2.2 uv Package Manager

uv is a Rust-based Python package manager offering significant speed improvements:

| Feature | pip | uv |
|---------|-----|-----|
| Install speed | Baseline | 10-100× faster |
| Lock file | requirements.txt | uv.lock |
| Virtual env | venv module | Built-in |
| Dependency resolution | Sequential | Parallel |

**Developer Setup:**

```bash
# Install uv (one-time)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and setup project
git clone https://github.com/shin3tky/detect_meteors.git
cd detect_meteors
uv sync --all-extras  # Creates venv and installs all dependencies
```

### 2.3 Ruff Linter and Formatter

Ruff replaces both black and flake8 with a single Rust-based tool:

```toml
# pyproject.toml
[tool.ruff]
line-length = 88
target-version = "py39"

[tool.ruff.lint]
select = ["E", "F", "W", "I", "UP", "B", "C4", "SIM"]
ignore = ["E501"]  # Line length handled by formatter

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
```

**Usage:**

```bash
# Format code
ruff format .

# Check for issues
ruff check .

# Auto-fix issues
ruff check --fix .
```

### 2.4 Pre-commit Integration

Updated `.pre-commit-config.yaml` uses local Ruff hooks:

```yaml
repos:
  - repo: local
    hooks:
      - id: ruff-format
        name: ruff format
        entry: ruff format
        language: system
        types: [python]
      - id: ruff-check
        name: ruff check
        entry: ruff check --fix
        language: system
        types: [python]
```

---

## 3. DetectionContext: Input Bundle (v1.6.1)

### 3.1 Design Rationale

The `DetectionContext` dataclass bundles all inputs required for detection into a single object:

| Previous (v1.5.x) | New (v1.6.x) |
|-------------------|--------------|
| 4 separate parameters | Single `DetectionContext` |
| Positional arguments | Named fields |
| No versioning | `schema_version` field |
| `np.ndarray` only | `ImageLike` union type |

**Benefits:**
- **Extensibility**: Add new fields without breaking signature
- **Type Safety**: IDE auto-complete and validation
- **Versioning**: Schema evolution without breaking plugins
- **ML Ready**: Support for torch.Tensor and PIL.Image

### 3.2 DetectionContext Definition

```python
from dataclasses import dataclass
from typing import Any, Dict, Union
import numpy as np

# Type alias for multi-framework support
ImageLike = Union["np.ndarray", "torch.Tensor", "Image.Image"]

DETECTION_CONTEXT_SCHEMA_VERSION = 1

@dataclass
class DetectionContext:
    """Input bundle for detector execution."""

    current_image: ImageLike
    previous_image: ImageLike
    roi_mask: Any
    runtime_params: Dict[str, Any]
    metadata: Dict[str, Any]
    schema_version: int = DETECTION_CONTEXT_SCHEMA_VERSION
```

### 3.3 Field Descriptions

| Field | Type | Description |
|-------|------|-------------|
| `current_image` | `ImageLike` | Current frame (grayscale, 8-bit) |
| `previous_image` | `ImageLike` | Previous frame for comparison |
| `roi_mask` | `Any` | Region of interest mask |
| `runtime_params` | `Dict[str, Any]` | Namespaced detection parameters |
| `metadata` | `Dict[str, Any]` | EXIF data, file info, etc. |
| `schema_version` | `int` | Contract version for migration |

### 3.4 runtime_params Structure

The `runtime_params` dictionary uses namespacing to separate global and detector-specific parameters:

```python
runtime_params = {
    "global": {
        "diff_threshold": 30,
        "min_area": 100,
        "min_aspect_ratio": 2.0,
        "min_line_score": 50.0,
        "hough": {
            "threshold": 50,
            "min_line_length": 30,
            "max_line_gap": 10,
        },
    },
    "detector": {
        "hough": {  # Detector-specific overrides
            "custom_param": "value",
        },
    },
}
```

---

## 4. DetectionResult: Output Bundle (v1.6.1)

### 4.1 DetectionResult Definition

```python
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

DETECTION_RESULT_SCHEMA_VERSION = 1

@dataclass
class DetectionResult:
    """Result returned by detectors.

    Standard diagnostics belong in ``metrics`` (e.g. ``duration_ms``,
    ``num_contours``, ``mask_area``, ``hough_votes``). Use ``extras`` for
    detector-specific or auxiliary data that should not be part of the
    normalized comparison surface.
    """

    is_candidate: bool
    score: float
    lines: List[Tuple[int, int, int, int]]
    aspect_ratio: float
    debug_image: Optional[Any]
    extras: Dict[str, Any] = field(default_factory=dict)
    metrics: Dict[str, Any] = field(default_factory=dict)
    schema_version: int = DETECTION_RESULT_SCHEMA_VERSION

    def to_dict(self) -> Dict[str, Any]:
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

### 4.2 Field Descriptions

| Field | Type | Description |
|-------|------|-------------|
| `is_candidate` | `bool` | Whether a meteor candidate was detected |
| `score` | `float` | Detection confidence/line score |
| `lines` | `List[Tuple[int, int, int, int]]` | Detected line segments (x1, y1, x2, y2) |
| `aspect_ratio` | `float` | Maximum aspect ratio of detected contours |
| `debug_image` | `Optional[Any]` | Visualization for debugging |
| `extras` | `Dict[str, Any]` | Detector-specific auxiliary data |
| `metrics` | `Dict[str, Any]` | Standard performance diagnostics |
| `schema_version` | `int` | Contract version for migration |

### 4.3 metrics vs extras

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         metrics vs extras USAGE                             │
└─────────────────────────────────────────────────────────────────────────────┘

  metrics: Standard Diagnostics              extras: Detector-Specific Data
  ┌─────────────────────────────┐            ┌─────────────────────────────┐
  │ • duration_ms               │            │ • intermediate_masks        │
  │ • num_contours              │            │ • confidence_map            │
  │ • mask_area                 │            │ • bounding_boxes            │
  │ • hough_votes               │            │ • class_probabilities       │
  │ • memory_usage_mb           │            │ • feature_vectors           │
  └─────────────────────────────┘            └─────────────────────────────┘
           │                                          │
           ▼                                          ▼
  ┌─────────────────────────────┐            ┌─────────────────────────────┐
  │ Normalized comparison       │            │ Not compared across         │
  │ across detectors            │            │ different detector types    │
  │                             │            │                             │
  │ Used for:                   │            │ Used for:                   │
  │ • Performance benchmarking  │            │ • Detector debugging        │
  │ • Quality monitoring        │            │ • Custom post-processing    │
  │ • Pipeline diagnostics      │            │ • Research experiments      │
  └─────────────────────────────┘            └─────────────────────────────┘
```

**Recommended metrics keys:**

| Key | Type | Description |
|-----|------|-------------|
| `duration_ms` | `float` | Detection execution time in milliseconds |
| `num_contours` | `int` | Number of contours found |
| `mask_area` | `int` | Non-zero pixels in difference mask |
| `hough_votes` | `int` | Number of Hough transform line detections |

**Example implementation (HoughDetector):**

```python
def detect(self, context: DetectionContext) -> DetectionResult:
    start_time = time.perf_counter()
    
    # ... detection logic ...
    
    duration_ms = (time.perf_counter() - start_time) * 1000.0
    mask_area = int(np.count_nonzero(mask))
    
    metrics = {
        "duration_ms": duration_ms,
        "num_contours": len(contours),
        "mask_area": mask_area,
        "hough_votes": len(hough_lines),
    }
    
    return DetectionResult(
        is_candidate=is_candidate,
        score=line_score,
        lines=hough_lines,
        aspect_ratio=max_aspect_ratio,
        debug_image=debug_img,
        extras={},  # Detector-specific data if needed
        metrics=metrics,
    )
```

---

## 5. ImageLike: Multi-Framework Support (v1.6.1)

### 5.1 Type Definition

```python
from typing import Union
import numpy as np

# Conditional imports for optional dependencies
try:
    import torch
except ImportError:
    torch = None

try:
    from PIL import Image
except ImportError:
    Image = None

ImageLike = Union["np.ndarray", "torch.Tensor", "Image.Image"]
```

### 5.2 Framework Interoperability

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     ImageLike FRAMEWORK SUPPORT                             │
└─────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────┐
  │     ImageLike       │
  │  (Input to detect)  │
  └─────────┬───────────┘
            │
            ├─────────────────────────────────────────┐
            │                                         │
            ▼                                         ▼
  ┌─────────────────────┐               ┌─────────────────────┐
  │   numpy.ndarray     │               │   torch.Tensor      │
  │   (Traditional CV)  │               │   (PyTorch ML)      │
  ├─────────────────────┤               ├─────────────────────┤
  │ • OpenCV operations │               │ • GPU acceleration  │
  │ • Direct memory     │               │ • Neural networks   │
  │ • Standard format   │               │ • Batch processing  │
  └─────────────────────┘               └─────────────────────┘
            │                                         │
            │         ┌─────────────────────┐         │
            │         │   PIL.Image.Image   │         │
            │         │   (Pillow)          │         │
            │         ├─────────────────────┤         │
            │         │ • File I/O          │         │
            │         │ • Format conversion │         │
            │         │ • Web integration   │         │
            │         └─────────────────────┘         │
            │                     │                   │
            └─────────────────────┼───────────────────┘
                                  │
                                  ▼
                        ┌─────────────────────┐
                        │   ensure_numpy()    │
                        │   (Conversion)      │
                        └─────────────────────┘
                                  │
                                  ▼
                        ┌─────────────────────┐
                        │   numpy.ndarray     │
                        │   (Internal use)    │
                        └─────────────────────┘
```

### 5.3 ensure_numpy Utility

```python
# meteor_core/utils.py

def ensure_numpy(image: Any) -> np.ndarray:
    """Convert ImageLike to numpy array.
    
    Args:
        image: Input image (np.ndarray, torch.Tensor, or PIL.Image)
        
    Returns:
        numpy.ndarray representation of the image
        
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

### 5.4 Usage in Detectors

```python
from meteor_core.utils import ensure_numpy

class MyMLDetector(BaseDetector):
    def detect(self, context: DetectionContext) -> DetectionResult:
        # Convert to numpy for OpenCV operations
        current_np = ensure_numpy(context.current_image)
        previous_np = ensure_numpy(context.previous_image)
        
        # Or use torch.Tensor directly for ML inference
        if isinstance(context.current_image, torch.Tensor):
            # GPU-accelerated inference
            prediction = self.model(context.current_image)
        else:
            # Convert to tensor for inference
            tensor = torch.from_numpy(current_np)
            prediction = self.model(tensor)
```

---

## 6. Schema Versioning (v1.6.1)

### 6.1 Version Constants

```python
# meteor_core/schema.py

VERSION = "1.6.1"
DETECTION_CONTEXT_SCHEMA_VERSION = 1
DETECTION_RESULT_SCHEMA_VERSION = 1
```

### 6.2 Migration Strategy

Schema versioning enables gradual migration without breaking existing plugins:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      SCHEMA VERSIONING STRATEGY                             │
└─────────────────────────────────────────────────────────────────────────────┘

  Current: schema_version = 1
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  DetectionContext                      DetectionResult                  │
  │  • current_image                       • is_candidate                   │
  │  • previous_image                      • score                          │
  │  • roi_mask                            • lines                          │
  │  • runtime_params                      • aspect_ratio                   │
  │  • metadata                            • debug_image                    │
  │  • schema_version = 1                  • extras                         │
  │                                        • metrics                        │
  │                                        • schema_version = 1             │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  Future: schema_version = 2 (hypothetical)
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  Migration adapter checks schema_version and:                           │
  │  • Converts v1 → v2 format automatically                                │
  │  • Logs deprecation warnings                                            │
  │  • Maintains backward compatibility                                     │
  └─────────────────────────────────────────────────────────────────────────┘
```

### 6.3 Checking Schema Version

```python
def process_result(result: DetectionResult) -> None:
    if result.schema_version < DETECTION_RESULT_SCHEMA_VERSION:
        # Handle legacy result format
        result = migrate_result(result)
    
    # Process with current schema
    ...
```

---

## 7. Backward Compatibility (v1.6.1)

### 7.1 detect_legacy Adapter

The `detect_legacy` method provides backward compatibility for existing detector calls:

```python
class BaseDetector(ABC, Generic[ConfigType]):
    def detect_legacy(
        self,
        current_image: np.ndarray,
        previous_image: np.ndarray,
        roi_mask: np.ndarray,
        params: Dict[str, Any],
    ) -> DetectionResult:
        """Backward-compatible adapter for the legacy detect signature."""
        logger.warning(
            "Deprecated detect(current_image, previous_image, roi_mask, params) "
            "signature used. Please migrate to detect(DetectionContext)."
        )
        runtime_params = self.build_runtime_params(params)
        context = DetectionContext(
            current_image=current_image,
            previous_image=previous_image,
            roi_mask=roi_mask,
            runtime_params=runtime_params,
            metadata={},
        )
        return self.detect(context)
```

### 7.2 Runtime Parameter Helpers

```python
def build_runtime_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
    """Wrap flat params into the namespaced runtime_params structure."""
    detector_name = self.plugin_name or DEFAULT_DETECTOR_NAME
    return {"global": params, "detector": {detector_name: params}}

def split_runtime_params(
    self, runtime_params: Dict[str, Any]
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Return (global_params, detector_params) from runtime_params."""
    global_params = runtime_params.get("global", runtime_params)
    detector_params: Dict[str, Any] = {}
    detector_group = runtime_params.get("detector")
    if isinstance(detector_group, dict):
        detector_params = detector_group.get(
            self.plugin_name or DEFAULT_DETECTOR_NAME, {}
        )
    return global_params, detector_params
```

### 7.3 Migration Path

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         MIGRATION PATH (v1.5 → v1.6)                        │
└─────────────────────────────────────────────────────────────────────────────┘

  Step 1: Existing code continues to work
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  # v1.5.x style (still works via detect_legacy)                         │
  │  result = detector.detect_legacy(current, previous, roi_mask, params)   │
  │  # → Warning logged, but works correctly                                │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  Step 2: Update to new signature
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  # v1.6.x style                                                         │
  │  context = DetectionContext(                                            │
  │      current_image=current,                                             │
  │      previous_image=previous,                                           │
  │      roi_mask=roi_mask,                                                 │
  │      runtime_params=detector.build_runtime_params(params),              │
  │      metadata=exif_data,                                                │
  │  )                                                                      │
  │  result = detector.detect(context)                                      │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  Step 3: Utilize new features
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  # Access diagnostics                                                   │
  │  print(f"Detection took {result.metrics['duration_ms']:.1f}ms")         │
  │  print(f"Found {result.metrics['num_contours']} contours")              │
  │                                                                         │
  │  # Serialize for logging/storage                                        │
  │  json.dumps(result.to_dict())                                           │
  └─────────────────────────────────────────────────────────────────────────┘
```

---

## 8. Implementation Example

### 8.1 Complete Detector Implementation

```python
from meteor_core.detectors.base import BaseDetector
from meteor_core.schema import DetectionContext, DetectionResult
from meteor_core.utils import ensure_numpy
import time
import numpy as np
import cv2

class MyCustomDetector(BaseDetector):
    plugin_name = "my_custom"
    name = "My Custom Detector"
    version = "1.0.0"

    def detect(self, context: DetectionContext) -> DetectionResult:
        start_time = time.perf_counter()
        
        # Convert ImageLike to numpy
        current = ensure_numpy(context.current_image)
        previous = ensure_numpy(context.previous_image)
        roi_mask = ensure_numpy(context.roi_mask)
        
        # Extract parameters
        global_params, detector_params = self.split_runtime_params(
            context.runtime_params
        )
        params = {**global_params, **detector_params}
        
        # Detection logic
        diff = cv2.absdiff(current, previous)
        _, mask = cv2.threshold(
            diff, params["diff_threshold"], 255, cv2.THRESH_BINARY
        )
        cv2.bitwise_and(mask, roi_mask, dst=mask)
        
        contours, _ = cv2.findContours(
            mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        
        is_candidate = len(contours) > 0
        line_score, lines = self.compute_line_score(mask, params.get("hough", {}))
        
        # Build result with metrics
        duration_ms = (time.perf_counter() - start_time) * 1000.0
        
        return DetectionResult(
            is_candidate=is_candidate,
            score=line_score,
            lines=lines,
            aspect_ratio=self._compute_max_aspect_ratio(contours),
            debug_image=cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR) if is_candidate else None,
            extras={
                "custom_data": "detector-specific info",
            },
            metrics={
                "duration_ms": duration_ms,
                "num_contours": len(contours),
                "mask_area": int(np.count_nonzero(mask)),
                "hough_votes": len(lines),
            },
        )

    def compute_line_score(
        self, mask: np.ndarray, hough_params: dict
    ) -> tuple[float, list]:
        # Implementation...
        pass

    def _compute_max_aspect_ratio(self, contours) -> float:
        # Implementation...
        pass
```

---

## 9. Summary

Version 1.6.0 through 1.6.1 introduced comprehensive architectural enhancements:

1. **Toolchain Modernization (v1.6.0)**: Migration from pip/black/flake8 to uv/Ruff for 10-100× faster package management and unified code quality tools

2. **DetectionContext (v1.6.1)**: Input bundle dataclass with `ImageLike` support, namespaced `runtime_params`, `metadata`, and `schema_version` for extensibility

3. **DetectionResult (v1.6.1)**: Output bundle dataclass with standardized `metrics` for diagnostics, `extras` for detector-specific data, and `to_dict()` serialization

4. **ImageLike (v1.6.1)**: Type alias supporting `numpy.ndarray`, `torch.Tensor`, and `PIL.Image.Image` for ML framework interoperability

5. **Schema Versioning (v1.6.1)**: Version constants (`DETECTION_CONTEXT_SCHEMA_VERSION`, `DETECTION_RESULT_SCHEMA_VERSION`) enabling future migration without breaking plugins

6. **Backward Compatibility (v1.6.1)**: `detect_legacy()` adapter, `build_runtime_params()`, and `split_runtime_params()` helpers for gradual migration

These enhancements prepare the plugin architecture for machine learning-based detectors while maintaining full backward compatibility with existing v1.5.x code.

---

## References

### Development Tools

1. uv Documentation. "Fast Python Package Installer." https://docs.astral.sh/uv/

2. Ruff Documentation. "An extremely fast Python linter and formatter." https://docs.astral.sh/ruff/

### Plugin Development

3. [PLUGIN_AUTHOR_GUIDE](https://github.com/shin3tky/detect_meteors/blob/main/PLUGIN_AUTHOR_GUIDE.md) — Comprehensive plugin development documentation

### Type System

4. Python Documentation. "typing — Support for type hints." https://docs.python.org/3/library/typing.html

5. PEP 604 — Union Types as X | Y syntax

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]] - Main system architecture and algorithms
- [[Technical Processing Overview v1.3 Additions|Technical Processing Overview v1.3 Additions]] - Auto-parameter estimation methodology
- [[Technical Processing Overview v1.4 Additions|Technical Processing Overview v1.4 Additions]] - NPF Rule and EXIF metadata integration
- [[Technical Processing Overview v1.5 Additions|Technical Processing Overview v1.5 Additions]] - Sensor presets and fisheye correction
- [[Technical Processing Overview v1.5 Architecture Additions|Technical Processing Overview v1.5 Architecture Additions]]

---

## Document Version

| Field | Value |
|-------|-------|
| Document Version | 1.0 |
| Last Updated | 2025-12-22 |
| Software Version | 1.6.1 |
| Predecessor | [[Technical Processing Overview v1.5 Architecture Additions]] |
| Successor | (Future versions) |
