# Technical Processing Overview: Plugin System Architecture

## Plugin Architecture and Internationalization

### Abstract

Version 1.5.6 through 1.5.13 introduced significant architectural enhancements focused on extensibility and accessibility. This document describes the modular plugin architecture (v1.5.6), enhanced type safety with TypedDict (v1.5.7), code quality improvements (v1.5.8-1.5.9), Abstract Base Class migration (v1.5.10), unified registry system with case-insensitive lookup (v1.5.11-1.5.12), comprehensive error handling with diagnostic reporting, and internationalization (i18n) support (v1.5.13). These enhancements enable third-party extensions, improve developer experience, and expand global accessibility.

For the complete system architecture, see [[Technical Processing Overview|Technical Processing Overview]].

---

## 1. Introduction

### 1.1 Evolution from v1.5.3

Version 1.5.3 completed the sensor configuration and fisheye correction features. Subsequent versions (1.5.6+) focused on architectural improvements that enable extensibility and maintainability:

| Version | Focus Area | Key Contribution |
|---------|-----------|------------------|
| v1.5.6 | Plugin Architecture | Modular design for inputs, detectors, outputs |
| v1.5.7 | Type Safety | TypedDict for structured data validation |
| v1.5.8-1.5.9 | Code Quality | flake8, Black, PEP 621 configuration |
| v1.5.10 | ABC Migration | Protocol → Abstract Base Class transition |
| v1.5.11-1.5.12 | Registry System | Case-insensitive lookup, unified pattern |
| v1.5.12 | Error Handling | Exception hierarchy, diagnostic reporting |
| v1.5.13 | Internationalization | Multilingual UI with locale system |

### 1.2 Document Scope

This document covers:
- Plugin architecture design and implementation
- Abstract Base Classes for each plugin category
- Registry system for plugin discovery and management
- Error handling and diagnostic reporting
- Internationalization (i18n) system

### 1.3 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PLUGIN ARCHITECTURE OVERVIEW (v1.5.6+)                  │
└─────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────────────────────────────┐
                    │         MeteorDetectionPipeline     │
                    └───────────────┬─────────────────────┘
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         │                          │                          │
         ▼                          ▼                          ▼
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│  INPUT LOADERS  │      │    DETECTORS    │      │ OUTPUT HANDLERS │
├─────────────────┤      ├─────────────────┤      ├─────────────────┤
│ BaseInputLoader │      │  BaseDetector   │      │BaseOutputHandler│
│    (ABC)        │      │     (ABC)       │      │     (ABC)       │
├─────────────────┤      ├─────────────────┤      ├─────────────────┤
│ • load()        │      │ • detect()      │      │ • save_candidate│
│ • get_info()    │      │ • compute_score │      │ • save_debug    │
│                 │      │ • validate_params│     │ • on_* hooks    │
└────────┬────────┘      └────────┬────────┘      └────────┬────────┘
         │                        │                        │
         ▼                        ▼                        ▼
┌─────────────────┐      ┌─────────────────┐      ┌─────────────────┐
│ InputRegistry   │      │ DetectorRegistry│      │ OutputRegistry  │
│ (PluginRegistry │      │ (PluginRegistry │      │ (PluginRegistry │
│      Base)      │      │      Base)      │      │      Base)      │
└────────┬────────┘      └────────┬────────┘      └────────┬────────┘
         │                        │                        │
         └────────────────────────┼────────────────────────┘
                                  │
                                  ▼
                    ┌─────────────────────────────┐
                    │     Discovery Mechanisms    │
                    ├─────────────────────────────┤
                    │ 1. Built-in Plugins         │
                    │ 2. Entry Points             │
                    │ 3. Plugin Directory         │
                    │ 4. Runtime Registration     │
                    └─────────────────────────────┘
```

**Figure 1**: Plugin architecture overview. The MeteorDetectionPipeline orchestrates three plugin categories (inputs, detectors, outputs), each with an Abstract Base Class, Registry, and shared discovery mechanisms.

---

## 2. Plugin Architecture Design (v1.5.6)

### 2.1 Design Goals

The plugin architecture addresses several key requirements:

| Goal | Description | Implementation |
|------|-------------|----------------|
| **Extensibility** | Support third-party plugins | Abstract Base Classes + Registry |
| **Modularity** | Separate concerns cleanly | `inputs/`, `detectors/`, `outputs/` packages |
| **Discoverability** | Automatic plugin loading | Entry points + directory scanning |
| **Type Safety** | Compile-time type checking | Generic types + TypedDict |
| **Backward Compatibility** | Preserve existing behavior | Default implementations |

### 2.2 Plugin Categories

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          PLUGIN CATEGORY OVERVIEW                           │
└─────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                           INPUT LOADERS                                 │
  │  Purpose: Load and preprocess image files                               │
  │  ┌─────────────────────────────────────────────────────────────────┐    │
  │  │ Built-in:                                                       │    │
  │  │   • RawImageLoader (RAW files via rawpy, 2×2 binning)           │    │
  │  │                                                                 │    │
  │  │ Extension Points:                                               │    │
  │  │   • Video frame extractors                                      │    │
  │  │   • FITS file loaders (astronomy)                               │    │
  │  │   • Pre-processed image loaders                                 │    │
  │  └─────────────────────────────────────────────────────────────────┘    │
  └─────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                             DETECTORS                                   │
  │  Purpose: Implement meteor detection algorithms                         │
  │  ┌─────────────────────────────────────────────────────────────────┐    │
  │  │ Built-in:                                                       │    │
  │  │   • HoughDetector (Probabilistic Hough Transform)               │    │
  │  │   • SimpleThresholdDetector (basic threshold detection)         │    │
  │  │                                                                 │    │
  │  │ Extension Points:                                               │    │
  │  │   • Machine learning-based detectors (CNN, YOLO)                │    │
  │  │   • Template matching detectors                                 │    │
  │  │   • Multi-frame tracking detectors                              │    │
  │  └─────────────────────────────────────────────────────────────────┘    │
  └─────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │                          OUTPUT HANDLERS                                │
  │  Purpose: Manage result persistence and notifications                   │
  │  ┌─────────────────────────────────────────────────────────────────┐    │
  │  │ Built-in:                                                       │    │
  │  │   • FileOutputHandler (file system output)                      │    │
  │  │                                                                 │    │
  │  │ Extension Points:                                               │    │
  │  │   • Database storage handlers                                   │    │
  │  │   • Cloud upload handlers (S3, GCS)                             │    │
  │  │   • Notification handlers (Slack, webhook)                      │    │
  │  │   • Real-time streaming handlers                                │    │
  │  └─────────────────────────────────────────────────────────────────┘    │
  └─────────────────────────────────────────────────────────────────────────┘
```

**Figure 2**: Plugin category overview. Each category (inputs, detectors, outputs) has built-in implementations and well-defined extension points for third-party plugins.

### 2.3 Discovery Mechanisms

Plugins are loaded through a two-phase system: **discovery** (populating the registry) and **resolution** (looking up plugins by name). Understanding this distinction is important for predictable plugin loading.

#### Discovery Order

During the discovery phase (`Registry.discover()`), plugins are loaded in this order. Duplicates warn but don't overwrite:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          PLUGIN DISCOVERY ORDER                             │
└─────────────────────────────────────────────────────────────────────────────┘

  PHASE 1: Built-in Plugins
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  • RawImageLoader (input)                                               │
  │  • HoughDetector, SimpleThresholdDetector (detector)                    │
  │  • FileOutputHandler (output)                                           │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  PHASE 2: Entry Points (sorted alphabetically by entry-point name)
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  # pyproject.toml                                                       │
  │  [project.entry-points."detect_meteors.input"]                          │
  │  my_loader = "my_package.loaders:MyLoader"                              │
  │                                                                         │
  │  [project.entry-points."detect_meteors.detector"]                       │
  │  my_detector = "my_package.detectors:MyDetector"                        │
  │                                                                         │
  │  [project.entry-points."detect_meteors.output"]                         │
  │  my_handler = "my_package.handlers:MyHandler"                           │
  │                                                                         │
  │  • Standard Python package discovery                                    │
  │  • Works with pip-installed packages                                    │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  PHASE 3: Plugin Directories (sorted alphabetically by filename)
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  ~/.detect_meteors/                                                     │
  │    input_plugins/                                                       │
  │      my_loader.py  ← Auto-discovered                                    │
  │    detector_plugins/                                                    │
  │      my_detector.py                                                     │
  │    output_plugins/                                                      │
  │      my_handler.py                                                      │
  │                                                                         │
  │  • For local/user plugins                                               │
  │  • No package installation required                                     │
  │  • Classes with `plugin_name` auto-registered (no manual register())    │
  └─────────────────────────────────────────────────────────────────────────┘
```

**Figure 3**: Plugin discovery order. Built-in plugins are loaded first, followed by entry points, then plugin directory contents. Duplicates generate warnings but don't overwrite.

#### Resolution Priority

When looking up a plugin via `Registry.get(name)`, the resolution order differs from discovery:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        PLUGIN RESOLUTION PRIORITY                           │
└─────────────────────────────────────────────────────────────────────────────┘

  PRIORITY 1: Runtime Registration (Highest)
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  LoaderRegistry.register(MyCustomLoader)                                │
  │  DetectorRegistry.register(MyMLDetector)                                │
  │                                                                         │
  │  • For testing and dynamic plugin loading                               │
  │  • Takes precedence over discovered plugins with same name              │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  PRIORITY 2: Discovered Plugins
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  • Built-in plugins                                                     │
  │  • Entry point plugins                                                  │
  │  • Plugin directory plugins                                             │
  └─────────────────────────────────────────────────────────────────────────┘
```

**Figure 4**: Plugin resolution priority. Runtime-registered plugins take highest priority, allowing tests and specialized runs to override discovered plugins.

---

## 3. Input Loader Plugins

### 3.1 Interface Definition

```python
class BaseInputLoader(ABC, Generic[ConfigType]):
    """Abstract base class for input loader plugins."""
    
    # Plugin identification
    plugin_name: str = ""           # Unique identifier (required)
    name: str = "BaseInputLoader"   # Human-readable name
    version: str = "1.0.0"          # Plugin version
    
    # Configuration
    config: ConfigType              # Plugin configuration instance
    
    @abstractmethod
    def load(self, filepath: str) -> Any:
        """Load an image from the given filepath.
        
        Args:
            filepath: Path to the image file to load.
            
        Returns:
            Loaded image data (typically a numpy array).
        """
        pass
    
    def get_info(self) -> Dict[str, str]:
        """Get information about the loader."""
        return {
            "plugin_name": self.plugin_name,
            "name": self.name,
            "version": self.version,
            "class": self.__class__.__name__,
        }
```

### 3.2 RawImageLoader (Default)

The built-in `RawImageLoader` processes RAW files from various camera manufacturers:

```python
class RawImageLoader(BaseInputLoader[RawLoaderConfig]):
    """RAW image loader using rawpy with 2×2 binning."""
    
    plugin_name = "raw"
    name = "RAW Image Loader"
    version = "1.0.0"
    
    # Supported formats: ORF, CR2, CR3, ARW, NEF, RAF, DNG, RW2, ...
```

### 3.3 Custom Loader Development

```python
from meteor_core.inputs.base import BaseInputLoader
from dataclasses import dataclass

@dataclass
class FITSLoaderConfig:
    """Configuration for FITS file loader."""
    hdu_index: int = 0
    apply_wcs: bool = False

class FITSLoader(BaseInputLoader[FITSLoaderConfig]):
    """FITS file loader for astronomical data."""
    
    plugin_name = "fits"
    name = "FITS Image Loader"
    version = "1.0.0"
    
    ConfigType = FITSLoaderConfig
    
    def __init__(self, config: FITSLoaderConfig = None):
        self.config = config or FITSLoaderConfig()
    
    def load(self, filepath: str) -> np.ndarray:
        from astropy.io import fits
        with fits.open(filepath) as hdul:
            data = hdul[self.config.hdu_index].data
        return data.astype(np.uint16)
```

---

## 4. Detector Plugins

### 4.1 Interface Definition

```python
class BaseDetector(ABC, Generic[ConfigType]):
    """Abstract base class for meteor detection algorithms."""
    
    plugin_name: str = ""
    name: str = "BaseDetector"
    version: str = "1.0.0"
    
    @abstractmethod
    def detect(
        self,
        current_image: np.ndarray,
        previous_image: np.ndarray,
        roi_mask: np.ndarray,
        params: Dict[str, Any],
    ) -> Tuple[bool, float, List[Tuple[int, int, int, int]], float, Optional[np.ndarray]]:
        """Detect meteor candidates by comparing two consecutive frames.
        
        Returns:
            Tuple of:
                - is_candidate: Whether a meteor candidate was detected
                - line_score: Hough line detection score
                - line_segments: List of (x1, y1, x2, y2) tuples
                - max_aspect_ratio: Maximum aspect ratio of detected contours
                - debug_image: Optional visualization (BGR)
        """
        pass
    
    @abstractmethod
    def compute_line_score(
        self, 
        mask: np.ndarray, 
        hough_params: Dict[str, int]
    ) -> Tuple[float, List[Tuple[int, int, int, int]]]:
        """Compute line detection score using Hough transform."""
        pass
    
    def validate_params(self, params: Dict[str, Any]) -> bool:
        """Validate detection parameters."""
        required_keys = [
            "diff_threshold", "min_area", "min_aspect_ratio",
            "hough_threshold", "hough_min_line_length", 
            "hough_max_line_gap", "min_line_score",
        ]
        return all(key in params for key in required_keys)
```

### 4.2 HoughDetector (Default)

The built-in `HoughDetector` implements the Probabilistic Hough Transform:

```python
class HoughDetector(BaseDetector[HoughDetectorConfig]):
    """Meteor detector using Probabilistic Hough Transform."""
    
    plugin_name = "hough"
    name = "Probabilistic Hough Transform Detector"
    version = "1.0.0"
    
    # Processing stages:
    # 1. Frame differencing
    # 2. Thresholding
    # 3. Morphological opening
    # 4. Contour analysis
    # 5. Hough line detection
```

### 4.3 Custom Detector Development

```python
from meteor_core.detectors.base import BaseDetector
import torch

class YOLODetector(BaseDetector):
    """Machine learning-based detector using YOLO."""
    
    plugin_name = "yolo"
    name = "YOLO Meteor Detector"
    version = "1.0.0"
    
    def __init__(self, config=None):
        self.model = torch.hub.load('ultralytics/yolov5', 'custom', 
                                     path='meteor_model.pt')
    
    def detect(self, current_image, previous_image, roi_mask, params):
        # Difference image for context
        diff = cv2.absdiff(current_image, previous_image)
        
        # Run YOLO inference
        results = self.model(diff)
        
        # Process detections...
        is_candidate = len(results.xyxy[0]) > 0
        return is_candidate, score, segments, aspect_ratio, debug_image
```

---

## 5. Output Handler Plugins

### 5.1 Interface Definition

```python
class BaseOutputHandler(ABC):
    """Abstract base class for output handling plugins."""
    
    plugin_name: str = ""
    name: str = "BaseOutputHandler"
    version: str = "1.0.0"
    
    @abstractmethod
    def save_candidate(
        self,
        source_path: str,
        filename: str,
        debug_image: Optional[np.ndarray] = None,
        roi_polygon: Optional[List[List[int]]] = None,
    ) -> bool:
        """Save a meteor candidate and optional debug visualization.
        
        Returns:
            True when the candidate was persisted, False when skipped.
        """
        pass
    
    @abstractmethod
    def save_debug_image(
        self,
        debug_image: np.ndarray,
        filename: str,
        roi_polygon: Optional[List[List[int]]] = None,
    ) -> str:
        """Persist a debug visualization and return its path."""
        pass
    
    # === Progress notification hooks (optional overrides) ===
    
    def on_candidate_detected(
        self, filename: str, saved: bool, 
        score: float = 0.0, aspect_ratio: float = 0.0
    ) -> None:
        """Hook called when a candidate is detected."""
        pass
    
    def on_batch_complete(
        self, processed_count: int, detected_count: int, batch_size: int
    ) -> None:
        """Hook called when a batch of images is processed."""
        pass
    
    def on_pipeline_complete(
        self, total_processed: int, total_detected: int, elapsed_seconds: float
    ) -> None:
        """Hook called when the pipeline completes."""
        pass
```

### 5.2 FileOutputHandler (Default)

The built-in `FileOutputHandler` writes candidates to the file system:

```python
class FileOutputHandler(BaseOutputHandler):
    """File system-based output handler."""
    
    plugin_name = "file"
    name = "File Output Handler"
    version = "1.0.0"
    
    # Features:
    # - Copy source files to output directory
    # - Save debug visualizations with ROI overlay
    # - Maintain progress file for resume capability
```

### 5.3 Custom Handler Development

```python
from meteor_core.outputs.base import BaseOutputHandler
import requests

class SlackNotificationHandler(BaseOutputHandler):
    """Output handler with Slack notifications."""
    
    plugin_name = "slack"
    name = "Slack Notification Handler"
    version = "1.0.0"
    
    def __init__(self, config):
        self.webhook_url = config.webhook_url
        self.base_handler = FileOutputHandler(config.file_config)
    
    def save_candidate(self, source_path, filename, debug_image=None, roi_polygon=None):
        # Delegate to file handler
        saved = self.base_handler.save_candidate(
            source_path, filename, debug_image, roi_polygon
        )
        
        # Send Slack notification
        if saved:
            requests.post(self.webhook_url, json={
                "text": f"🌠 Meteor candidate detected: {filename}"
            })
        
        return saved
    
    def on_pipeline_complete(self, total_processed, total_detected, elapsed_seconds):
        requests.post(self.webhook_url, json={
            "text": f"✅ Processing complete: {total_detected}/{total_processed} "
                    f"candidates in {elapsed_seconds:.1f}s"
        })
```

---

## 6. Type Safety and ABC Migration (v1.5.7, v1.5.10)

### 6.1 TypedDict Implementation (v1.5.7)

TypedDict classes provide compile-time type checking for structured data:

```python
from typing import TypedDict, Optional, List

class DetectionResult(TypedDict):
    """Type-safe detection result structure."""
    is_candidate: bool
    line_score: float
    line_segments: List[Tuple[int, int, int, int]]
    max_aspect_ratio: float
    debug_image: Optional[np.ndarray]

class ExifMetadata(TypedDict, total=False):
    """EXIF metadata with optional fields."""
    focal_length: float
    focal_length_35mm: float
    iso: int
    exposure_time: float
    f_number: float
    camera_make: str
    camera_model: str
```

### 6.2 Protocol to ABC Migration (v1.5.10)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PROTOCOL → ABC MIGRATION COMPARISON                     │
└─────────────────────────────────────────────────────────────────────────────┘

  Protocol-based (v1.5.6-v1.5.9)          ABC-based (v1.5.10+)
  ┌─────────────────────────────┐        ┌─────────────────────────────┐
  │ class InputLoader(Protocol):│        │ class BaseInputLoader(ABC): │
  │     def load(self, ..): ... │   ──▶  │     @abstractmethod         │
  │                             │        │     def load(self, ..): ... │
  └─────────────────────────────┘        └─────────────────────────────┘

  Characteristics:                        Characteristics:
  • Structural typing (duck typing)       • Nominal typing (inheritance)
  • No runtime enforcement                • Runtime isinstance() checks
  • Flexible but less explicit            • Explicit inheritance required
  • Better for simple interfaces          • Better for complex hierarchies
```

**Migration Benefits:**

| Aspect | Protocol | ABC (Current) |
|--------|----------|---------------|
| Runtime validation | ❌ No | ✅ `isinstance()` works |
| IDE support | ⚠️ Limited | ✅ Full autocomplete |
| Error messages | ⚠️ Cryptic | ✅ Clear inheritance errors |
| Default implementations | ❌ No | ✅ Shared methods |
| Documentation | ⚠️ Implicit | ✅ Explicit hierarchy |

---

## 7. Registry System (v1.5.11-1.5.12)

### 7.1 Unified Registry Pattern

All plugin registries inherit from `PluginRegistryBase`:

```python
class PluginRegistryBase(Generic[PluginType]):
    """Base class providing common registry behaviors."""
    
    _plugin_kind: str = "plugin"        # "input", "detector", "output"
    _discovered: Dict[str, Type] = {}   # Discovered plugins (cached)
    _custom: Dict[str, Type] = {}       # Runtime-registered plugins
    
    @classmethod
    def discover(cls, force: bool = False) -> Dict[str, Type]:
        """Discover available plugins (cached, lazy)."""
        ...
    
    @classmethod
    def get(cls, name: str) -> Type:
        """Get plugin class by name (case-insensitive)."""
        ...
    
    @classmethod
    def register(cls, plugin_cls: Type) -> None:
        """Register a plugin class at runtime."""
        ...
    
    @classmethod
    def unregister(cls, name: str) -> bool:
        """Unregister a plugin by name."""
        ...
    
    @classmethod
    def list_available(cls) -> List[str]:
        """List all available plugin names."""
        ...
```

### 7.2 Case-Insensitive Lookup (v1.5.11)

```python
# All equivalent - names normalized to lowercase
InputRegistry.get("raw")      # ✓
InputRegistry.get("RAW")      # ✓ → normalized to "raw"
InputRegistry.get("Raw")      # ✓ → normalized to "raw"

DetectorRegistry.get("hough")  # ✓
DetectorRegistry.get("HOUGH")  # ✓ → normalized to "hough"
```

### 7.3 Configuration Coercion

The registry automatically coerces configuration to the plugin's expected type:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          CONFIG COERCION FLOW                               │
└─────────────────────────────────────────────────────────────────────────────┘

  Input Config                    Plugin ConfigType              Result
  ┌──────────────┐               ┌──────────────┐              ┌───────────┐
  │ None         │ ──────────▶   │ ConfigType() │  ──────────▶ │ Default   │
  └──────────────┘               │ (no args)    │              │ Instance  │
                                 └──────────────┘              └───────────┘

  ┌──────────────┐               ┌──────────────┐              ┌───────────┐
  │ {"key": val} │ ──────────▶   │ @dataclass   │  ──────────▶ │ Dataclass │
  │ (dict)       │               │ ConfigType   │              │ Instance  │
  └──────────────┘               └──────────────┘              └───────────┘

  ┌──────────────┐               ┌──────────────┐              ┌───────────┐
  │ {"key": val} │ ──────────▶   │ Pydantic     │  ──────────▶ │ Pydantic  │
  │ (dict)       │               │ BaseModel    │              │ Instance  │
  └──────────────┘               └──────────────┘              └───────────┘

  ┌──────────────┐                                             ┌───────────┐
  │ ConfigType() │ ─────────────────────────────────────────▶  │ Pass-     │
  │ (instance)   │                                             │ through   │
  └──────────────┘                                             └───────────┘
```

---

## 8. Error Handling and Diagnostics (v1.5.12)

### 8.1 Exception Hierarchy

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           EXCEPTION HIERARCHY                               │
└─────────────────────────────────────────────────────────────────────────────┘

  MeteorError (Base)
  ├── message: str
  ├── filepath: Optional[str]
  ├── original_error: Optional[BaseException]
  ├── context: Dict[str, Any]
  ├── get_diagnostic_info() → DiagnosticInfo
  └── format_for_issue() → str
      │
      ├── MeteorLoadError
      │   └── File loading failures (RAW decode, I/O errors)
      │
      ├── MeteorUnsupportedFormatError
      │   └── Unsupported file format detected
      │
      ├── MeteorValidationError
      │   └── Parameter validation failures
      │
      ├── MeteorConfigError
      │   └── Configuration errors (invalid presets, conflicts)
      │
      ├── MeteorOutputError
      │   └── Output operation failures
      │       │
      │       ├── MeteorWriteError
      │       │   └── File write failures
      │       │
      │       └── MeteorProgressError
      │           └── Progress file corruption/conflicts
```

### 8.2 Structured Logging

All components use the standard `logging` module with consistent patterns:

```python
import logging

logger = logging.getLogger(__name__)

# Debug: Detailed operation info
logger.debug(
    "%s.discover: completed, found %d %s(s): %s",
    cls.__name__, len(discovered), cls._plugin_kind,
    ", ".join(sorted(discovered.keys()))
)

# Info: Normal operation events
logger.info(
    "%s.register: registered %s '%s' (%s.%s)",
    cls.__name__, cls._plugin_kind, name,
    plugin_cls.__module__, plugin_cls.__name__
)

# Warning: Recoverable issues
logger.warning(
    "%s.get('%s'): %s not found. Available: %s",
    cls.__name__, name, cls._plugin_kind, available_str
)

# Error: Failures requiring attention
logger.error(
    "%s.register: invalid %s class %s",
    cls.__name__, cls._plugin_kind, plugin_cls
)
```

### 8.3 Diagnostic Reporting

```python
@dataclass
class DiagnosticInfo:
    """Diagnostic information for error reporting."""
    
    # System info
    version: str                    # meteor_core version
    python_version: str             # Python version
    platform: str                   # OS and architecture
    timestamp: str                  # ISO format timestamp
    
    # File info (if applicable)
    filepath: Optional[str]
    file_exists: Optional[bool]
    file_size: Optional[int]
    
    # Error details
    error_type: str
    error_message: str
    original_error_type: Optional[str]
    original_error_message: Optional[str]
    
    # Additional context
    context: Dict[str, Any]
    dependencies: Dict[str, str]    # Package versions
    
    def format_for_issue(self, locale: str = "en") -> str:
        """Generate GitHub issue-ready markdown report."""
        ...
```

**Example Diagnostic Report:**

```markdown
# Meteor Detection - Diagnostic Report

## Diagnostic Information
- meteor_core version: 1.5.13
- Python version: 3.12.0
- Platform: Darwin 23.1.0 (arm64)
- Timestamp: 2025-12-20T10:30:00+00:00

### File Information
- Path: /path/to/image.orf
- Exists: True
- Size: 15728640 bytes

### Error Details
- Type: MeteorLoadError
- Message: Failed to decode RAW file
- Original Error: LibRaw exception: invalid format

### Dependencies
- rawpy: 0.19.0
- numpy: 1.26.0
- opencv-python: 4.8.1
```

---

## 9. Internationalization (v1.5.13)

### 9.1 Localization Policy

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           LOCALIZATION POLICY                               │
└─────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │ LOCALIZED (User-facing)                                                 │
  │ ├── Progress messages ("処理中...", "Checking...")                       │
  │ ├── Prompts and confirmations                                           │
  │ ├── Summary messages ("完了！候補を 5 件抽出しました")                      │
  │ └── Warning/error descriptions for users                                │
  └─────────────────────────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────────────────────────┐
  │ ENGLISH ONLY (System-level)                                             │
  │ ├── Log messages (DEBUG, INFO, WARNING, ERROR)                          │
  │ ├── Exception messages and stack traces                                 │
  │ ├── File names and paths                                                │
  │ ├── Technical terms ("NPF Rule", "Hough Transform")                     │
  │ └── Diagnostic reports (for GitHub issues)                              │
  └─────────────────────────────────────────────────────────────────────────┘
```

**Figure 5**: Localization policy. User-facing messages are localized; system-level content (logs, exceptions, technical terms) remains in English for consistency and issue reporting.

### 9.2 Locale Selection

Locale is determined by precedence:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       LOCALE SELECTION PRECEDENCE                           │
└─────────────────────────────────────────────────────────────────────────────┘

  Priority 1: CLI Option
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  python detect_meteors_cli.py --locale ja                               │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  Priority 2: Environment Variable
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  export DETECT_METEORS_LOCALE=ja                                        │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  Priority 3: System Default
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  locale.getdefaultlocale()[0] → "en_US" → "en"                          │
  └─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
  Fallback: English
  ┌─────────────────────────────────────────────────────────────────────────┐
  │  DEFAULT_LOCALE = "en"                                                  │
  └─────────────────────────────────────────────────────────────────────────┘
```

**Figure 6**: Locale selection precedence. CLI option takes highest priority, followed by environment variable, system default, and finally English as the fallback.

### 9.3 Message Catalog Format

Message catalogs use YAML with ICU-style plural rules:

```yaml
# meteor_core/locales/en/messages.yaml
ui:
  run:
    summary: "{count, plural, =0 {Complete! No candidates extracted} one {Found # candidate} other {Found # candidates}}"
  pipeline:
    found_files: "Found {count} files"
    processing:
      start: "Starting processing: {count} image pairs"
      parallel: "Parallel processing: {workers} workers, batch size: {batch_size}"

# meteor_core/locales/ja/messages.yaml
ui:
  run:
    summary: "{count, plural, =0 {完了！抽出された候補はありませんでした} other {完了！候補を # 件抽出しました}}"
  pipeline:
    found_files: "{count} 件のファイルを検出しました"
    processing:
      start: "{count} 組の画像を処理開始"
      parallel: "並列処理: {workers} ワーカー, バッチサイズ: {batch_size}"
```

### 9.4 Adding New Languages

To add a new language (e.g., French):

1. **Create locale directory:**
   ```
   meteor_core/locales/fr/
   ├── __init__.py
   └── messages.yaml
   ```

2. **Copy English template and translate:**
   ```yaml
   # meteor_core/locales/fr/messages.yaml
   ui:
     run:
       summary: "{count, plural, =0 {Terminé ! Aucun candidat extrait} one {Trouvé # candidat} other {Trouvé # candidats}}"
   ```

3. **Test with locale option:**
   ```bash
   python detect_meteors_cli.py --locale fr
   ```

### 9.5 API Usage

```python
from meteor_core.i18n import get_message

# Simple message
msg = get_message("ui.pipeline.found_files", count=42)
# → "Found 42 files" (en) / "42 件のファイルを検出しました" (ja)

# Plural handling
msg = get_message("ui.run.summary", count=1)
# → "Found 1 candidate" (en)

msg = get_message("ui.run.summary", count=5)
# → "Found 5 candidates" (en) / "完了！候補を 5 件抽出しました" (ja)
```

---

## 10. Summary

Version 1.5.6 through 1.5.13 introduced comprehensive architectural enhancements:

1. **Plugin Architecture (v1.5.6)**: Modular design with three plugin categories (inputs, detectors, outputs), enabling third-party extensions without modifying core code

2. **Type Safety (v1.5.7)**: TypedDict classes for structured data validation, improving IDE support and catching errors at development time

3. **Code Quality (v1.5.8-1.5.9)**: flake8 linting, Black formatting, pre-commit hooks, and PEP 621 project configuration

4. **ABC Migration (v1.5.10)**: Transition from Protocol to Abstract Base Classes, providing runtime validation and clearer inheritance hierarchies

5. **Registry System (v1.5.11-1.5.12)**: Unified `PluginRegistryBase` with case-insensitive lookup, automatic configuration coercion, and multiple discovery mechanisms

6. **Error Handling (v1.5.12)**: Comprehensive exception hierarchy with `MeteorError` family, structured logging, and diagnostic reporting for GitHub issues

7. **Internationalization (v1.5.13)**: Multilingual UI support with YAML message catalogs, ICU-style plural rules, and locale selection hierarchy

These enhancements establish a solid foundation for the v2.0 stable release, enabling community contributions, machine learning integration, and global accessibility.

---

## References

### Plugin Development

1. [PLUGIN_AUTHOR_GUIDE](https://github.com/shin3tky/detect_meteors/blob/main/PLUGIN_AUTHOR_GUIDE.md) — Comprehensive plugin development documentation

2. Python Packaging Authority. "Entry Points Specification." https://packaging.python.org/en/latest/specifications/entry-points/

### Type System

3. Python Documentation. "typing — Support for type hints." https://docs.python.org/3/library/typing.html

4. PEP 589 — TypedDict: Type Hints for Dictionaries with a Fixed Set of Keys

### Internationalization

5. ICU User Guide. "Formatting Messages." https://unicode-org.github.io/icu/userguide/format_parse/messages/

6. CLDR Plural Rules. https://cldr.unicode.org/index/cldr-spec/plural-rules

### Related Documents

- [[Technical Processing Overview|Technical Processing Overview]] — Main system architecture and algorithms
- [[Auto‐Parameter Estimation (Empirical)|Technical Processing Overview Auto‐Parameter Estimation (Empirical)]] — Auto-parameter estimation methodology
- [[Physics‐Based Optimization (NPF Rule)|Technical Processing Overview Physics‐Based Optimization (NPF Rule)]] — NPF Rule and EXIF metadata integration
- [[Advanced Sensor & Optics Support|Technical Processing Overview Advanced Sensor & Optics Support]] — Sensor presets and fisheye correction

---

## Document Version

| Field | Value |
|-------|-------|
| Document Version | 1.1 |
| Last Updated | 2025-12-29 |
| Software Version | 1.5.13 |
| Predecessor | [[Technical Processing Overview Advanced Sensor & Optics Support]] |
| Successor | [[Technical Processing Overview Hook System Architecture]] |
