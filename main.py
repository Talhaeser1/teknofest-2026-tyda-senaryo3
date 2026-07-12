import argparse
import os
import sys
import time

import config
from utils.helpers import setup_logger
from modules.video_reader import VideoReader
from modules.motion_mask import MotionMasker
from modules.adaptive_sampler import AdaptiveSampler
from modules.vlm_service import VLMService
from modules.caption_cleaner import CaptionCleaner, Caption, parse_vlm_output
from modules.risk_engine import RiskEngine
from modules.llm_service import LLMService
from modules.output_formatter import OutputFormatter
from agent.tools import Tool, ToolRegistry
from agent.mock_actions import register_all
from agent.core import VideoAgent

logger = setup_logger("tva.main", config.LOG_LEVEL)

VIDEO_EXTENSIONS = (".mp4", ".avi", ".mov", ".mkv", ".wmv")

def _mmss(ts: float) -> str:
    return f"{int(ts) // 60:02d}:{int(ts) % 60:02d}"

def find_videos_in_folder(folder_path: str):
    videos = []
    for fname in sorted(os.listdir(folder_path)):
        if fname.lower().endswith(VIDEO_EXTENSIONS):
            videos.append(os.path.join(folder_path, fname))
    return videos

def run_pipeline(video_path: str) -> dict:
    t_start = time.time()
    logger.info("=" * 60)
    logger.info("Pipeline başlıyor: %s (backend: Ollama @ %s)",
                video_path, config.OLLAMA_HOST)
    logger.info("=" * 60)

    reader = VideoReader(video_path)

    sampler = AdaptiveSampler()
    keyframes = sampler.select_keyframes(reader)
    if not keyframes:
        reader.release()
        raise RuntimeError(f"Analiz edilecek kare bulunamadı: {video_path}")

    vlm = VLMService()
    vlm.load()
    masker = MotionMasker()
    captions = []
    vlm_calls = 0

    window_size = max(1, int(getattr(config, "VLM_WINDOW_SIZE", 1)))
    max_gap = float(getattr(config, "VLM_WINDOW_MAX_GAP", 4.0))
    pending = []   # (ts, islenmis_kare, hint, motion_ratio)
    last_context = ""   # bir onceki penceredeki olayin kisa ozeti (baglam aktarimi)

    def add_caption(ts: float, raw_text: str, motion_ratio: float):
        nonlocal last_context
        category, desc = parse_vlm_output(raw_text)
        if not desc:
            return
        captions.append(Caption(timestamp=ts, text=desc,
                                motion_ratio=motion_ratio, category=category))
        logger.info("[%s] [%s] %s", _mmss(ts), category or "-", desc[:80])
        last_context = f"{_mmss(ts)} [{category or 'BELIRSIZ'}] {desc[:100]}"

    def flush_window():
        nonlocal vlm_calls
        if not pending:
            return
        if len(pending) == 1:
            ts, fr, hint, mr = pending[0]
            text = vlm.describe_frame(fr, motion_hint=hint)
            vlm_calls += 1
            if text:
                add_caption(ts, text, mr)
        else:
            start_ts = pending[0][0]
            end_ts = pending[-1][0]
            frames = [p[1] for p in pending]
            hint = pending[-1][2]
            avg_mr = sum(p[3] for p in pending) / len(pending)
            text = vlm.describe_window(frames, start_ts, end_ts, motion_hint=hint,
                                       prior_context=last_context)
            vlm_calls += 1
            if text:
                add_caption(start_ts, text, avg_mr)
            else:
                # Multi-frame desteklenmiyor/hata -> kare kare geri dus
                logger.info("Pencere basarisiz, kare-kare moduna dusuluyor "
                            "(%d kare).", len(pending))
                for ts, fr, h, mr in pending:
                    t = vlm.describe_frame(fr, motion_hint=h)
                    vlm_calls += 1
                    if t:
                        add_caption(ts, t, mr)
        pending.clear()

    target_indices = [kf.frame_index for kf in keyframes]
    kf_by_index = {kf.frame_index: kf for kf in keyframes}

    for idx, ts, frame in reader.iter_target_frames(target_indices):
        kf = kf_by_index[idx]

        motion = masker.process(frame, annotate=True)

        is_forced = kf.frame_index % config.AKS_FORCED_INTERVAL == 0
        if not motion.has_motion and not is_forced:
            continue

        hint = masker.describe_regions(
            motion.regions, reader.info.width, reader.info.height
        )
        target = motion.annotated_frame if motion.annotated_frame is not None else frame

        if window_size <= 1:
            # Klasik tek-kare yolu
            text = vlm.describe_frame(target, motion_hint=hint)
            vlm_calls += 1
            if text:
                add_caption(ts, text, motion.motion_ratio)
        else:
            # Pencere modu: buyuk zaman boslugu pencereyi boler
            if pending and (ts - pending[-1][0] > max_gap):
                flush_window()
            pending.append((ts, vlm.preprocess(target), hint, motion.motion_ratio))
            if len(pending) >= window_size:
                flush_window()

    flush_window()
    reader.release()
    vlm.unload()

    # 4. Caption Cleaning [2] - tekrar/gürültü/çelişki temizliği
    cleaner = CaptionCleaner()
    clean_captions = cleaner.clean(captions)

    risk_engine = RiskEngine()
    assessment = risk_engine.assess(clean_captions)

    # 6. LLM [Ollama] - Türkçe özet + aksiyon önerileri
    llm = LLMService()
    llm.load()
    summary = llm.summarize(assessment.events, assessment.level)
    actions = llm.suggest_actions(assessment.events, assessment.level)
    llm.unload()

    # 7. JSON çıktı [şartname formatı]
    pipeline_seconds = time.time() - t_start
    stats = {
        "video_duration_sec": reader.info.duration_sec,
        "total_frames": reader.info.frame_count,
        "sampled_frames": len(keyframes),
        "vlm_calls": vlm_calls,
        "vlm_window_size": window_size,
        "pipeline_seconds": pipeline_seconds,
        "risk_explanation": assessment.explanation,
    }
    output = OutputFormatter.build(
        summary=summary,
        events=assessment.events,
        risk_level=assessment.level,
        actions=actions,
        stats=stats,
    )
    logger.info("Pipeline tamamlandı: %.1f sn | %d VLM çağrısı | risk: %s",
                pipeline_seconds, vlm_calls, assessment.level)
    return output

# AJAN KURULUMU
def build_agent() -> VideoAgent:
    registry = ToolRegistry()
    registry.register(Tool(
        name="video_analiz",
        description="Videoyu tam pipeline ile analiz eder "
                    "(AKS -> Hareket -> VLM -> Temizlik -> Risk -> LLM)",
        func=run_pipeline,
        kind="analiz",
    ))
    register_all(registry)                # mock aksiyon araclari
    llm = LLMService()                    # soru-cevap icin (Ollama uzak)
    return VideoAgent(registry, llm=llm)

# CLI
def main():
    parser = argparse.ArgumentParser(
        description="TEKNOFEST 2026 TYDA Senaryo 3 - Video Analiz Ajani (Ollama)"
    )
    parser.add_argument("video",
                        help="Analiz edilecek video dosyası VEYA video klasörü yolu")
    parser.add_argument("--output", default=None,
                        help="JSON çıktı yolu (sadece tek dosya modunda; "
                             "varsayılan: outputs/<video>_analiz.json)")
    parser.add_argument("--soru", default=None,
                        help="Analiz sonrası ajana sorulacak soru "
                             "(ör: --soru \"Risk seviyesi neydi?\")")
    parser.add_argument("--interaktif", action="store_true",
                        help="Analiz sonrası interaktif soru-cevap döngüsü başlat")
    args = parser.parse_args()

    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    if os.path.isdir(args.video):
        video_paths = find_videos_in_folder(args.video)
        if not video_paths:
            logger.error("Klasörde video dosyası bulunamadı: %s (uzantılar: %s)",
                         args.video, ", ".join(VIDEO_EXTENSIONS))
            sys.exit(1)
        if args.output:
            logger.warning("--output klasör modunda dikkate alınmaz, her video "
                           "için otomatik isimlendirilir.")
        logger.info("Klasörde %d video bulundu, sırayla işlenecek.", len(video_paths))
    elif os.path.isfile(args.video):
        video_paths = [args.video]
    else:
        logger.error("Video dosyası veya klasörü bulunamadı: %s", args.video)
        sys.exit(1)

    agent = build_agent()
    for vp in video_paths:
        if len(video_paths) == 1 and args.output:
            out_path = args.output
        else:
            out_path = os.path.join(
                config.OUTPUT_DIR,
                os.path.splitext(os.path.basename(vp))[0] + "_analiz.json",
            )
        output = agent.analyze(vp, user_query=args.soru or "")
        OutputFormatter.save(output, out_path)
        OutputFormatter.print_pretty(output)

    # Tek seferlik soru
    if args.soru:
        print(f"\n[SORU] {args.soru}")
        print(f"[AJAN] {agent.ask(args.soru)}")

    # Interaktif dongu
    if args.interaktif:
        print("\nİnteraktif mod başladı. Soru yaz; çıkmak için 'q'.")
        while True:
            try:
                q = input("Soru> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if q.lower() in ("q", "quit", "exit", "cik", "çık"):
                break
            if not q:
                continue
            print(f"[AJAN] {agent.ask(q)}")

if __name__ == "__main__":
    main()