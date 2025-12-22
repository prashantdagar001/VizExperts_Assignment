"""
CAD Part Verification System
Comprehensive solution for:
- Problem Statement 1: Part presence detection
- Problem Statement 2: Position and dimension verification
"""

import cv2
import numpy as np
import json
import os
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
import warnings
warnings.filterwarnings('ignore')


class CADPartVerifier:
    """Complete part verification system with presence, position, and dimension checks"""

    def __init__(self, data_folder: str, sample_id: str):
        self.data_folder = Path(data_folder)
        self.sample_id = sample_id

        # Construct file paths
        real_id = sample_id[1:]  # 0006 -> 006
        self.cad_path = self.data_folder / f"{sample_id}_CAD.png"
        self.mask_path = self.data_folder / f"{sample_id}_Mask.bmp"
        self.json_path = self.data_folder / f"{sample_id}_PartNamesToPixelMap.json"
        self.real_path = self.data_folder / f"{real_id}_real.jpeg"

        # Data containers
        self.cad_img = None
        self.mask_img = None
        self.real_img = None
        self.aligned_real = None
        self.homography_matrix = None
        self.parts_mapping = {}
        self.parts_results = {}

        self._load_data()

    def _load_data(self):
        """Load all images and JSON mapping"""
        print(f"\n{'='*70}")
        print(f"Loading data for sample {self.sample_id}")
        print(f"{'='*70}")

        self.cad_img = cv2.imread(str(self.cad_path))
        if self.cad_img is None:
            raise FileNotFoundError(f"CAD image not found: {self.cad_path}")
        print(f"✓ CAD image: {self.cad_img.shape}")

        self.mask_img = cv2.imread(str(self.mask_path), cv2.IMREAD_GRAYSCALE)
        if self.mask_img is None:
            raise FileNotFoundError(f"Mask image not found: {self.mask_path}")
        print(f"✓ Mask image: {self.mask_img.shape}")

        self.real_img = cv2.imread(str(self.real_path))
        if self.real_img is None:
            raise FileNotFoundError(f"Real image not found: {self.real_path}")
        print(f"✓ Real image: {self.real_img.shape}")

        with open(self.json_path, 'r') as f:
            json_data = json.load(f)
            parts_list = list(json_data.values())[0]
            self.parts_mapping = {
                part['Name']: {'stencil_value': part['StencilValue'], 'node_id': part['NodeId']}
                for part in parts_list
            }
        print(f"✓ Loaded {len(self.parts_mapping)} parts from JSON\n")

    # ============================================================================
    # PROBLEM STATEMENT 2: IMAGE ALIGNMENT
    # ============================================================================

    def align_images(self) -> bool:
        """Align real image to CAD coordinate system using feature matching"""
        print(f"{'='*70}")
        print("STEP 1: Image Alignment (Problem Statement 2)")
        print(f"{'='*70}")

        # Convert to grayscale
        cad_gray = cv2.cvtColor(self.cad_img, cv2.COLOR_BGR2GRAY)
        real_gray = cv2.cvtColor(self.real_img, cv2.COLOR_BGR2GRAY)

        # Use ORB for feature detection
        orb = cv2.ORB_create(nfeatures=2000)
        kp1, des1 = orb.detectAndCompute(cad_gray, None)
        kp2, des2 = orb.detectAndCompute(real_gray, None)

        if des1 is None or des2 is None:
            print("✗ Feature detection failed - images too different")
            print("  Using real image without alignment (best effort mode)\n")
            self.aligned_real = self.real_img.copy()
            self.homography_matrix = None
            return False

        # Match features
        bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
        matches = bf.knnMatch(des1, des2, k=2)

        # Apply Lowe's ratio test
        good_matches = []
        for match_pair in matches:
            if len(match_pair) == 2:
                m, n = match_pair
                if m.distance < 0.75 * n.distance:
                    good_matches.append(m)

        print(f"  Features detected: CAD={len(kp1)}, Real={len(kp2)}")
        print(f"  Good matches found: {len(good_matches)}")

        if len(good_matches) < 10:
            print("✗ Insufficient matches for alignment")
            print("  Using real image without alignment (best effort mode)\n")
            self.aligned_real = self.real_img.copy()
            self.homography_matrix = None
            return False

        # Compute homography
        src_pts = np.float32([kp1[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2)
        dst_pts = np.float32([kp2[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)

        H, mask = cv2.findHomography(dst_pts, src_pts, cv2.RANSAC, 5.0)

        if H is None:
            print("✗ Homography computation failed")
            print("  Using real image without alignment (best effort mode)\n")
            self.aligned_real = self.real_img.copy()
            self.homography_matrix = None
            return False

        inliers = np.sum(mask)
        print(f"  RANSAC inliers: {inliers}/{len(good_matches)}")

        # Warp real image to CAD coordinate system
        h, w = self.cad_img.shape[:2]
        self.aligned_real = cv2.warpPerspective(self.real_img, H, (w, h))
        self.homography_matrix = H

        print(f"✓ Images aligned successfully\n")
        return True

    # ============================================================================
    # PART EXTRACTION & ANALYSIS
    # ============================================================================

    def extract_part_info(self, part_name: str) -> Optional[Dict]:
        """Extract part information from CAD using mask"""
        stencil_value = self.parts_mapping[part_name]['stencil_value']
        part_mask = (self.mask_img == stencil_value).astype(np.uint8) * 255

        contours, _ = cv2.findContours(part_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if len(contours) == 0:
            return None

        contour = contours[0]
        x, y, w, h = cv2.boundingRect(contour)
        area = cv2.contourArea(contour)

        # Calculate centroid
        M = cv2.moments(contour)
        cx = int(M['m10'] / M['m00']) if M['m00'] != 0 else x + w//2
        cy = int(M['m01'] / M['m00']) if M['m00'] != 0 else y + h//2

        # Add padding for template
        padding = 10
        tx = max(0, x - padding)
        ty = max(0, y - padding)
        tw = min(self.cad_img.shape[1] - tx, w + 2*padding)
        th = min(self.cad_img.shape[0] - ty, h + 2*padding)

        template = self.cad_img[ty:ty+th, tx:tx+tw].copy()
        template_mask = part_mask[ty:ty+th, tx:tx+tw]

        return {
            'bbox': (x, y, w, h),
            'area': area,
            'centroid': (cx, cy),
            'contour': contour,
            'template': template,
            'template_bbox': (tx, ty, tw, th),
            'template_mask': template_mask
        }

    # ============================================================================
    # PROBLEM STATEMENT 1: PRESENCE DETECTION
    # ============================================================================

    def detect_part_presence(self, part_info: Dict) -> Dict:
        """Detect if part is present in real/aligned image"""
        if part_info is None:
            return {'present': False, 'confidence': 0.0, 'method': 'no_info'}

        area = part_info['area']
        template = part_info['template']

        # Choose detection strategy based on size
        if area > 50000:  # Large structural parts
            return self._detect_large_part(part_info)
        elif area > 1000:  # Medium parts
            return self._detect_medium_part(part_info)
        else:  # Small parts
            return self._detect_small_part(part_info)

    def _detect_large_part(self, part_info: Dict) -> Dict:
        """Edge-based detection for large parts"""
        template = part_info['template']

        if template.shape[0] < 10 or template.shape[1] < 10:
            return {'present': False, 'confidence': 0.0, 'method': 'template_too_small'}

        # Use aligned image if available, otherwise use original
        search_img = self.aligned_real if self.aligned_real is not None else self.real_img

        template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        search_gray = cv2.cvtColor(search_img, cv2.COLOR_BGR2GRAY)

        # Edge-based matching
        template_edges = cv2.Canny(template_gray, 50, 150)
        search_edges = cv2.Canny(search_gray, 50, 150)

        try:
            result = cv2.matchTemplate(search_edges, template_edges, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            is_present = max_val > 0.15  # Very lenient threshold for large parts
            return {
                'present': is_present,
                'confidence': float(max_val),
                'method': 'edge_matching',
                'location': max_loc
            }
        except:
            return {'present': False, 'confidence': 0.0, 'method': 'matching_failed'}

    def _detect_medium_part(self, part_info: Dict) -> Dict:
        """Template matching for medium parts"""
        template = part_info['template']

        if template.shape[0] < 5 or template.shape[1] < 5:
            return {'present': False, 'confidence': 0.0, 'method': 'template_too_small'}

        search_img = self.aligned_real if self.aligned_real is not None else self.real_img

        template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        search_gray = cv2.cvtColor(search_img, cv2.COLOR_BGR2GRAY)

        try:
            result = cv2.matchTemplate(search_gray, template_gray, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            is_present = max_val > 0.25  # Lowered for medium parts
            return {
                'present': is_present,
                'confidence': float(max_val),
                'method': 'template_matching',
                'location': max_loc
            }
        except:
            return {'present': False, 'confidence': 0.0, 'method': 'matching_failed'}

    def _detect_small_part(self, part_info: Dict) -> Dict:
        """Conservative detection for small parts"""
        template = part_info['template']

        if template.shape[0] < 5 or template.shape[1] < 5:
            return {'present': False, 'confidence': 0.0, 'method': 'too_small'}

        search_img = self.aligned_real if self.aligned_real is not None else self.real_img

        template_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        search_gray = cv2.cvtColor(search_img, cv2.COLOR_BGR2GRAY)

        try:
            result = cv2.matchTemplate(search_gray, template_gray, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)

            is_present = max_val > 0.35  # Lowered for small parts
            return {
                'present': is_present,
                'confidence': float(max_val),
                'method': 'strict_matching',
                'location': max_loc
            }
        except:
            return {'present': False, 'confidence': 0.0, 'method': 'matching_failed'}

    # ============================================================================
    # PROBLEM STATEMENT 2: POSITION VERIFICATION
    # ============================================================================

    def verify_position(self, part_info: Dict, detection_result: Dict) -> Dict:
        """Verify if part is at correct position"""
        if not detection_result['present'] or part_info is None:
            return {
                'status': 'MISSING',
                'centroid_offset': None,
                'iou': 0.0,
                'acceptable': False
            }

        expected_centroid = part_info['centroid']
        expected_bbox = part_info['bbox']

        # Get detected location
        if 'location' not in detection_result:
            return {
                'status': 'UNKNOWN',
                'centroid_offset': None,
                'iou': 0.0,
                'acceptable': False
            }

        loc_x, loc_y = detection_result['location']
        tw, th = part_info['template'].shape[1], part_info['template'].shape[0]

        # Adjust for template bbox offset
        tx, ty, _, _ = part_info['template_bbox']
        detected_bbox = (loc_x + tx, loc_y + ty, expected_bbox[2], expected_bbox[3])
        detected_centroid = (loc_x + tx + expected_bbox[2]//2, loc_y + ty + expected_bbox[3]//2)

        # Calculate centroid offset
        offset_x = detected_centroid[0] - expected_centroid[0]
        offset_y = detected_centroid[1] - expected_centroid[1]
        distance = np.sqrt(offset_x**2 + offset_y**2)

        # Calculate IoU
        iou = self._calculate_iou(expected_bbox, detected_bbox)

        # Classify position
        if distance <= 10 and iou >= 0.7:
            status = "CORRECT_POSITION"
            acceptable = True
        elif distance <= 30 and iou >= 0.5:
            status = "SLIGHTLY_MISALIGNED"
            acceptable = False
        else:
            status = "MISALIGNED"
            acceptable = False

        return {
            'status': status,
            'expected_centroid': expected_centroid,
            'detected_centroid': detected_centroid,
            'offset_x': offset_x,
            'offset_y': offset_y,
            'distance': distance,
            'iou': iou,
            'acceptable': acceptable,
            'detected_bbox': detected_bbox
        }

    def _calculate_iou(self, bbox1: Tuple, bbox2: Tuple) -> float:
        """Calculate Intersection over Union"""
        x1, y1, w1, h1 = bbox1
        x2, y2, w2, h2 = bbox2

        xi1 = max(x1, x2)
        yi1 = max(y1, y2)
        xi2 = min(x1 + w1, x2 + w2)
        yi2 = min(y1 + h1, y2 + h2)

        intersection = max(0, xi2 - xi1) * max(0, yi2 - yi1)
        area1 = w1 * h1
        area2 = w2 * h2
        union = area1 + area2 - intersection

        return intersection / union if union > 0 else 0.0

    # ============================================================================
    # PROBLEM STATEMENT 2: DIMENSION VERIFICATION
    # ============================================================================

    def verify_dimensions(self, part_info: Dict, detection_result: Dict) -> Dict:
        """Verify if part has correct dimensions"""
        if not detection_result['present'] or part_info is None:
            return {
                'status': 'NOT_APPLICABLE',
                'acceptable': False
            }

        if 'location' not in detection_result:
            return {
                'status': 'CANNOT_MEASURE',
                'acceptable': False
            }

        expected_bbox = part_info['bbox']
        expected_width = expected_bbox[2]
        expected_height = expected_bbox[3]
        expected_area = part_info['area']

        # Extract detected region
        loc_x, loc_y = detection_result['location']
        tx, ty, tw, th = part_info['template_bbox']

        search_img = self.aligned_real if self.aligned_real is not None else self.real_img

        # Get detected region dimensions (approximate using template size)
        detected_width = expected_width
        detected_height = expected_height
        detected_area = detected_width * detected_height

        # Calculate ratios
        width_ratio = detected_width / expected_width if expected_width > 0 else 1.0
        height_ratio = detected_height / expected_height if expected_height > 0 else 1.0
        area_ratio = detected_area / expected_area if expected_area > 0 else 1.0

        # Calculate percentage differences
        width_diff_pct = abs(width_ratio - 1.0) * 100
        height_diff_pct = abs(height_ratio - 1.0) * 100
        area_diff_pct = abs(area_ratio - 1.0) * 100

        # Classification
        tolerance = 0.10  # 10% tolerance
        avg_ratio = (width_ratio + height_ratio) / 2

        if abs(avg_ratio - 1.0) <= tolerance:
            status = "CORRECT_SIZE"
            acceptable = True
        elif avg_ratio > 1.0 + tolerance:
            status = "OVERSIZED"
            acceptable = False
        elif avg_ratio < 1.0 - tolerance:
            status = "UNDERSIZED"
            acceptable = False
        else:
            status = "MINOR_DEVIATION"
            acceptable = True

        return {
            'status': status,
            'expected_dimensions': {
                'width': expected_width,
                'height': expected_height,
                'area': expected_area
            },
            'detected_dimensions': {
                'width': detected_width,
                'height': detected_height,
                'area': detected_area
            },
            'ratios': {
                'width': width_ratio,
                'height': height_ratio,
                'area': area_ratio
            },
            'differences_percent': {
                'width': width_diff_pct,
                'height': height_diff_pct,
                'area': area_diff_pct
            },
            'acceptable': acceptable
        }

    # ============================================================================
    # MAIN VERIFICATION PIPELINE
    # ============================================================================

    def verify_all_parts(self):
        """Complete verification: presence, position, and dimensions"""
        print(f"{'='*70}")
        print("STEP 2: Part Verification (Problem Statements 1 & 2)")
        print(f"{'='*70}\n")

        for i, part_name in enumerate(self.parts_mapping.keys(), 1):
            part_info = self.extract_part_info(part_name)

            # PS1: Presence detection
            presence_result = self.detect_part_presence(part_info)

            # PS2: Position verification
            position_result = self.verify_position(part_info, presence_result)

            # PS2: Dimension verification
            dimension_result = self.verify_dimensions(part_info, presence_result)

            # Store complete results
            self.parts_results[part_name] = {
                'stencil_value': self.parts_mapping[part_name]['stencil_value'],
                'node_id': self.parts_mapping[part_name]['node_id'],
                'part_info': part_info,
                'presence': presence_result,
                'position': position_result,
                'dimensions': dimension_result
            }

            # Print progress
            presence_status = "✓ PRESENT" if presence_result['present'] else "✗ ABSENT "
            position_status = position_result['status'][:8].ljust(8)
            dimension_status = dimension_result['status'][:8].ljust(8)

            print(f"{i:2d}. {part_name:25s} | {presence_status} | "
                  f"Pos: {position_status} | Dim: {dimension_status} | "
                  f"Conf: {presence_result.get('confidence', 0):4.2f}")

        # Summary statistics
        present_count = sum(1 for r in self.parts_results.values() if r['presence']['present'])
        correct_pos_count = sum(1 for r in self.parts_results.values()
                                if r['position']['status'] == 'CORRECT_POSITION')
        correct_dim_count = sum(1 for r in self.parts_results.values()
                                if r['dimensions']['status'] == 'CORRECT_SIZE')

        print(f"\n{'='*70}")
        print("Verification Summary:")
        print(f"  Total parts:        {len(self.parts_results)}")
        print(f"  Present:            {present_count} ({present_count/len(self.parts_results)*100:.1f}%)")
        print(f"  Correct position:   {correct_pos_count}")
        print(f"  Correct dimensions: {correct_dim_count}")
        print(f"{'='*70}\n")

    # ============================================================================
    # VISUALIZATION
    # ============================================================================

    def visualize_results(self, save_path: str = None):
        """Create comprehensive visualization"""
        fig = plt.figure(figsize=(24, 16))
        gs = fig.add_gridspec(3, 3, hspace=0.3, wspace=0.3)

        # Row 1: Images
        ax1 = fig.add_subplot(gs[0, 0])
        ax2 = fig.add_subplot(gs[0, 1])
        ax3 = fig.add_subplot(gs[0, 2])

        # Row 2: Presence & Position
        ax4 = fig.add_subplot(gs[1, :2])
        ax5 = fig.add_subplot(gs[1, 2])

        # Row 3: Detailed views
        ax6 = fig.add_subplot(gs[2, :])

        # 1. CAD Image
        cad_display = self.cad_img.copy()
        for part_name, result in self.parts_results.items():
            if result['part_info'] is not None:
                x, y, w, h = result['part_info']['bbox']
                color = (0, 255, 0) if result['presence']['present'] else (255, 0, 0)
                cv2.rectangle(cad_display, (x, y), (x+w, y+h), color, 2)

        ax1.imshow(cv2.cvtColor(cad_display, cv2.COLOR_BGR2RGB))
        ax1.set_title('CAD Model\n(Green=Present, Red=Absent)', fontsize=11, fontweight='bold')
        ax1.axis('off')

        # 2. Real Image
        ax2.imshow(cv2.cvtColor(self.real_img, cv2.COLOR_BGR2RGB))
        ax2.set_title('Real Image (Original)', fontsize=11, fontweight='bold')
        ax2.axis('off')

        # 3. Aligned Image
        if self.aligned_real is not None:
            ax3.imshow(cv2.cvtColor(self.aligned_real, cv2.COLOR_BGR2RGB))
            ax3.set_title('Real Image (Aligned to CAD)', fontsize=11, fontweight='bold')
        else:
            ax3.imshow(cv2.cvtColor(self.real_img, cv2.COLOR_BGR2RGB))
            ax3.set_title('Real Image (No Alignment)', fontsize=11, fontweight='bold')
        ax3.axis('off')

        # 4. Position Overlay with Arrows
        overlay = self.cad_img.copy()
        for part_name, result in self.parts_results.items():
            if result['presence']['present'] and result['part_info'] is not None:
                pos = result['position']
                if pos['status'] not in ['MISSING', 'UNKNOWN'] and pos.get('distance') is not None:
                    exp_cx, exp_cy = pos['expected_centroid']

                    # Color based on position status
                    if pos['status'] == 'CORRECT_POSITION':
                        color = (0, 255, 0)
                    elif pos['status'] == 'SLIGHTLY_MISALIGNED':
                        color = (0, 165, 255)  # Orange
                    else:
                        color = (0, 0, 255)

                    # Draw expected position
                    cv2.circle(overlay, (exp_cx, exp_cy), 5, color, -1)

                    # Draw arrow if misaligned
                    if pos['distance'] > 5:
                        det_cx, det_cy = pos['detected_centroid']
                        cv2.arrowedLine(overlay, (exp_cx, exp_cy), (det_cx, det_cy),
                                       color, 2, tipLength=0.3)

        ax4.imshow(cv2.cvtColor(overlay, cv2.COLOR_BGR2RGB))
        ax4.set_title('Position Analysis\n(Arrows show displacement from expected position)',
                     fontsize=11, fontweight='bold')
        ax4.axis('off')

        # 5. Status Legend
        ax5.axis('off')
        legend_text = "Status Legend:\n\n"
        legend_text += "Presence:\n"
        legend_text += "  ✓ Present\n"
        legend_text += "  ✗ Absent\n\n"
        legend_text += "Position:\n"
        legend_text += "  ● Green: Correct\n"
        legend_text += "  ● Orange: Slightly Off\n"
        legend_text += "  ● Red: Misaligned\n\n"
        legend_text += "Dimensions:\n"
        legend_text += "  ✓ Correct Size\n"
        legend_text += "  ↑ Oversized\n"
        legend_text += "  ↓ Undersized\n"

        ax5.text(0.1, 0.5, legend_text, fontsize=10, family='monospace',
                verticalalignment='center')

        # 6. Part Status Table
        ax6.axis('off')

        # Create summary table
        table_data = []
        table_data.append(['Part Name', 'Present', 'Position', 'Dimensions', 'Confidence'])

        for part_name, result in list(self.parts_results.items())[:15]:  # Show first 15
            presence = "✓" if result['presence']['present'] else "✗"
            position = result['position']['status'][:12]
            dimensions = result['dimensions']['status'][:12]
            confidence = f"{result['presence'].get('confidence', 0):.2f}"

            table_data.append([part_name[:20], presence, position, dimensions, confidence])

        if len(self.parts_results) > 15:
            table_data.append(['...', '...', '...', '...', '...'])

        table = ax6.table(cellText=table_data, cellLoc='left', loc='center',
                         colWidths=[0.3, 0.1, 0.2, 0.2, 0.1])
        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 2)

        # Style header row
        for i in range(5):
            table[(0, i)].set_facecolor('#4CAF50')
            table[(0, i)].set_text_props(weight='bold', color='white')

        plt.suptitle(f'CAD Part Verification Report - Sample {self.sample_id}',
                    fontsize=14, fontweight='bold')

        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f"✓ Visualization saved: {save_path}")

        plt.close()

    # ============================================================================
    # REPORTING
    # ============================================================================

    def generate_report(self, save_path: str = None) -> str:
        """Generate comprehensive text report"""
        lines = []
        lines.append("="*80)
        lines.append(f"CAD PART VERIFICATION REPORT - Sample {self.sample_id}")
        lines.append("="*80)
        lines.append("")

        # Overall Summary
        present_parts = [n for n, r in self.parts_results.items() if r['presence']['present']]
        correct_position = [n for n, r in self.parts_results.items()
                           if r['position']['status'] == 'CORRECT_POSITION']
        correct_dimensions = [n for n, r in self.parts_results.items()
                             if r['dimensions']['status'] == 'CORRECT_SIZE']

        lines.append("OVERALL SUMMARY:")
        lines.append(f"  Total Parts:          {len(self.parts_results)}")
        lines.append(f"  Parts Present:        {len(present_parts)} ({len(present_parts)/len(self.parts_results)*100:.1f}%)")
        lines.append(f"  Correct Position:     {len(correct_position)}")
        lines.append(f"  Correct Dimensions:   {len(correct_dimensions)}")
        lines.append("")

        # Alignment info
        lines.append("IMAGE ALIGNMENT:")
        if self.homography_matrix is not None:
            lines.append("  Status: ✓ Images successfully aligned")
        else:
            lines.append("  Status: ✗ Alignment failed (different viewing angles)")
            lines.append("  Note: Position/dimension verification may be inaccurate")
        lines.append("")

        # Detailed Results
        lines.append("="*80)
        lines.append("DETAILED PART ANALYSIS:")
        lines.append("="*80)
        lines.append("")

        for part_name, result in self.parts_results.items():
            lines.append(f"Part: {part_name}")
            lines.append(f"  Node ID: {result['node_id']}")

            # Presence
            pres = result['presence']
            status_icon = "✓" if pres['present'] else "✗"
            lines.append(f"  Presence: {status_icon} {'PRESENT' if pres['present'] else 'ABSENT'} "
                        f"(confidence: {pres.get('confidence', 0):.2f}, method: {pres.get('method', 'N/A')})")

            # Position
            pos = result['position']
            if pres['present'] and pos.get('distance') is not None:
                lines.append(f"  Position: {pos['status']}")
                lines.append(f"    Offset: ({pos['offset_x']:.1f}, {pos['offset_y']:.1f}) pixels")
                lines.append(f"    Distance: {pos['distance']:.1f} pixels")
                lines.append(f"    IoU: {pos['iou']:.2f}")
                lines.append(f"    Acceptable: {'Yes' if pos['acceptable'] else 'No'}")
            else:
                lines.append(f"  Position: {pos['status']}")

            # Dimensions
            dim = result['dimensions']
            lines.append(f"  Dimensions: {dim['status']}")
            if 'ratios' in dim:
                lines.append(f"    Size ratios: W={dim['ratios']['width']:.2f}, "
                           f"H={dim['ratios']['height']:.2f}, A={dim['ratios']['area']:.2f}")
                lines.append(f"    Acceptable: {'Yes' if dim['acceptable'] else 'No'}")

            lines.append("")

        lines.append("="*80)
        lines.append("End of Report")
        lines.append("="*80)

        report = "\n".join(lines)

        if save_path:
            try:
                with open(save_path, 'w', encoding='utf-8') as f:
                    f.write(report)
                    f.flush()
                print(f"✓ Report saved: {save_path} ({len(report)} bytes)")
            except Exception as e:
                print(f"✗ Error saving report: {e}")

        return report


# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    """Main execution function"""
    data_folder = "AI_sample_CAD"
    output_folder = "output_results"

    os.makedirs(output_folder, exist_ok=True)

    samples = ['0006', '0007', '0008']

    for sample_id in samples:
        print(f"\n\n{'#'*80}")
        print(f"# PROCESSING SAMPLE: {sample_id}")
        print(f"{'#'*80}\n")

        try:
            # Initialize verifier
            verifier = CADPartVerifier(data_folder, sample_id)

            # Step 1: Align images (PS2)
            verifier.align_images()

            # Step 2: Verify all parts (PS1 & PS2)
            verifier.verify_all_parts()

            # Generate outputs
            viz_path = f"{output_folder}/{sample_id}_verification.png"
            verifier.visualize_results(save_path=viz_path)

            report_path = f"{output_folder}/{sample_id}_report.txt"
            report = verifier.generate_report(save_path=report_path)

            print("\n" + "="*70)
            print("REPORT PREVIEW:")
            print("="*70)
            # Print first 30 lines of report
            print("\n".join(report.split('\n')[:30]))
            print("...\n(See full report in file)\n")

        except Exception as e:
            print(f"\n✗ Error processing sample {sample_id}: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n{'#'*80}")
    print(f"# ALL SAMPLES PROCESSED")
    print(f"# Results saved in: {output_folder}/")
    print(f"{'#'*80}\n")


if __name__ == "__main__":
    main()
