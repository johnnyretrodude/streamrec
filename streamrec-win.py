#!/usr/bin/env python3
"""
===============================================================================
OPPSATTSGUIDE FOR FERSK / RIBBA WINDOWS 11-INSTALLASJON
===============================================================================
Dette skriptet bruker kun standard Python-biblioteker, men krever at
Python, yt-dlp og ffmpeg er installert på maskinen:

1. Installer Python (hvis ikke allerede inne):
   - Åpne cmd eller PowerShell og kjør:
       winget install Python.Python.3.13
     (eller last ned installasjonsprogrammet fra python.org og huk av for
      "Add python.exe to PATH").
   - Lukk og åpne terminalen på nytt, og sjekk med:
       python --version

2. Installer yt-dlp:
   - Anbefalt via pip (kan også gjøres inne i et eget venv):
       pip install -U yt-dlp
   - Alternativt via winget:
       winget install yt-dlp.yt-dlp
   - Sjekk med:
       yt-dlp --version

3. Installer FFmpeg (kreves for sammenslåing / remuxing til .mp4):
   - Via winget:
       winget install Gyan.FFmpeg
   - Alternativt: last ned release-zip fra gyan.dev/ffmpeg/builds/, pakk ut
     og legg ffmpeg.exe i samme mappe som dette skriptet eller i PATH.
   - Lukk og åpne terminalen på nytt, og sjekk med:
       ffmpeg -version

4. Kjør skriptet:
   - Åpne cmd i mappen der skriptet ligger og kjør:
       python eng-streamrec-win.py
   - Ferdige opptak lagres automatisk i:
       %USERPROFILE%\\Videos\\Recordings
===============================================================================
"""

import os
import sys
import time
import json
import shutil
import signal
import threading
import subprocess
from urllib.parse import urlparse
from urllib.request import urlopen, Request
from urllib.error import URLError

IDLE_TIMEOUT_SECONDS = 60


def parse_version_tuple(ver_str):
    parts = []
    for chunk in (ver_str or "").strip().split("."):
        digits = "".join(ch for ch in chunk if ch.isdigit())
        if digits:
            parts.append(int(digits))
        else:
            break
    return tuple(parts)


def get_installed_yt_dlp_version(yt_dlp_cmd):
    try:
        res = subprocess.run(
            [*yt_dlp_cmd, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip().splitlines()[-1].strip()
    except Exception:
        pass
    return None


def get_latest_pypi_yt_dlp_version():
    req = Request(
        "https://pypi.org/pypi/yt-dlp/json",
        headers={"User-Agent": "eng-streamrec-win/1.0"},
    )
    try:
        with urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            return (data.get("info") or {}).get("version")
    except (URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def prompt_and_update_yt_dlp(yt_dlp_cmd):
    current_ver = get_installed_yt_dlp_version(yt_dlp_cmd)
    if not current_ver:
        return

    latest_ver = get_latest_pypi_yt_dlp_version()
    if not latest_ver:
        return

    if parse_version_tuple(latest_ver) <= parse_version_tuple(current_ver):
        return

    print(f"\nNy yt-dlp tilgjengelig: {latest_ver} (du har {current_ver}).")
    ans = input("Vil du oppdatere yt-dlp nå? [j/N]: ").strip().lower()
    if ans not in ("j", "ja", "y", "yes"):
        return

    script_dir = os.path.dirname(os.path.abspath(__file__))
    venv_python = os.path.join(script_dir, "venv", "Scripts", "python.exe")

    if yt_dlp_cmd[:2] == [sys.executable, "-m"]:
        pip_cmd = [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"]
    elif os.path.isfile(venv_python):
        pip_cmd = [venv_python, "-m", "pip", "install", "-U", "yt-dlp"]
    elif shutil.which("pip"):
        pip_cmd = ["pip", "install", "-U", "yt-dlp"]
    else:
        pip_cmd = [sys.executable, "-m", "pip", "install", "-U", "yt-dlp"]

    print("Oppdaterer yt-dlp...")
    res = subprocess.run(pip_cmd)
    if res.returncode == 0:
        print("yt-dlp ble oppdatert!")
    else:
        print("Kunne ikke oppdatere yt-dlp automatisk. Fortsetter med eksisterende versjon.")


def find_yt_dlp():
    try:
        import yt_dlp  # noqa: F401
        return [sys.executable, "-m", "yt_dlp"]
    except ImportError:
        pass

    cmd = shutil.which("yt-dlp")
    if cmd:
        return [cmd]

    script_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(script_dir, "venv", "Scripts", "yt-dlp.exe"),
        os.path.join(os.path.dirname(sys.executable), "yt-dlp.exe"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return [path]
    return None


def find_ffmpeg():
    cmd = shutil.which("ffmpeg")
    if cmd:
        return cmd

    script_dir = os.path.dirname(os.path.abspath(__file__))
    local_app = os.environ.get("LOCALAPPDATA", "")
    program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
    candidates = [
        os.path.join(script_dir, "ffmpeg.exe"),
        os.path.join(script_dir, "bin", "ffmpeg.exe"),
        os.path.join(os.path.dirname(sys.executable), "ffmpeg.exe"),
        os.path.join(local_app, "Microsoft", "WinGet", "Links", "ffmpeg.exe"),
        os.path.join(program_files, "ffmpeg", "bin", "ffmpeg.exe"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ]
    winget_pkgs = os.path.join(local_app, "Microsoft", "WinGet", "Packages")
    if os.path.isdir(winget_pkgs):
        for root, _dirs, files in os.walk(winget_pkgs):
            if "ffmpeg.exe" in files:
                candidates.append(os.path.join(root, "ffmpeg.exe"))
                break

    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def clean_filename(name):
    invalid = '<>:"/\\|?*'
    cleaned = "".join(c for c in name if c not in invalid and (c.isalnum() or c in " ._-")).strip(" .")
    return cleaned[:100] if cleaned else f"stream_{int(time.time())}"


def is_youtube_url(url):
    host = (urlparse(url).netloc or "").lower()
    return "youtube.com" in host or "youtu.be" in host


def spawn_bg(cmd):
    kwargs = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(cmd, **kwargs)


def stop_gracefully(proc, timeout=8):
    if not proc or proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            proc.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            proc.send_signal(signal.SIGINT)
        proc.wait(timeout=timeout)
    except Exception:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            proc.kill()


def remove_file_safe(path, retries=10, delay=0.3):
    if not path:
        return
    for _ in range(retries):
        if not os.path.exists(path):
            return
        try:
            os.remove(path)
            return
        except OSError:
            time.sleep(delay)


def cleanup_temp_files(out_dir, stamp, explicit_paths):
    for p in explicit_paths:
        remove_file_safe(p)
    prefix = ".temp_"
    suffix = f"_{stamp}"
    try:
        for name in os.listdir(out_dir):
            if name.startswith(prefix) and suffix in name:
                remove_file_safe(os.path.join(out_dir, name))
    except OSError:
        pass


def get_file_size(path):
    if not path:
        return -1
    try:
        if os.path.exists(path):
            return os.path.getsize(path)
    except OSError:
        pass
    return -1


def probe_stream(yt_dlp_cmd, page_url, headers):
    """Uses yt-dlp --dump-single-json to detect playable stream URLs and title from a webpage."""
    cmd = [
        *yt_dlp_cmd,
        *headers,
        "--dump-single-json",
        "--no-playlist",
        "--no-warnings",
        page_url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0 or not res.stdout.strip():
        return None, res.stderr.strip()

    try:
        data = json.loads(res.stdout)
        if "entries" in data and data["entries"]:
            data = data["entries"][0]
        return data, ""
    except json.JSONDecodeError as e:
        return None, str(e)


def download_youtube(yt_dlp_cmd, ffmpeg_dir, out_dir, page_url, user_agent):
    print("\nYouTube link detected — starting download...")
    cmd = [
        *yt_dlp_cmd,
        "--ffmpeg-location", ffmpeg_dir,
        "--user-agent", user_agent,
        "--retries", "infinite",
        "--fragment-retries", "infinite",
        "--socket-timeout", "30",
        "-f", "bv*[height<=480][ext=mp4]+ba[ext=m4a]/b[height<=480][ext=mp4]/bv*[height<=480]+ba/best[height<=480]/best",
        "--merge-output-format", "mp4",
        "-P", out_dir,
        "-o", "%(title)s.%(ext)s",
        "--no-mtime",
        "--no-playlist",
        page_url,
    ]
    res = subprocess.run(cmd)
    if res.returncode == 0:
        print(f"\nDone! Video saved to:\n{out_dir}")
    else:
        print("\nYouTube download failed. Try updating yt-dlp with: pip install -U yt-dlp")


def main():
    yt_dlp_cmd = find_yt_dlp()
    ffmpeg_cmd = find_ffmpeg()

    if not yt_dlp_cmd:
        print("ERROR: yt-dlp not found! Run: pip install yt-dlp")
        sys.exit(1)
    if not ffmpeg_cmd:
        print("ERROR: ffmpeg not found! Run: winget install Gyan.FFmpeg")
        sys.exit(1)

    prompt_and_update_yt_dlp(yt_dlp_cmd)

    ffmpeg_dir = os.path.dirname(ffmpeg_cmd)
    out_dir = os.path.join(os.path.expanduser("~"), "Videos", "Recordings")
    os.makedirs(out_dir, exist_ok=True)

    print("=== TERMINAL STREAM & VIDEO RECORDER ===")
    page_url = input("Paste the URL of the webpage or YouTube video: ").strip()
    if not page_url:
        print("No URL provided. Exiting.")
        return

    if not page_url.startswith(("http://", "https://")):
        page_url = "https://" + page_url

    user_agent = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )

    if is_youtube_url(page_url):
        download_youtube(yt_dlp_cmd, ffmpeg_dir, out_dir, page_url, user_agent)
        return

    parsed = urlparse(page_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    headers = [
        "--user-agent", user_agent,
        "--referer", page_url,
        "--add-header", f"Origin:{origin}",
    ]

    print("\nProbing webpage for streams (please wait)...")
    info, err = probe_stream(yt_dlp_cmd, page_url, headers)
    if not info:
        print(f"\nCould not find any playable stream on this page.\nError:\n{err}")
        return

    title = clean_filename(info.get("title") or parsed.netloc)
    formats = info.get("formats") or []
    has_separate_audio = any(f.get("vcodec") == "none" and f.get("acodec") != "none" for f in formats)
    has_separate_video = any(f.get("vcodec") != "none" and f.get("acodec") == "none" for f in formats)

    stamp = int(time.time())
    final_file = os.path.join(out_dir, f"{title}_{stamp}.mp4")

    resilience = [
        "--ffmpeg-location", ffmpeg_dir,
        "--retries", "infinite",
        "--fragment-retries", "infinite",
        "--socket-timeout", "30",
        "--hls-use-mpegts",
        "--no-part",
        "--no-mtime",
        "--no-playlist",
    ]

    processes = []
    temp_vid = None
    temp_aud = None
    temp_combined = None
    watched_file = None

    if has_separate_video and has_separate_audio:
        print(f"Found separate video and audio streams for: {title}")
        temp_vid = os.path.join(out_dir, f".temp_vid_{stamp}.ts")
        temp_aud = os.path.join(out_dir, f".temp_aud_{stamp}.ts")
        watched_file = temp_vid

        cmd_vid = [*yt_dlp_cmd, *headers, *resilience, "-f", "bv*", "-o", temp_vid, page_url]
        cmd_aud = [*yt_dlp_cmd, *headers, *resilience, "-f", "ba", "-o", temp_aud, page_url]

        print("Starting recording in TWO separate processes (video + audio)...")
        processes.append(spawn_bg(cmd_vid))
        processes.append(spawn_bg(cmd_aud))
    else:
        print(f"Found combined stream (video + audio) for: {title}")
        temp_combined = os.path.join(out_dir, f".temp_all_{stamp}.ts")
        watched_file = temp_combined

        cmd_all = [*yt_dlp_cmd, *headers, *resilience, "-f", "best", "-o", temp_combined, page_url]

        print("Starting recording...")
        processes.append(spawn_bg(cmd_all))

    stop_event = threading.Event()
    auto_stopped = threading.Event()

    def watch_stdin():
        try:
            while not stop_event.is_set():
                cmd_in = input().strip().lower()
                if cmd_in == "s":
                    stop_event.set()
                    break
                if not stop_event.is_set():
                    print("Type 's' + ENTER to stop.")
        except (EOFError, KeyboardInterrupt):
            stop_event.set()

    def watch_stream_activity():
        last_size = -1
        last_growth = time.monotonic()
        while not stop_event.is_set():
            time.sleep(2)
            if stop_event.is_set():
                break

            all_exited = bool(processes) and all(p.poll() is not None for p in processes)
            current_size = get_file_size(watched_file)

            if current_size > last_size:
                last_size = current_size
                last_growth = time.monotonic()

            idle_for = time.monotonic() - last_growth
            if idle_for >= IDLE_TIMEOUT_SECONDS or (all_exited and idle_for >= 10):
                auto_stopped.set()
                stop_event.set()
                break

    print("\nRecording in progress!")
    print(f"Type 's' and press ENTER to stop, or wait {IDLE_TIMEOUT_SECONDS}s with no new video data for auto-stop:\n")

    t_in = threading.Thread(target=watch_stdin, daemon=True)
    t_mon = threading.Thread(target=watch_stream_activity, daemon=True)
    t_in.start()
    t_mon.start()

    while not stop_event.is_set():
        time.sleep(0.2)

    if auto_stopped.is_set():
        print(f"\nNo new video data for {IDLE_TIMEOUT_SECONDS} seconds — stopping automatically and merging...")
    else:
        print("\nStopping recording processes gracefully (please wait a moment)...")

    for p in processes:
        stop_gracefully(p)

    print("Merging with FFmpeg...")
    if temp_vid and temp_aud:
        if get_file_size(temp_vid) > 0:
            merge_cmd = [
                ffmpeg_cmd, "-y",
                "-i", temp_vid,
                "-i", temp_aud,
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-map", "0:v:0",
                "-map", "1:a:0?",
                "-movflags", "+faststart",
                final_file,
            ]
            subprocess.run(merge_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif temp_combined:
        if get_file_size(temp_combined) > 0:
            remux_cmd = [
                ffmpeg_cmd, "-y",
                "-i", temp_combined,
                "-c:v", "copy",
                "-c:a", "aac",
                "-b:a", "192k",
                "-movflags", "+faststart",
                final_file,
            ]
            subprocess.run(remux_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    cleanup_temp_files(out_dir, stamp, [temp_vid, temp_aud, temp_combined])

    if get_file_size(final_file) > 0:
        size_mb = os.path.getsize(final_file) / (1024 * 1024)
        print(f"\nDone! Saved ({size_mb:.1f} MB):\n{final_file}")
    else:
        print("\nNo video data was saved. The stream may require login credentials or custom headers.")


if __name__ == "__main__":
    main()