from dataclasses import dataclass
from typing import Iterator, Tuple
import cv2
import numpy as np

from utils.helpers import setup_logger

logger = setup_logger("tva.video_reader")

@dataclass
class VideoInfo:
    path: str
    fps: float
    frame_count: int
    duration_sec: float
    width: int
    height: int

class VideoReader:

    def __init__(self, video_path: str):
        self.cap = cv2.VideoCapture(video_path)
        if not self.cap.isOpened():
            raise FileNotFoundError(f"Video açılamadı: {video_path}")

        fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        frame_count = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.info = VideoInfo(
            path=video_path,
            fps=fps,
            frame_count=frame_count,
            duration_sec=frame_count / fps if fps > 0 else 0,
            width=int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            height=int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )
        logger.info(
            "Video yüklendi: %s | %.1f fps | %d kare | %.1f sn | %dx%d",
            video_path, self.info.fps, self.info.frame_count,
            self.info.duration_sec, self.info.width, self.info.height,
        )

    def iter_frames(self, stride: int = 1) -> Iterator[Tuple[int, float, np.ndarray]]:
        idx = 0
        while True:
            ret, frame = self.cap.read()
            if not ret:
                break
            if idx % stride == 0:
                timestamp = idx / self.info.fps
                yield idx, timestamp, frame
            idx += 1

    def read_frame_at(self, frame_index: int) -> Tuple[float, np.ndarray]:
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        ret, frame = self.cap.read()
        if not ret:
            raise ValueError(f"Kare okunamadı: {frame_index}")
        return frame_index / self.info.fps, frame

    def iter_target_frames(self, target_indices) -> Iterator[Tuple[int, float, np.ndarray]]:
        if not target_indices:
            return
        targets = sorted(set(target_indices))
        ti = 0
        cap2 = cv2.VideoCapture(self.info.path)
        if not cap2.isOpened():
            logger.warning("Sirali okuma icin video yeniden acilamadi: %s", self.info.path)
            return
        try:
            idx = 0
            while ti < len(targets):
                ret, frame = cap2.read()
                if not ret:
                    logger.warning(
                        "Video beklenenden erken bitti; %d hedef kareden %d tanesi "
                        "okunamadi (ör. eksik: %s)",
                        len(targets), len(targets) - ti, targets[ti:ti + 3],
                    )
                    break
                if idx == targets[ti]:
                    yield idx, idx / self.info.fps, frame
                    ti += 1
                idx += 1
        finally:
            cap2.release()

    def release(self):
        self.cap.release()