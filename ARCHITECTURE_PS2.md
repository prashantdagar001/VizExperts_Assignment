# Problem Statement 2: Location & Dimension Verification

## High-Level Architecture

### Overview
This document outlines the detailed architecture for verifying that parts in a real image are at the correct location and have correct dimensions compared to the CAD model.

---

## System Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────┐
│                         INPUT LAYER                                   │
├────────────────┬────────────────┬────────────────┬────────────────────┤
│   CAD Image    │   Real Image   │  Mask Image    │   JSON Mapping     │
└────────┬───────┴───────┬────────┴────────┬───────┴─────────┬──────────┘
         │               │                 │                 │
         └───────────────┴─────────────────┴─────────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │  PREPROCESSING MODULE   │
                    └────────────┬────────────┘
                                 │
                ┌────────────────┼────────────────┐
                │                │                │
      ┌─────────▼──────┐  ┌──────▼──────┐  ┌─────▼──────────┐
      │ IMAGE ALIGNMENT│  │   PART      │  │ CALIBRATION    │
      │   & REGISTRATION│  │SEGMENTATION │  │  & SCALING     │
      └─────────┬──────┘  └──────┬──────┘  └─────┬──────────┘
                │                │                │
                └────────────────┼────────────────┘
                                 │
              ┌──────────────────▼──────────────────┐
              │      PART LOCALIZATION MODULE        │
              │  (Extract positions & dimensions)    │
              └──────────────────┬──────────────────┘
                                 │
                ┌────────────────┼────────────────┐
                │                │                │
    ┌───────────▼──────────┐  ┌──▼──────────────────┐
    │   POSITION           │  │    DIMENSION         │
    │  VERIFICATION        │  │   VERIFICATION       │
    │   MODULE             │  │     MODULE           │
    └───────────┬──────────┘  └──┬──────────────────┘
                │                │
                └────────────────┼────────────────┘
                                 │
              ┌──────────────────▼──────────────────┐
              │    ANALYSIS & REPORT GENERATION     │
              └──────────────────┬──────────────────┘
                                 │
                ┌────────────────┼────────────────┐
                │                │                │
      ┌─────────▼──────┐  ┌──────▼──────┐  ┌─────▼──────────┐
      │ VISUALIZATION  │  │   JSON       │  │   METRICS       │
      │   OVERLAYS     │  │  REPORT      │  │  DASHBOARD      │
      └────────────────┘  └──────────────┘  └────────────────┘
```

---

## Module 1: Preprocessing Module

### 1.1 Input Validation
**Purpose:** Validate all input images and data

**Components:**
- Image dimension checker
- File format validator
- JSON schema validator
- Data completeness checker

**Outputs:**
- Validated images
- Parsed JSON data
- Error reports if validation fails

---

## Module 2: Image Alignment & Registration

### 2.1 Feature Detection
**Purpose:** Extract keypoints from both CAD and Real images for alignment

**Algorithm Options:**
1. **SIFT (Scale-Invariant Feature Transform)**
   - Pros: Robust to scale, rotation, illumination
   - Cons: Patented (commercial use), slower

2. **ORB (Oriented FAST and Rotated BRIEF)** - RECOMMENDED
   - Pros: Fast, patent-free, good performance
   - Cons: Less robust than SIFT for extreme transformations

3. **AKAZE**
   - Pros: Better than ORB for non-planar objects
   - Cons: Slower than ORB

**Implementation:**
```python
import cv2

# Feature detector
detector = cv2.ORB_create(nfeatures=5000)

# Detect keypoints and compute descriptors
kp_cad, des_cad = detector.detectAndCompute(cad_image, None)
kp_real, des_real = detector.detectAndCompute(real_image, None)
```

### 2.2 Feature Matching
**Purpose:** Find correspondences between CAD and Real images

**Algorithm:**
- BFMatcher (Brute Force Matcher) with Hamming distance for ORB
- FLANN (Fast Library for Approximate Nearest Neighbors) for SIFT

**Implementation:**
```python
# Create matcher
matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)

# Match features
matches = matcher.knnMatch(des_cad, des_real, k=2)

# Apply Lowe's ratio test
good_matches = []
for m, n in matches:
    if m.distance < 0.75 * n.distance:
        good_matches.append(m)
```

### 2.3 Homography Estimation
**Purpose:** Compute transformation matrix to align Real image to CAD coordinate system

**Algorithm:** RANSAC (Random Sample Consensus)

**Implementation:**
```python
# Extract matched point coordinates
src_pts = np.float32([kp_cad[m.queryIdx].pt for m in good_matches])
dst_pts = np.float32([kp_real[m.trainIdx].pt for m in good_matches])

# Compute homography using RANSAC
H, mask = cv2.findHomography(dst_pts, src_pts, cv2.RANSAC, 5.0)

# Warp real image to CAD coordinate system
h, w = cad_image.shape[:2]
aligned_real = cv2.warpPerspective(real_image, H, (w, h))
```

**Quality Metrics:**
- Number of inliers (good matches after RANSAC)
- Reprojection error
- Minimum acceptable inliers: 50

### 2.4 Alignment Validation
**Purpose:** Verify alignment quality

**Metrics:**
- Percentage of inlier matches
- Average reprojection error
- Visual inspection overlay

**Thresholds:**
- Minimum inliers: 50 matches
- Maximum reprojection error: 5 pixels

---

## Module 3: Part Segmentation & Localization

### 3.1 CAD Part Extraction
**Purpose:** Extract each part's position and dimensions from CAD

**Process:**
```python
def extract_part_from_cad(mask_image, stencil_value):
    # Create binary mask for specific part
    part_mask = (mask_image == stencil_value).astype(np.uint8)

    # Find contours
    contours, _ = cv2.findContours(part_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Get bounding box
    x, y, w, h = cv2.boundingRect(contours[0])

    # Calculate centroid
    M = cv2.moments(contours[0])
    cx = int(M['m10'] / M['m00'])
    cy = int(M['m01'] / M['m00'])

    # Calculate area
    area = cv2.contourArea(contours[0])

    return {
        'bbox': (x, y, w, h),
        'centroid': (cx, cy),
        'area': area,
        'contour': contours[0]
    }
```

**Outputs for Each Part:**
- Bounding box: (x, y, width, height)
- Centroid: (cx, cy)
- Area: pixel area
- Contour: full contour points
- Orientation: angle (if applicable)

### 3.2 Real Part Detection
**Purpose:** Detect and localize parts in aligned real image

**Approach 1: Template Matching with Masks**
```python
def detect_part_in_real(aligned_real, cad_template, cad_mask):
    # Use masked template matching
    result = cv2.matchTemplate(aligned_real, cad_template, cv2.TM_CCORR_NORMED, mask=cad_mask)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

    return max_loc, max_val
```

**Approach 2: Contour Matching**
```python
def detect_part_by_contour(aligned_real, expected_position, search_radius=50):
    # Extract region around expected position
    x, y = expected_position
    roi = aligned_real[y-search_radius:y+search_radius,
                       x-search_radius:x+search_radius]

    # Edge detection
    edges = cv2.Canny(roi, 50, 150)

    # Find contours
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Match contours to expected shape
    # ... shape matching logic ...

    return detected_contour, confidence
```

**Approach 3: Deep Learning (Advanced)** - RECOMMENDED FOR PRODUCTION
```python
# Use pre-trained object detection model
# Fine-tune on CAD/Real image pairs

# Option A: Faster R-CNN
# Option B: YOLO
# Option C: Segment Anything Model (SAM)

# Pseudo-code:
model = load_pretrained_model()
detections = model.detect(aligned_real)
matched_detections = match_to_parts(detections, cad_parts)
```

---

## Module 4: Position Verification Module

### 4.1 Centroid Distance Calculation
**Purpose:** Measure displacement between expected and actual positions

**Implementation:**
```python
def calculate_position_error(cad_centroid, real_centroid):
    # Euclidean distance
    dx = real_centroid[0] - cad_centroid[0]
    dy = real_centroid[1] - cad_centroid[1]
    distance = np.sqrt(dx**2 + dy**2)

    # Direction vector
    angle = np.arctan2(dy, dx) * 180 / np.pi

    return {
        'offset_x': dx,
        'offset_y': dy,
        'distance': distance,
        'angle': angle
    }
```

**Metrics:**
- Offset in X direction (pixels)
- Offset in Y direction (pixels)
- Euclidean distance (pixels)
- Displacement angle (degrees)

### 4.2 IoU (Intersection over Union) Calculation
**Purpose:** Measure spatial overlap between expected and actual regions

**Implementation:**
```python
def calculate_iou(bbox1, bbox2):
    # bbox format: (x, y, w, h)
    x1, y1, w1, h1 = bbox1
    x2, y2, w2, h2 = bbox2

    # Calculate intersection
    xi1 = max(x1, x2)
    yi1 = max(y1, y2)
    xi2 = min(x1 + w1, x2 + w2)
    yi2 = min(y1 + h1, y2 + h2)

    intersection = max(0, xi2 - xi1) * max(0, yi2 - yi1)

    # Calculate union
    area1 = w1 * h1
    area2 = w2 * h2
    union = area1 + area2 - intersection

    # IoU
    iou = intersection / union if union > 0 else 0

    return iou
```

**Thresholds:**
- IoU > 0.8: CORRECT POSITION
- 0.5 < IoU <= 0.8: SLIGHTLY MISALIGNED
- IoU <= 0.5: MISALIGNED

### 4.3 Contour Similarity
**Purpose:** Compare shapes of expected vs actual parts

**Implementation:**
```python
def compare_contours(contour1, contour2):
    # Hu Moments (shape descriptor)
    hu1 = cv2.HuMoments(cv2.moments(contour1)).flatten()
    hu2 = cv2.HuMoments(cv2.moments(contour2)).flatten()

    # Log scale
    hu1 = -np.sign(hu1) * np.log10(np.abs(hu1))
    hu2 = -np.sign(hu2) * np.log10(np.abs(hu2))

    # Similarity (lower is better)
    similarity = np.linalg.norm(hu1 - hu2)

    return similarity
```

### 4.4 Position Classification
**Purpose:** Categorize position status

**Classification Logic:**
```python
def classify_position(centroid_distance, iou, threshold_distance=10, threshold_iou=0.7):
    if centroid_distance <= threshold_distance and iou >= threshold_iou:
        return "CORRECT_POSITION"
    elif centroid_distance <= threshold_distance * 2 and iou >= threshold_iou * 0.7:
        return "SLIGHTLY_MISALIGNED"
    else:
        return "MISALIGNED"
```

**Categories:**
- CORRECT_POSITION: Within acceptable tolerance
- SLIGHTLY_MISALIGNED: Minor deviation
- MISALIGNED: Significant deviation
- MISSING: Part not detected

---

## Module 5: Dimension Verification Module

### 5.1 Scale Calibration
**Purpose:** Establish pixel-to-real-world unit conversion

**Approaches:**

**A. Known Reference Object**
```python
def calibrate_scale(known_object_pixels, known_object_mm):
    # pixels/mm ratio
    scale_factor = known_object_pixels / known_object_mm
    return scale_factor
```

**B. Relative Scaling (CAD to Real)**
```python
def calculate_relative_scale(cad_reference_size, real_reference_size):
    # Use a large stable part as reference
    scale_ratio = real_reference_size / cad_reference_size
    return scale_ratio
```

### 5.2 Dimension Extraction
**Purpose:** Extract dimensional measurements

**Implementation:**
```python
def extract_dimensions(bbox, contour):
    x, y, w, h = bbox

    # Basic dimensions
    width = w
    height = h
    area = cv2.contourArea(contour)
    perimeter = cv2.arcLength(contour, closed=True)

    # Aspect ratio
    aspect_ratio = width / height if height > 0 else 0

    # Minimum enclosing circle
    (cx, cy), radius = cv2.minEnclosingCircle(contour)

    # Rotated bounding box (oriented)
    rect = cv2.minAreaRect(contour)
    box_width, box_height = rect[1]
    angle = rect[2]

    return {
        'width': width,
        'height': height,
        'area': area,
        'perimeter': perimeter,
        'aspect_ratio': aspect_ratio,
        'min_enclosing_radius': radius,
        'oriented_width': box_width,
        'oriented_height': box_height,
        'orientation_angle': angle
    }
```

### 5.3 Dimension Comparison
**Purpose:** Compare CAD vs Real dimensions

**Implementation:**
```python
def compare_dimensions(cad_dims, real_dims, tolerance=0.05):
    # Calculate ratios
    width_ratio = real_dims['width'] / cad_dims['width']
    height_ratio = real_dims['height'] / cad_dims['height']
    area_ratio = real_dims['area'] / cad_dims['area']

    # Calculate percentage differences
    width_diff_pct = abs(width_ratio - 1.0) * 100
    height_diff_pct = abs(height_ratio - 1.0) * 100
    area_diff_pct = abs(area_ratio - 1.0) * 100

    # Check if within tolerance
    width_ok = abs(width_ratio - 1.0) <= tolerance
    height_ok = abs(height_ratio - 1.0) <= tolerance
    area_ok = abs(area_ratio - 1.0) <= tolerance

    return {
        'width_ratio': width_ratio,
        'height_ratio': height_ratio,
        'area_ratio': area_ratio,
        'width_diff_percent': width_diff_pct,
        'height_diff_percent': height_diff_pct,
        'area_diff_percent': area_diff_pct,
        'width_acceptable': width_ok,
        'height_acceptable': height_ok,
        'area_acceptable': area_ok
    }
```

### 5.4 Dimension Classification
**Purpose:** Categorize dimensional status

**Classification Logic:**
```python
def classify_dimensions(width_ratio, height_ratio, area_ratio, tolerance=0.05):
    # Average ratio
    avg_ratio = (width_ratio + height_ratio) / 2

    if abs(avg_ratio - 1.0) <= tolerance:
        return "CORRECT_SIZE"
    elif avg_ratio > 1.0 + tolerance:
        return "OVERSIZED"
    elif avg_ratio < 1.0 - tolerance:
        return "UNDERSIZED"
    else:
        return "INCORRECT_ASPECT_RATIO"
```

**Categories:**
- CORRECT_SIZE: Within tolerance (e.g., ±5%)
- OVERSIZED: Larger than expected
- UNDERSIZED: Smaller than expected
- INCORRECT_ASPECT_RATIO: Proportions wrong

---

## Module 6: Analysis & Report Generation

### 6.1 Per-Part Analysis
**Purpose:** Generate comprehensive report for each part

**Data Structure:**
```json
{
  "part_name": "M10_bolt_1",
  "node_id": 1000000,
  "stencil_value": 22,

  "presence": {
    "status": "PRESENT",
    "confidence": 0.92
  },

  "position_analysis": {
    "status": "SLIGHTLY_MISALIGNED",
    "cad_centroid": [245, 180],
    "real_centroid": [248, 182],
    "offset_x": 3,
    "offset_y": 2,
    "distance": 3.6,
    "angle": 33.7,
    "iou": 0.76,
    "acceptable": false
  },

  "dimension_analysis": {
    "status": "CORRECT_SIZE",
    "cad_dimensions": {
      "width": 45,
      "height": 120,
      "area": 5400
    },
    "real_dimensions": {
      "width": 46,
      "height": 121,
      "area": 5566
    },
    "comparisons": {
      "width_ratio": 1.02,
      "height_ratio": 1.01,
      "area_ratio": 1.03,
      "width_diff_percent": 2.2,
      "height_diff_percent": 0.8,
      "area_diff_percent": 3.1
    },
    "acceptable": true
  },

  "overall_status": "PASS_WITH_WARNINGS",
  "issues": ["Position slightly misaligned by 3.6 pixels"]
}
```

### 6.2 Overall Summary
**Purpose:** Aggregate statistics across all parts

**Metrics:**
```json
{
  "total_parts": 31,
  "present": 28,
  "absent": 3,

  "position_summary": {
    "correct_position": 20,
    "slightly_misaligned": 6,
    "misaligned": 2,
    "average_offset": 4.2,
    "max_offset": 12.5
  },

  "dimension_summary": {
    "correct_size": 24,
    "oversized": 2,
    "undersized": 2,
    "average_size_deviation": 2.8
  },

  "overall_pass_rate": 0.71,
  "quality_score": 0.85
}
```

### 6.3 Visualization Generation
**Purpose:** Create visual reports

**Visualizations:**

1. **Overlay Visualization**
   - CAD image with part outlines
   - Real image with detected parts
   - Alignment overlay showing deviations

2. **Heatmap Visualization**
   - Color-coded parts: Green (OK), Yellow (Warning), Red (Error)
   - Position error vectors (arrows showing displacement)

3. **Comparison Grid**
   - Side-by-side CAD vs Real for each part
   - Dimension annotations

**Implementation:**
```python
def create_visualization(cad_img, real_img, results):
    # Create figure with subplots
    fig, axes = plt.subplots(1, 3, figsize=(20, 8))

    # 1. CAD with annotations
    ax1 = axes[0]
    cad_annotated = draw_part_status(cad_img, results, 'cad')
    ax1.imshow(cad_annotated)
    ax1.set_title('CAD Model - Expected')

    # 2. Real with detections
    ax2 = axes[1]
    real_annotated = draw_part_status(real_img, results, 'real')
    ax2.imshow(real_annotated)
    ax2.set_title('Real Image - Detected')

    # 3. Overlay with error vectors
    ax3 = axes[2]
    overlay = draw_error_vectors(cad_img, results)
    ax3.imshow(overlay)
    ax3.set_title('Position Errors')

    return fig
```

### 6.4 Export Formats
**Purpose:** Support multiple output formats

**Formats:**
1. **JSON:** Machine-readable detailed report
2. **CSV:** Tabular data for spreadsheet analysis
3. **PDF:** Human-readable report with visualizations
4. **HTML:** Interactive web dashboard

---

## Configuration & Tuning Parameters

### Alignment Parameters
```python
ALIGNMENT_CONFIG = {
    'feature_detector': 'ORB',  # or 'SIFT', 'AKAZE'
    'max_features': 5000,
    'match_ratio': 0.75,
    'min_matches': 50,
    'ransac_threshold': 5.0
}
```

### Position Verification Parameters
```python
POSITION_CONFIG = {
    'distance_threshold_correct': 10,      # pixels
    'distance_threshold_warning': 20,      # pixels
    'iou_threshold_correct': 0.7,
    'iou_threshold_warning': 0.5
}
```

### Dimension Verification Parameters
```python
DIMENSION_CONFIG = {
    'tolerance_percent': 5,                # ±5%
    'scale_calibration_method': 'relative', # or 'absolute'
    'reference_part': 'box'                # Use largest part as reference
}
```

---

## Error Handling & Edge Cases

### 1. Alignment Failure
**Symptoms:** Too few feature matches, high reprojection error

**Handling:**
- Fall back to user-guided alignment
- Use global histogram matching
- Request better quality input images

### 2. Part Not Detected
**Symptoms:** No matching region found

**Handling:**
- Expand search radius
- Lower detection threshold
- Mark as MISSING in report

### 3. Occlusion
**Symptoms:** Part partially visible

**Handling:**
- Use visible portion for dimension estimation
- Mark as PARTIALLY_OCCLUDED
- Flag for manual inspection

### 4. Lighting Variations
**Symptoms:** Different illumination between CAD render and real image

**Handling:**
- Apply histogram equalization
- Use illumination-invariant features
- Normalize images before comparison

---

## Performance Optimization

### 1. Multi-threading
```python
from concurrent.futures import ThreadPoolExecutor

def process_parts_parallel(parts_list):
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = executor.map(verify_part, parts_list)
    return list(results)
```

### 2. GPU Acceleration
```python
# Use OpenCV with CUDA support
# cv2.cuda module for GPU-accelerated operations
```

### 3. Caching
- Cache feature descriptors
- Cache alignment transformations
- Reuse computations across similar parts

---

## Testing & Validation

### Unit Tests
- Test each module independently
- Validate metrics calculations
- Test edge cases

### Integration Tests
- End-to-end pipeline testing
- Performance benchmarks
- Accuracy validation on known datasets

### Acceptance Criteria
- Position accuracy: ±5 pixels
- Dimension accuracy: ±5%
- Processing time: < 30 seconds per sample
- False positive rate: < 5%

---

## Future Enhancements

1. **Machine Learning Integration**
   - Train custom object detection models
   - Anomaly detection for unusual patterns
   - Predictive quality assessment

2. **3D Analysis**
   - Support for depth sensors
   - 3D point cloud comparison
   - Volume calculations

3. **Real-time Processing**
   - Live camera feed analysis
   - Continuous monitoring
   - Alert system for defects

4. **Advanced Metrics**
   - Surface texture comparison
   - Color verification
   - Material property estimation

---

## Implementation Roadmap

### Phase 1: Core Functionality (Weeks 1-2)
- Image alignment module
- Basic position verification
- Simple dimension comparison

### Phase 2: Advanced Features (Weeks 3-4)
- Robust contour matching
- Comprehensive reporting
- Visualization enhancements

### Phase 3: Optimization (Week 5)
- Performance tuning
- Error handling
- User interface

### Phase 4: Testing & Deployment (Week 6)
- Comprehensive testing
- Documentation
- Deployment package

---

## Conclusion

This architecture provides a comprehensive framework for verifying part positions and dimensions in real images compared to CAD models. The modular design allows for:

- **Flexibility:** Easy to swap algorithms and approaches
- **Scalability:** Can process multiple parts efficiently
- **Extensibility:** Can add new verification metrics
- **Robustness:** Handles edge cases and errors gracefully

The system combines classical computer vision techniques (feature matching, contour analysis) with modern approaches (deep learning object detection) to achieve accurate and reliable verification.
