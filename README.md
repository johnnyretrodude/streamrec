Terminal Stream & Video Recorder (Windows)

A lightweight, dependency-minimal Python CLI utility for Windows 11 that detects and records live streams (.m3u8, .mpd, separate or combined video/audio tracks) and downloads YouTube videos directly to .mp4 using yt-dlp and FFmpeg.

Features
- Automatic Stream Detection: Probes a webpage URL and automatically detects whether the stream uses separate video/audio feeds or a combined feed.
- Dual-Process Recording: Records separate video and audio streams concurrently in background processes and merges them cleanly into a single .mp4 file upon stopping.
- YouTube Support: Automatically detects youtube.com and youtu.be URLs and downloads the best available MP4/M4A video and audio streams.
- Manual & Automatic Stop: Type s + Enter at any time to stop and finalize the recording, or let it auto-stop after 60 seconds of stream inactivity.
- Parallel Recordings: Run multiple instances in separate terminal windows/tabs simultaneously without filename collisions.

Prerequisites & Installation (Windows 11)

1. Install Python 3
Download and install Python 3 from https://www.python.org/downloads/ or via winget:
winget install Python.Python.3.12

Important: If using the graphical installer, make sure to check "Add python.exe to PATH".

2. Install FFmpeg
Install FFmpeg using Windows Package Manager (winget):
winget install Gyan.FFmpeg

Open a new PowerShell window afterward so Windows refreshes your PATH, and verify the installation:
ffmpeg -version

3. Clone or Download This Repository
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd YOUR_REPO_NAME

4. Create a Virtual Environment (venv) and Install yt-dlp
If PowerShell blocks local scripts on a fresh Windows installation, allow local scripts for your user account first:
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

Create and activate the virtual environment, then install yt-dlp:
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install yt-dlp

Usage

1. Make sure your virtual environment is activated:
.\venv\Scripts\Activate.ps1

2. Run the script:
python streamrec-win.py

3. Paste the URL of the webpage containing the stream (or a YouTube video URL) and press Enter.

4. For live streams, type s and press Enter whenever you want to stop recording and merge the file (or wait 60 seconds after the stream ends for automatic stop).

5. All finished .mp4 files are saved automatically to:
C:\Users\<YourUsername>\Videos\Recordings

Troubleshooting

- yt-dlp fails on YouTube or a streaming site: Sites frequently update their players. Update yt-dlp inside your venv:
pip install -U yt-dlp

- Leftover .temp_* files locked by Windows: If a background ffmpeg.exe process keeps a temporary .ts file locked after an interrupted recording, release it with:
taskkill /F /IM ffmpeg.exe
