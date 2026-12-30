#!/usr/bin/env python3
import argparse
import shutil
import subprocess
from pathlib import Path

RECIPES = {
    "wind_forest": ["-f", "lavfi", "-i", "anoisesrc=color=pink:amplitude=0.18:duration={dur}", "-af", "bandpass=f=450:width_type=h:w=300,afade=t=in:st=0:d=0.6"],
    "war_drum": ["-f", "lavfi", "-i", "sine=frequency=72:duration=0.9", "-af", "afade=t=out:st=0.05:d=0.8,volume=0.8"],
    "soft_thud": ["-f", "lavfi", "-i", "sine=frequency=110:duration=0.22", "-af", "afade=t=out:st=0.02:d=0.19,volume=0.65"],
    "whoosh_soft": ["-f", "lavfi", "-i", "anoisesrc=color=white:amplitude=0.22:duration=0.5", "-af", "bandpass=f=900:width_type=h:w=700,afade=t=in:st=0:d=0.15,afade=t=out:st=0.2:d=0.3"],
    "low_pulse": ["-f", "lavfi", "-i", "sine=frequency=58:duration={dur}", "-af", "tremolo=f=1.6:d=0.8,volume=0.25"],
    "beep_placeholder": ["-f", "lavfi", "-i", "sine=frequency=440:duration=0.12", "-af", "afade=t=out:st=0.02:d=0.1,volume=0.25"]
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
    ap = argparse.ArgumentParser(description="Generate procedural fallback SFX using FFmpeg lavfi")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--recipe", help="Recipe name")
    ap.add_argument("--duration", type=float, default=2.0)
    ap.add_argument("--out", help="Output .wav path")
    args = ap.parse_args()

    if args.list or not args.recipe:
        print("Available procedural SFX recipes:")
        for k in RECIPES:
            print(f"  - {k}")
        return
    if not args.out:
        ap.error("--out is required when --recipe is given")
    p = generate(args.recipe, Path(args.out), args.duration)
    print(f"[OK] Generated SFX '{args.recipe}' -> {p}")


if __name__ == "__main__":
    main()
