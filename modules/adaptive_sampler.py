from dataclasses import dataclass
from typing import List
import numpy as np

import config
from utils.helpers import setup_logger
from modules.video_reader import VideoReader
from modules.motion_mask import MotionMasker

logger = setup_logger("tva.adaptive_sampler")

@dataclass
class SampledFrame:
    frame_index: int
    timestamp: float
    score: float          # relevance*w1 + coverage*w2
    motion_ratio: float

class AdaptiveSampler:

    def __init__(self):
        self.w_rel = config.AKS_RELEVANCE_WEIGHT
        self.w_cov = config.AKS_COVERAGE_WEIGHT

    def select_keyframes(self, reader: VideoReader) -> List[SampledFrame]:
        masker = MotionMasker()
        candidates: List[SampledFrame] = []

        # --- 1. Gecis: hareket profili cikar ---
        for idx, ts, frame in reader.iter_frames(stride=config.AKS_ANALYSIS_STRIDE):
            result = masker.process(frame, annotate=False)
            candidates.append(SampledFrame(
                frame_index=idx, timestamp=ts,
                score=0.0, motion_ratio=result.motion_ratio,
            ))

        if not candidates:
            logger.warning("Hiç kare bulunamadı!")
            return []

        n = len(candidates)
        max_motion = max(c.motion_ratio for c in candidates) or 1e-9

        # --- 2. Skorlama ---
        # relevance: normalize hareket skoru
        for c in candidates:
            c.score = self.w_rel * (c.motion_ratio / max_motion)

        # Hedef kare sayisi: harekete gore adaptif
        motion_frames = sum(1 for c in candidates if c.motion_ratio > config.MOTION_ALPHA)
        motion_fraction = motion_frames / n
        base_target = int(config.AKS_BASE_FRAMES +
                          motion_fraction * (config.AKS_MAX_FRAMES - config.AKS_BASE_FRAMES))

        video_duration = reader.info.duration_sec or 1.0
        if video_duration > config.AKS_REFERENCE_DURATION:
            duration_factor = (video_duration / config.AKS_REFERENCE_DURATION) ** 0.5
        else:
            duration_factor = 1.0
        scaled_target = int(base_target * duration_factor)

        target = max(config.AKS_MIN_FRAMES,
                    min(config.AKS_DURATION_SCALE_CAP, scaled_target, n))
        logger.info(
            "Hareketli kare oranı %.1f%% | video %.0f sn (olcek katsayisi x%.2f) "
            "-> temel hedef %d, olceklenmis hedef: %d",
            motion_fraction * 100, video_duration, duration_factor, base_target, target,
        )

        duration = reader.info.duration_sec or 1.0
        skeleton_budget = min(target // 2, n)
        skeleton_step = max(1, n // max(1, skeleton_budget))
        selected: List[SampledFrame] = candidates[::skeleton_step][:skeleton_budget]
        selected_ids = {s.frame_index for s in selected}
        remaining = [c for c in candidates if c.frame_index not in selected_ids]
        logger.info(
            "Iskelet kapsama: %d kare (adim=%d) tum sureye esit dagitildi -> "
            "kalan %d kare butcesi greedy/deterministik ile dolduruluyor",
            len(selected), skeleton_step, max(0, target - len(selected)),
        )

        if motion_fraction < config.AKS_STATIC_MOTION_THRESHOLD:
            # Iskelet zaten deterministik kapsama sagladigi icin, kalan
            # butceyi de SABIT ARALIKLI (deterministik) doldur.
            extra_budget = max(0, target - len(selected))
            if extra_budget and remaining:
                step2 = max(1, len(remaining) // extra_budget)
                selected.extend(remaining[::step2][:extra_budget])
            logger.info(
                "Video durgun (hareket oranı %.1f%% < eşik %.1f%%) -> "
                "kalan bütçe de deterministik sabit-aralıklı dolduruldu",
                motion_fraction * 100, config.AKS_STATIC_MOTION_THRESHOLD * 100,
            )
        else:
            while remaining and len(selected) < target:
                best, best_total = None, -1.0
                for c in remaining:
                    if selected:
                        nearest = min(abs(c.timestamp - s.timestamp) for s in selected)
                        coverage = min(1.0, nearest / (duration / target))
                    else:
                        coverage = 1.0
                    total = c.score + self.w_cov * coverage
                    if total > best_total:
                        best, best_total = c, total
                best.score = best_total
                selected.append(best)
                remaining.remove(best)

        # icin kalan bütçe varsa devreye girer.
        selected_indices = {s.frame_index for s in selected}
        for c in candidates:
            if c.frame_index % config.AKS_FORCED_INTERVAL == 0 and \
               c.frame_index not in selected_indices and \
               len(selected) < target:
                selected.append(c)
                selected_indices.add(c.frame_index)

        selected.sort(key=lambda s: s.timestamp)
        logger.info("Toplam %d keyframe seçildi (%d aday içinden)", len(selected), n)
        return selected