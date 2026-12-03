import os, time, random, threading, shutil, subprocess, ctypes, struct
from datetime import datetime

# Path INSIDE the container: host /mnt/storage/valtersit-stream is mounted as /opt/valtersit-stream
BASE_DIR = os.environ.get("MEDIA_DIR", "/opt/valtersit-stream/dj")

# VLC detects the format by content, so a .wav still plays as current_audio.mp3
AUDIO_EXT = (".mp3", ".wav", ".flac", ".m4a", ".ogg")
VIDEO_EXT = (".mp4",)

AUDIO_DIR = os.path.join(BASE_DIR, "music/")
VIDEO_DIR = os.path.join(BASE_DIR, "video/")

YT_CHAPTERS_FILE = os.path.join(BASE_DIR, "text/youtube_chapters.txt")
NOW_PLAYING_TXT = os.path.join(BASE_DIR, "text/now_playing.txt")
WISDOM_SOURCE = os.path.join(BASE_DIR, "text/wisdom_pool.txt")
WISDOM_DISPLAY = os.path.join(BASE_DIR, "text/wisdom_current.txt")

NOW_PLAYING_AUDIO = os.path.join(BASE_DIR, "current_audio.mp3")
NOW_PLAYING_VIDEO = os.path.join(BASE_DIR, "current_video.mp4")

# VLC opens a file ~3 times within a few ms when it starts playing it.
# Wait this long after the first open before putting the next file in place.
SETTLE_SECONDS = 3

STREAM_START_TIME = None  # set when OBS starts the first track, so chapters match the VOD

# --- "OBS opened the file" events (inotify) -------------------------------
# The bot does not guess when a track ends. OBS (VLC) reopens current_*.mp3/mp4
# at the end of every loop; that open is the signal to queue the next file.

IN_OPEN = 0x00000020
_opened = {os.path.basename(NOW_PLAYING_AUDIO): threading.Event(),
           os.path.basename(NOW_PLAYING_VIDEO): threading.Event()}

def watch_opens():
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(0)
    if fd < 0 or libc.inotify_add_watch(fd, BASE_DIR.encode(), IN_OPEN) < 0:
        raise OSError(ctypes.get_errno(), "inotify setup failed")
    while True:
        data = os.read(fd, 4096)
        i = 0
        while i < len(data):
            _wd, _mask, _cookie, length = struct.unpack_from("iIII", data, i)
            name = data[i + 16:i + 16 + length].split(b"\0", 1)[0].decode(errors="ignore")
            i += 16 + length
            ev = _opened.get(name)
            if ev:
                ev.set()

# --------------------------------------------------------------------------

def get_duration(file_path):
    try:
        cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", file_path]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=5)
        return float(result.stdout.strip())
    except Exception:
        return 180.0 # ffprobe failed (broken file?) - assume 3 minutes

def format_yt_timestamp(seconds):
    h, m, s = int(seconds // 3600), int((seconds % 3600) // 60), int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"

def swap_in(src, dst):
    # Hardlink instead of copy: no multi-GB copies on every switch.
    # Falls back to a copy if media sits on another filesystem.
    tmp = dst + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    try:
        os.link(src, tmp)
    except OSError:
        shutil.copy(src, tmp)
    os.replace(tmp, dst)  # atomic, OBS never sees a half-written file
    os.chmod(dst, 0o644)  # OBS runs as a different user and must be able to read it

def pick(folder, exts, last):
    files = []
    if os.path.exists(folder):
        for r, _, fs in os.walk(folder):
            for f in fs:
                if f.lower().endswith(exts):
                    files.append(os.path.join(r, f))
    if len(files) > 1 and last in files:
        files.remove(last)  # no same track twice in a row
    return random.choice(files) if files else None

def rotation(label, folder, exts, target, on_play):
    """Keeps the NEXT file in `target`. When OBS opens it, that file is on air:
    report it, then queue another one for the end of the loop."""
    print(f"{label}: Online. Taking files from {folder}")
    opened = _opened[os.path.basename(target)]
    queued = None
    waiting_since = time.time()
    while True:
        try:
            if queued is None:
                queued = pick(folder, exts, None)
                if not queued:
                    print(f"{label}: no files ({', '.join(exts)}) in {folder}")
                    time.sleep(10)
                    continue
                opened.clear()
                swap_in(queued, target)
                waiting_since = time.time()

            if not opened.wait(timeout=60):
                if time.time() - waiting_since > 900:
                    print(f"{label}: OBS has not opened {os.path.basename(target)} for 15 min. "
                          "Is the VLC source set to 'Loop Playlist'?")
                    waiting_since = time.time()
                continue

            on_play(queued)
            time.sleep(SETTLE_SECONDS)  # let VLC finish its burst of opens on this file
            opened.clear()

            nxt = pick(folder, exts, queued)
            if nxt:
                swap_in(nxt, target)
                queued = nxt
            waiting_since = time.time()
        except Exception as e:
            print(f"{label} Error: {e}")
            time.sleep(5)

def song_title(path):
    name = os.path.splitext(os.path.basename(path))[0].replace("_", " ")
    if name == name.lower():  # night_drive -> Night Drive, "Slack at 3AM" stays as is
        name = name.title()
    return name

def audio_on_air(path):
    global STREAM_START_TIME
    song_name = song_title(path)
    if STREAM_START_TIME is None:
        STREAM_START_TIME = time.time()
        # Timestamps restart from 00:00 on every start, so mark where a new stream begins
        with open(YT_CHAPTERS_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n# Stream started {datetime.now():%Y-%m-%d %H:%M}\n")
    ts = format_yt_timestamp(time.time() - STREAM_START_TIME)

    with open(YT_CHAPTERS_FILE, "a", encoding="utf-8") as f:
        f.write(f"{ts} - {song_name}\n")

    with open(NOW_PLAYING_TXT, "w", encoding="utf-8") as f:
        f.write(f"Now Playing: {song_name}          ") # Left space for scroll filter

    print(f"Audio: {song_name} ({int(get_duration(path))}s)")

def video_on_air(path):
    print(f"Video: {os.path.basename(path)} ({int(get_duration(path))}s)")

def wisdom_manager():
    print("Text Engine: Online.")
    while True:
        try:
            if os.path.exists(WISDOM_SOURCE):
                with open(WISDOM_SOURCE, "r", encoding="utf-8") as f:
                    quotes = [l.strip() for l in f.readlines() if len(l.strip()) > 5]

                if quotes:
                    quote = random.choice(quotes)
                    with open(WISDOM_DISPLAY, "w", encoding="utf-8") as f:
                        f.write(f" ✨ {quote} ✨          ") # Left space for scroll filter
                    print(f"🧘 Mantra: {quote[:40]}...")

            time.sleep(600) # new quote every 10 minutes
        except Exception as e:
            print(f"Text Engine Error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    for d in [AUDIO_DIR, VIDEO_DIR, os.path.join(BASE_DIR, "text")]:
        os.makedirs(d, exist_ok=True)

    threading.Thread(target=watch_opens, daemon=True).start()
    threading.Thread(target=rotation, args=("Video DJ", VIDEO_DIR, VIDEO_EXT, NOW_PLAYING_VIDEO, video_on_air), daemon=True).start()
    threading.Thread(target=rotation, args=("Audio DJ", AUDIO_DIR, AUDIO_EXT, NOW_PLAYING_AUDIO, audio_on_air), daemon=True).start()
    threading.Thread(target=wisdom_manager, daemon=True).start()

    while True:
        time.sleep(1)
