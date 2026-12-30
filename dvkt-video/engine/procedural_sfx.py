#!/usr/bin/env python3
import argparse
import shutil
import subprocess
from pathlib import Path

RECIPES = {
    # --- 12 common folklore / historical SFX ---
    "wind_forest": ["-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.16:duration={dur}", "-af", "bandpass=f=420:width_type=h:w=280,afade=t=in:st=0:d=0.6"],
    "war_drum": ["-f", "lavfi", "-i", "sine=frequency=68:duration=0.95", "-af", "afade=t=out:st=0.05:d=0.85,volume=0.85"],
    "soft_thud": ["-f", "lavfi", "-i", "sine=frequency=110:duration=0.22", "-af", "afade=t=out:st=0.02:d=0.19,volume=0.65"],
    "whoosh_soft": ["-f", "lavfi", "-i", "anoisesrc=color=white:amplitude=0.20:duration=0.5", "-af", "bandpass=f=900:width_type=h:w=700,afade=t=in:st=0:d=0.15,afade=t=out:st=0.2:d=0.3"],
    "low_pulse": ["-f", "lavfi", "-i", "sine=frequency=58:duration={dur}", "-af", "tremolo=f=1.6:d=0.8,volume=0.24"],
    "woodblock": ["-f", "lavfi", "-i", "sine=frequency=760:duration=0.11", "-af", "afade=t=out:st=0.01:d=0.1,volume=0.55"],
    "bronze_bell": ["-f", "lavfi", "-i", "sine=frequency=528:duration=1.8", "-af", "afade=t=out:st=0.04:d=1.7,volume=0.45"],
    "page_turn": ["-f", "lavfi", "-i", "anoisesrc=color=white:amplitude=0.16:duration=0.35", "-af", "highpass=f=1400,lowpass=f=4200,afade=t=in:st=0:d=0.05,afade=t=out:st=0.12:d=0.22"],
    "thunder_distant": ["-f", "lavfi", "-i", "anoisesrc=color=brown:amplitude=0.35:duration=2.4", "-af", "lowpass=f=180,afade=t=in:st=0:d=0.2,afade=t=out:st=0.6:d=1.8"],
    "rain_light": ["-f", "lavfi", "-i", "anoisesrc=color=white:amplitude=0.09:duration={dur}", "-af", "highpass=f=900,lowpass=f=3600,afade=t=in:st=0:d=0.8"],
    "sword_clink": ["-f", "lavfi", "-i", "sine=frequency=1880:duration=0.28", "-af", "afade=t=out:st=0.01:d=0.26,volume=0.35"],
    "fire_crackle": ["-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.12:duration={dur}", "-af", "bandpass=f=1600:width_type=h:w=1200,tremolo=f=6.5:d=0.9"],
    # --- 4 BGM mood ambient fallbacks (used only when CC0 files are not placed yet) ---
    "bgm_hanh_quan_tram": ["-f", "lavfi", "-i", "sine=frequency=62:duration={dur}", "-af", "tremolo=f=1.2:d=0.75,lowpass=f=220,volume=0.22"],
    "bgm_bi_an": ["-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.11:duration={dur}", "-af", "bandpass=f=260:width_type=h:w=160,tremolo=f=0.25:d=0.5"],
    "bgm_tram_lang": ["-f", "lavfi", "-i", "sine=frequency=196:duration={dur}", "-af", "lowpass=f=360,tremolo=f=0.18:d=0.4,volume=0.14"],
    "bgm_cao_trao": ["-f", "lavfi", "-i", "sine=frequency=82:duration={dur}", "-af", "tremolo=f=3.2:d=0.85,lowpass=f=320,volume=0.28"],
    # --- placeholder ---
    "beep_placeholder": ["-f", "lavfi", "-i", "sine=frequency=440:duration=0.12", "-af", "afade=t=out:st=0.02:d=0.1,volume=0.25"],
}


def generate(recipe: str, out_path: Path, duration: float = 2.0):
    if recipe not in RECIPES:
        raise ValueError(f"Unknown recipe: {recipe}. Available: {list(RECIPES)}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg not found in PATH")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    args = [a.format(dur=duration) for a in RECIPES[recipe]]
    cmd = [ffmpeg, "-y", *args, str(out_path)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_path


def main():
    ap = argparse.ArgumentParser(description="Generate procedural fallback SFX/BGM using FFmpeg lavfi")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--recipe", help="Recipe name")
    ap.add_argument("--duration", type=float, default=2.0)
    ap.add_argument("--out", help="Output .wav path")
    args = ap.parse_args()

    if args.list or not args.recipe:
        print("Available procedural audio recipes:")
        for k in RECIPES:
            print(f"  - {k}")
        return
    if not args.out:
        ap.error("--out is required when --recipe is given")
    p = generate(args.recipe, Path(args.out), args.duration)
    print(f"[OK] Generated '{args.recipe}' -> {p}")


if __name__ == "__main__":
    main()
