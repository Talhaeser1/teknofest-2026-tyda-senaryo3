import json
from typing import Dict, List

import config
from utils.helpers import setup_logger, get_gpu_name, get_gpu_memory_mb

logger = setup_logger("tva.output")

class OutputFormatter:

    @staticmethod
    def _event_dict(ev) -> Dict:
        text = ev.text
        occ = getattr(ev, "occurrences", 1)
        if occ > 1:
            text = f"{text} ({occ} tespit, {ev.time_range})"
        d = {"time": ev.time_mmss, "event": text}
        vlm_cat = getattr(ev, "vlm_category", "")
        if vlm_cat:
            d["type"] = vlm_cat
        return d

    @staticmethod
    def build(summary: str,
              events,
              risk_level: str,
              actions: List[str],
              stats: Dict) -> Dict:
        pipeline_sec = max(stats.get("pipeline_seconds", 1e-9), 1e-9)
        effective_fps = stats.get("total_frames", 0) / pipeline_sec

        # speedup: tum kareler VLM'e gitseydi vs kaskad yaklasim
        vlm_calls = max(stats.get("vlm_calls", 1), 1)
        speedup = stats.get("total_frames", 0) / vlm_calls

        output = {
            "summary": summary,
            "events": [OutputFormatter._event_dict(ev) for ev in events],
            "risk": risk_level,
            "actions": actions,
            "_metadata": {
                "gpu": get_gpu_name(),
                "gpu_memory_mb": round(get_gpu_memory_mb(), 1),
                "video_duration_sec": round(stats.get("video_duration_sec", 0), 1),
                "total_frames": stats.get("total_frames", 0),
                "sampled_keyframes": stats.get("sampled_frames", 0),
                "vlm_calls": stats.get("vlm_calls", 0),
                "vlm_window_size": stats.get("vlm_window_size", 1),
                "pipeline_seconds": round(pipeline_sec, 2),
                "effective_fps": round(effective_fps, 2),
                "speedup_vs_full_vlm": round(speedup, 2),
                "risk_explanation": stats.get("risk_explanation", []),
            },
        }
        return output

    @staticmethod
    def save(output: Dict, path: str):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        logger.info("Çıktı kaydedildi: %s", path)

    @staticmethod
    def print_pretty(output: Dict):
        C = {"kritik": "\033[91m", "yüksek": "\033[93m", "orta": "\033[96m",
             "düşük": "\033[92m", "normal": "\033[92m"}
        R = "\033[0m"
        risk = output.get("risk", "Normal")
        color = C.get(risk.lower(), "")
        m = output.get("_metadata", {})

        print("\n" + "=" * 56)
        print(f"  RİSK: {color}{risk}{R}")
        print("=" * 56)
        print(f"\n  ÖZET:\n  {output.get('summary', '-')}\n")

        print("  OLAYLAR:")
        for ev in output.get("events", []):
            tur = f" [{ev['type']}]" if ev.get("type") else ""
            print(f"    {ev['time']}{tur}  {ev['event']}")
        if not output.get("events"):
            print("    (kayda değer olay yok)")

        print("\n  AKSİYONLAR:")
        for a in output.get("actions", []):
            print(f"    → {a}")

        agent = output.get("_agent")
        if agent:
            print("\n  AJAN ARAÇ ÇAĞRILARI:")
            for call in agent.get("arac_cagrilari", []):
                isaret = "✓" if call.get("durum") == "basarili" else "✗"
                detay = call.get("sonuc", {}).get("mesaj") if call.get("durum") == "basarili" \
                    else call.get("hata", "")
                print(f"    {isaret} {call.get('arac')}: {detay}")

        print(f"\n  PERFORMANS: {m.get('vlm_calls', '?')} VLM çağrısı | "
              f"{m.get('effective_fps', '?')} fps | "
              f"{m.get('speedup_vs_full_vlm', '?')}x hızlanma | "
              f"{m.get('gpu', '?')}")
        print("=" * 56 + "\n")