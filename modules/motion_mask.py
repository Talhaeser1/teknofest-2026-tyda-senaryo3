from dataclasses import dataclass, field
from typing import List, Tuple, Optional
import cv2
import numpy as np

import config
from utils.helpers import setup_logger

logger = setup_logger("tva.motion_mask")

@dataclass
class MotionResult:
    has_motion: bool
    motion_ratio: float                      # hareketli piksel orani (0-1)
    regions: List[Tuple[int, int, int, int]] = field(default_factory=list)  # (x, y, w, h)
    annotated_frame: Optional[np.ndarray] = None

class MotionMasker:

    def __init__(self):
        self.prev_gray: Optional[np.ndarray] = None
        self.epsilon = config.MOTION_EPSILON
        self.alpha = config.MOTION_ALPHA
        self.min_area = config.MOTION_MIN_AREA

    def reset(self):
        self.prev_gray = None

    def process(self, frame_bgr: np.ndarray, annotate: bool = True) -> MotionResult:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, config.MOTION_BLUR_KERNEL, 0)

        if self.prev_gray is None:
            self.prev_gray = gray
            # Ilk kare: karsilastirma yok, hareket varsayma
            return MotionResult(has_motion=False, motion_ratio=0.0,
                                annotated_frame=frame_bgr if annotate else None)

        # Normalize temporal difference (0-1 araligi) - Cerberus [1]
        diff = cv2.absdiff(gray, self.prev_gray).astype(np.float32) / 255.0
        self.prev_gray = gray

        motion_pixels = diff > self.epsilon
        motion_ratio = float(np.mean(motion_pixels))
        has_motion = motion_ratio > self.alpha

        regions: List[Tuple[int, int, int, int]] = []
        annotated = frame_bgr

        if has_motion:
            # Kontur cikarimi icin binary maske
            mask = (motion_pixels.astype(np.uint8)) * 255
            mask = cv2.dilate(mask, np.ones((7, 7), np.uint8), iterations=2)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            if annotate:
                annotated = frame_bgr.copy()

            for c in contours:
                if cv2.contourArea(c) < self.min_area:
                    continue
                x, y, w, h = cv2.boundingRect(c)
                regions.append((x, y, w, h))
                if annotate:
                    cv2.rectangle(annotated, (x, y), (x + w, y + h),
                                  config.MOTION_BOX_COLOR, config.MOTION_BOX_THICKNESS)

        return MotionResult(
            has_motion=has_motion,
            motion_ratio=motion_ratio,
            regions=regions,
            annotated_frame=annotated if annotate else None,
        )

    @staticmethod
    def describe_regions(regions: List[Tuple[int, int, int, int]],
                         frame_w: int, frame_h: int) -> str:
        if not regions:
            return ""
        parts = []
        for (x, y, w, h) in regions[:3]:  # en fazla 3 bolge tarifle
            cx, cy = x + w / 2, y + h / 2
            yatay = "sol" if cx < frame_w / 3 else ("sağ" if cx > 2 * frame_w / 3 else "orta")
            dikey = "üst" if cy < frame_h / 3 else ("alt" if cy > 2 * frame_h / 3 else "orta")
            parts.append(f"{dikey}-{yatay} bölge")
        return ("Kırmızı işaretli bölge(ler): " + ", ".join(parts) +
                ". O bölgedeki olaya odaklan; cevabında işaretin kendisinden söz etme.")