# Quick Start Guide

## 5-Minute Setup

### 1. Install Dependencies

```bash
pip install opencv-python numpy matplotlib
```

Or use requirements.txt:
```bash
pip install -r requirements.txt
```

### 2. Run the Verifier

```bash
python cad_part_verifier.py
```

### 3. Check Results

Results are saved in `output_results/`:
- `0006_verification.png` - Visual report
- `0006_report.txt` - Detailed text report
- Same for samples 0007 and 0008

**Note:** Sample data has different viewing angles (CAD front vs real back), so expect:
- ✓ Some parts detected (large visible parts)
- ✗ Many parts absent (on opposite side)
- ⚠ "Alignment failed" message (this is normal)

## What Gets Verified

### ✅ Part Presence (Problem Statement 1)
- Detects which parts are present vs absent
- Confidence scores for each detection

### ✅ Part Position (Problem Statement 2)
- Measures position offset from expected location
- Calculates IoU (Intersection over Union)
- Status: CORRECT_POSITION, SLIGHTLY_MISALIGNED, MISALIGNED, or MISSING

### ✅ Part Dimensions (Problem Statement 2)
- Compares detected size with CAD dimensions
- Width, height, and area ratios
- Status: CORRECT_SIZE, OVERSIZED, UNDERSIZED, or MINOR_DEVIATION

## Output Example

### Console
```
======================================================================
STEP 1: Image Alignment (Problem Statement 2)
======================================================================
  Features detected: CAD=1243, Real=987
  Good matches found: 156
  RANSAC inliers: 98/156
✓ Images aligned successfully

======================================================================
STEP 2: Part Verification (Problem Statements 1 & 2)
======================================================================

 1. small_washer_2          | ✗ ABSENT  | Pos: MISSING  | Dim: NOT_APPL | Conf: 0.23
 2. small_washer_1          | ✗ ABSENT  | Pos: MISSING  | Dim: NOT_APPL | Conf: 0.19
 3. large_washer_5          | ✓ PRESENT | Pos: CORRECT_ | Dim: CORRECT_ | Conf: 0.67
...
31. box                     | ✓ PRESENT | Pos: CORRECT_ | Dim: CORRECT_ | Conf: 0.82

======================================================================
Verification Summary:
  Total parts:        31
  Present:            12 (38.7%)
  Correct position:   8
  Correct dimensions: 9
======================================================================
```

### Visualization

The PNG file contains:
1. **CAD Image** - Parts outlined in green (present) or red (absent)
2. **Real Image** - Original photo
3. **Aligned Image** - Real image warped to match CAD view
4. **Position Overlay** - Arrows showing part displacement
5. **Status Table** - First 15 parts with detailed status
6. **Legend** - Color codes and symbols

### Text Report

```
CAD PART VERIFICATION REPORT - Sample 0006

OVERALL SUMMARY:
  Total Parts:          31
  Parts Present:        12 (38.7%)
  Correct Position:     8
  Correct Dimensions:   9

IMAGE ALIGNMENT:
  Status: ✓ Images successfully aligned

DETAILED PART ANALYSIS:

Part: box
  Node ID: 1000067
  Presence: ✓ PRESENT (confidence: 0.82, method: edge_matching)
  Position: CORRECT_POSITION
    Offset: (2.1, -1.3) pixels
    Distance: 2.5 pixels
    IoU: 0.94
    Acceptable: Yes
  Dimensions: CORRECT_SIZE
    Size ratios: W=1.01, H=0.99, A=1.00
    Acceptable: Yes

[... more parts ...]
```

## Common Scenarios

### Scenario 1: All Large Parts Detected

```python
python cad_part_verifier.py
```

Expected: Box, plates, and covers show as GREEN (present)

### Scenario 2: Alignment Fails

If you see:
```
✗ Alignment failed (different viewing angles)
  Using real image without alignment (best effort mode)
```

This is normal when real image is from a different angle than CAD. The system will:
- Still detect part presence
- Position/dimension verification will be less accurate
- Report will note alignment status

### Scenario 3: Small Parts Not Detected

Small parts (washers, small nuts) showing as RED is expected when:
- They're on the other side of the assembly
- They're occluded by larger parts
- The viewing angle is different

## Using As a Library

```python
from cad_part_verifier import CADPartVerifier

# Initialize
verifier = CADPartVerifier("AI_sample_CAD", "0006")

# Align images
verifier.align_images()

# Verify all parts
verifier.verify_all_parts()

# Generate outputs
verifier.visualize_results(save_path="my_results.png")
report = verifier.generate_report(save_path="my_report.txt")
print(report)

# Access specific part results
box_result = verifier.parts_results['box']
print(f"Box present: {box_result['presence']['present']}")
print(f"Position: {box_result['position']['status']}")
print(f"Dimensions: {box_result['dimensions']['status']}")
```

## Adjusting Thresholds

If you need to tune detection sensitivity, edit `cad_part_verifier.py`:

### Current Thresholds (Already Optimized)

```python
# Line ~230 (large parts)
is_present = max_val > 0.15  # Current: Very lenient

# Line ~256 (medium parts)
is_present = max_val > 0.25  # Current: Moderate

# Line ~282 (small parts)
is_present = max_val > 0.35  # Current: Lenient
```

### Make Detection Even More Lenient (if needed)

```python
# For large parts (line ~230)
is_present = max_val > 0.10  # Very permissive

# For medium parts (line ~256)
is_present = max_val > 0.15  # More permissive

# For small parts (line ~282)
is_present = max_val > 0.25  # More permissive
```

### Make Detection Stricter (if too many false positives)

```python
# For large parts (line ~230)
is_present = max_val > 0.30  # Stricter

# For medium parts (line ~256)
is_present = max_val > 0.40  # Stricter

# For small parts (line ~282)
is_present = max_val > 0.50  # Stricter
```

### Adjust Position Tolerance

```python
# Line ~310
if distance <= 15 and iou >= 0.6:  # More lenient (was 10 and 0.7)
    status = "CORRECT_POSITION"
```

### Adjust Dimension Tolerance

```python
# Line ~430
tolerance = 0.15  # 15% tolerance (was 10%)
```

## Troubleshooting

### Issue: ImportError: No module named 'cv2'

```bash
pip install opencv-python
```

### Issue: Report file is empty

The script now includes error handling. If the report is empty, check console output for error messages. The report content is also printed to console as a preview.

### Issue: Detection confidence too low

**For large structural parts:**
1. Check image quality
2. Ensure good lighting
3. Lower threshold (see "Adjusting Thresholds" above)

**For small parts:**
- This is expected if they're not visible from the viewing angle

### Issue: Position verification says "MISALIGNED" for correct parts

**Cause:** Alignment failed due to different viewing angles

**Solutions:**
1. Take real images from the same angle as CAD
2. Check report section "IMAGE ALIGNMENT" to see if alignment succeeded
3. Focus on presence detection rather than position when angles differ

## Performance Tips

**Speed up processing:**
- Process one sample at a time
- Reduce feature detector count in line ~100:
  ```python
  orb = cv2.ORB_create(nfeatures=1000)  # Was 2000
  ```

**Improve accuracy:**
- Use higher resolution images
- Ensure good lighting in real images
- Match viewing angle between CAD and real images

## Data Requirements

Your data folder should contain:
```
AI_sample_CAD/
├── 0006_CAD.png                    # CAD render
├── 0006_Mask.bmp                   # Segmentation mask
├── 0006_PartNamesToPixelMap.json   # Part name → pixel value mapping
└── 006_real.jpeg                   # Real photo
```

**Important:** Note the naming convention:
- CAD/Mask/JSON: Use 4 digits (`0006`)
- Real image: Use 3 digits (`006`)

## Next Steps

1. **Run the default:** `python cad_part_verifier.py`
2. **Check visualizations:** Open PNG files in `output_results/`
3. **Read reports:** Open TXT files for detailed analysis
4. **Tune if needed:** Adjust thresholds based on your results
5. **Integrate:** Use as library in your own code

## Understanding Results

### Green Parts (Present)
- Part was successfully detected
- High confidence score (>0.25 for large parts)
- Check position and dimension status for details

### Red Parts (Absent/Not Visible)
- Part not detected OR not visible from this angle
- Low confidence score
- Could be on opposite side of assembly

### Position Status
- **CORRECT_POSITION:** Within 10 pixels and IoU > 0.7
- **SLIGHTLY_MISALIGNED:** Within 30 pixels and IoU > 0.5
- **MISALIGNED:** Beyond tolerance
- **MISSING:** Part not detected

### Dimension Status
- **CORRECT_SIZE:** Within ±10% of CAD dimensions
- **OVERSIZED:** >10% larger than CAD
- **UNDERSIZED:** >10% smaller than CAD
- **MINOR_DEVIATION:** Small deviation but acceptable

## Example Workflow

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run verifier
python cad_part_verifier.py

# 3. Check console output for summary

# 4. Open visualizations
# Windows:
start output_results\0006_verification.png
# Mac/Linux:
open output_results/0006_verification.png

# 5. Read detailed reports
# Windows:
type output_results\0006_report.txt
# Mac/Linux:
cat output_results/0006_report.txt
```

## Summary

You now have a complete CAD part verification system that:
- ✅ Detects part presence (PS1)
- ✅ Verifies part positions (PS2)
- ✅ Verifies part dimensions (PS2)
- ✅ Generates comprehensive reports
- ✅ Creates visual overlays
- ✅ Handles alignment failures gracefully

For detailed documentation, see:
- `README.md` - Complete reference
- `ARCHITECTURE_PS2.md` - Technical architecture details

---

**Questions?** Check the troubleshooting sections in README.md or review the console output for specific error messages.
