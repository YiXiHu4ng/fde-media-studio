"""Unified Python bridge to the integrated 4K Cinema Promo Video Engine (video_engine/) + Slide-to-4K-Video renderer."""

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from fde_media_studio.core.brand_pack import BrandContext, video_engine_dir
from fde_media_studio.studio4k.pipeline import find_node_bin, render_studio_4k_deck


def find_ffmpeg_bin() -> Optional[str]:
    cand = shutil.which("ffmpeg")
    if cand:
        return cand
    for extra in (
        Path.home() / ".local/bin/ffmpeg",
        Path("/opt/homebrew/bin/ffmpeg"),
        Path("/usr/local/bin/ffmpeg"),
    ):
        if extra.exists():
            return str(extra)
    return None


def find_ffprobe_bin() -> Optional[str]:
    cand = shutil.which("ffprobe")
    if cand:
        return cand
    for extra in (
        Path.home() / ".local/bin/ffprobe",
        Path("/opt/homebrew/bin/ffprobe"),
        Path("/usr/local/bin/ffprobe"),
    ):
        if extra.exists():
            return str(extra)
    return None


def doctor_video_env() -> Dict[str, Any]:
    vdir = video_engine_dir()
    cli = vdir / "bin/studio-cli.mjs"
    ffmpeg = find_ffmpeg_bin()
    ffprobe = find_ffprobe_bin()
    node = find_node_bin()
    return {
        "video_engine_present": cli.exists(),
        "video_themes": ["obsidian-gold", "ai4s-cobalt", "cobalt-tech-light", "engineering-slate-light"],
        "video_aspects": ["16:9", "9:16"],
        "ffmpeg_bin": ffmpeg,
        "ffprobe_bin": ffprobe,
        "ppt_video_ready": bool(ffmpeg and node),
        "cinema_video_node_deps_installed": (vdir / "node_modules").exists(),
        "cinema_install_hint": f"cd {vdir} && npm install" if not (vdir / "node_modules").exists() else None,
    }


def run_cinema_cli(subargs: List[str]) -> Dict[str, Any]:
    """Run a subcommand on the integrated cinema 4K video engine CLI (init | tts | qa | render | extract-pdf | doctor)."""
    node = find_node_bin()
    cli = video_engine_dir() / "bin/studio-cli.mjs"
    if not node or not cli.exists():
        raise RuntimeError("Node.js or integrated video_engine/bin/studio-cli.mjs not found.")
    proc = subprocess.run([node, str(cli)] + subargs, cwd=str(video_engine_dir()), text=True, capture_output=True)
    return {
        "returncode": proc.returncode,
        "ok": proc.returncode == 0,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def render_ppt_to_video(
    spec: Dict[str, Any],
    output_mp4: Path,
    base_dir: Optional[Path] = None,
    theme_override: Optional[str] = None,
    brand: Optional[BrandContext] = None,
    default_slide_sec: float = 4.0,
    fade_sec: float = 0.6,
    resolution: str = "4k",
    fps: int = 24,
) -> Dict[str, Any]:
    """Render any deck_spec.json into a smooth crossfade 4K/1080p MP4 presentation video (ppt-video mode)."""
    ffmpeg = find_ffmpeg_bin()
    if not ffmpeg:
        raise RuntimeError("FFmpeg not found. Install FFmpeg to enable ppt-video rendering.")

    output_mp4 = Path(output_mp4).resolve()
    work_dir = output_mp4.parent / f"{output_mp4.stem}_video_frames"
    tmp_pptx = work_dir / f"{output_mp4.stem}_slides.pptx"

    # 1. Render every slide at crisp 4K via our zero-dep CDP Chromium studio engine
    s4k = render_studio_4k_deck(
        spec, tmp_pptx, base_dir=base_dir, work_dir=work_dir,
        theme_override=theme_override, brand=brand, make_contact_sheet=True,
    )
    pngs = s4k["pngs"]
    slides = spec.get("slides", [])
    durations = [float(sl.get("duration_sec", default_slide_sec)) for sl in slides]

    out_w, out_h = (3840, 2160) if resolution.lower() == "4k" else (1920, 1080)

    # 2. Build FFmpeg xfade filtergraph for silky smooth slide transitions + BT.709 H.264 output
    cmd = [ffmpeg, "-y"]
    for png, dur in zip(pngs, durations):
        cmd.extend(["-loop", "1", "-t", f"{dur:.2f}", "-i", png])

    n = len(pngs)
    if n == 1:
        vf = f"[0:v]scale={out_w}:{out_h}:flags=lanczos,fps={fps},format=yuv420p[vout]"
    else:
        chains: List[str] = []
        for i in range(n):
            chains.append(f"[{i}:v]scale={out_w}:{out_h}:flags=lanczos,fps={fps},format=yuva420p,setsar=1[v{i}]")
        cur_label = "v0"
        offset = durations[0] - fade_sec
        for i in range(1, n):
            nxt = f"xf{i}" if i < n - 1 else "vraw"
            eff_fade = min(fade_sec, durations[i - 1] * 0.4, durations[i] * 0.4)
            chains.append(
                f"[{cur_label}][v{i}]xfade=transition=fade:duration={eff_fade:.2f}:offset={max(0.1, offset):.2f}[{nxt}]"
            )
            cur_label = nxt
            offset += durations[i] - eff_fade
        chains.append("[vraw]format=yuv420p[vout]")
        vf = ";".join(chains)

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd.extend([
        "-filter_complex", vf,
        "-map", "[vout]",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-r", str(fps),
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-movflags", "+faststart",
        str(output_mp4),
    ])

    proc = subprocess.run(cmd, text=True, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg ppt-video encode failed:\n{proc.stderr[-1200:]}")

    total_est_sec = sum(durations) - max(0, n - 1) * fade_sec
    return {
        "output_mp4": str(output_mp4),
        "resolution": f"{out_w}x{out_h}",
        "fps": fps,
        "slide_count": n,
        "duration_sec_est": round(total_est_sec, 2),
        "size_bytes": output_mp4.stat().st_size,
        "contact_sheet": s4k["contact_sheet"],
        "qa_overflow_count": s4k["qa_overflow_count"],
        "companion_4k_pptx": str(tmp_pptx),
    }
