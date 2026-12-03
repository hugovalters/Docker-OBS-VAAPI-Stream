# 24/7 YouTube Live Stream on a Zima: OBS Studio in Docker with Intel Quick Sync (VAAPI)

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![OBS Studio 32](https://img.shields.io/badge/OBS%20Studio-32.1-302E31?logo=obsstudio&logoColor=white)](https://obsproject.com/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose%20v2-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![Intel Quick Sync](https://img.shields.io/badge/Intel-Quick%20Sync%20%2F%20VAAPI-0071C5?logo=intel&logoColor=white)](https://github.com/intel/media-driver)
[![Ubuntu 26.04](https://img.shields.io/badge/Ubuntu-26.04%20LTS-E95420?logo=ubuntu&logoColor=white)](https://ubuntu.com/server)
[![Listed on ValtersIT IT Projects](https://www.valtersit.com/it-projects/badge.svg)](https://www.valtersit.com/it-projects/)


Run a **24/7 YouTube live stream** from a low-power **Zima** single-board server with an Intel Alder Lake-N CPU. **OBS Studio runs in a Docker container** that you control from the browser, video is encoded by the **integrated Intel GPU through VAAPI (Quick Sync)**, and a small **DJ bot** rotates music, background video and on-screen text on its own. No monitor, no desktop install, no manual track switching.

> **Full step-by-step guide:** [valtersit.com/guides/zima/zimaboard-2-obs-vaapi-247-streaming-server-docker/](https://www.valtersit.com/guides/zima/zimaboard-2-obs-vaapi-247-streaming-server-docker/)
> **Video walkthrough:** [YouTube](https://youtu.be/f9yFd9LlBCA)

> **Want a Zima for this build?** Get an exclusive deal price at [valtersit.com/deals/zima](https://www.valtersit.com/deals/zima/).

[![Watch the video](https://i9.ytimg.com/vi/f9yFd9LlBCA/mqdefault_custom_2.jpg?v=6b1188e6&sqp=CLCtxtgG&rs=AOn4CLAY89UGQx9ajegTCTdVseZdBonm4A)](https://youtu.be/f9yFd9LlBCA)

---

## Contents

- [Why this project](#why-this-project)
- [Hardware: Zima](#hardware-zima)
- [Features](#features)
- [How it works](#how-it-works)
- [The two containers](#the-two-containers)
- [Media folder layout](#media-folder-layout)
- [Text overlays](#text-overlays)
- [Requirements](#requirements)
- [Quick start](#quick-start)
- [OBS setup](#obs-setup)
- [Performance: GPU vs CPU encoding](#performance-gpu-vs-cpu-encoding)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Links](#links)
- [License](#license)

---

## Why this project

A music or ambience channel that streams around the clock needs three things: a machine that can run all year without costing much in electricity, an encoder that does not eat the whole CPU, and something that keeps the content changing. A typical OBS setup on a desktop solves none of these.

This repository packs the whole station into two containers on a fanless Zima. The Intel GPU does the H.264 encoding, so the 4-core Alder Lake-N CPU stays mostly idle. The DJ bot handles rotation, so OBS never needs to be touched once the scene is built.

## Hardware: Zima

The whole project was built and measured on a **Zima** with an Intel Alder Lake-N CPU and integrated Intel graphics (PCI ID `8086:46d4`), 16 GB RAM and eMMC storage. It is small, fanless and draws only a few watts, which is exactly what a station that runs all year needs. The built-in Intel GPU handles both video encoding and decoding, so no extra graphics card is required.

**Exclusive deal:** if you want the same hardware, check the current Zima offer at **[valtersit.com/deals/zima](https://www.valtersit.com/deals/zima/)**.

## Features

- **Hardware encoding** with Intel Quick Sync through VAAPI (`FFmpeg VAAPI H.264` in OBS).
- **OBS Studio 32 in the browser**: a full XFCE desktop from [linuxserver/webtop](https://docs.linuxserver.io/images/docker-webtop/), password-protected, reachable on port `3021`.
- **Automatic rotation** of music and background video from folders, including subfolders.
- **Text overlays**: "Now Playing" title and a rotating quote, written to plain text files that OBS reads.
- **YouTube chapters** generated as tracks play, ready to paste into the VOD description.
- **Multi-platform streaming** with the bundled [Multi-RTMP](https://github.com/sorayuki/obs-multi-rtmp) plugin (YouTube, Rumble, Odysee and others at once).
- **Plugins included**: Multi-RTMP 0.7.4, [Move Transition](https://github.com/exeldro/obs-move-transition) 3.2.1, [Advanced Scene Switcher](https://github.com/WarmUpTill/SceneSwitcher) 1.33.1.
- **Survives reboots**: both containers restart on their own, the stream starts without a click.
- **Reproducible build**: the base image is pinned by digest.

## How it works

```mermaid
flowchart LR
    subgraph Host["/mnt/storage/valtersit-stream"]
        M["dj/music/**"]
        V["dj/video/**/*.mp4"]
        T["dj/text/wisdom_pool.txt"]
        C["dj/current_audio.mp3<br/>dj/current_video.mp4<br/>dj/text/*.txt"]
    end
    M -- random track --> DJ["valtersit-dj<br/>(Python)"]
    V -- random video --> DJ
    T -- random quote --> DJ
    DJ -- atomic swap --> C
    OBS["valtersit-obs<br/>(OBS Studio)"] -- reads in a loop --> C
    GPU["Intel iGPU<br/>/dev/dri/renderD128"] -- H.264 encode --> OBS
    OBS -- RTMPS --> YT["YouTube Live"]
```

The two containers never talk to each other. They share one folder. The DJ bot swaps the files `current_audio.mp3` and `current_video.mp4`, and OBS keeps playing whatever is at that path.

## The two containers

### `valtersit-obs`: the streaming station

| What | Details |
| --- | --- |
| Base | `lscr.io/linuxserver/webtop:ubuntu-xfce`, pinned by digest |
| Adds | OBS Studio 32.1, ffmpeg, Intel `iHD` VAAPI driver, three OBS plugins |
| GPU | `/dev/dri` passed in, `video` and `render` groups added from `.env` |
| Access | `https://<host>:3021` (login from `.env`) |
| Starts | `obs --startstreaming`, so the stream goes live as soon as the container is up |

### `valtersit-dj`: the rotation bot

`valtersit-dj` is a small Python service ([`dj/valtersit_dj_v1.py`](dj/valtersit_dj_v1.py)) that runs three loops in parallel:

| Loop | What it does | Interval |
| --- | --- | --- |
| **Video DJ** | Keeps the next random `.mp4` from `dj/video/` (all subfolders) ready as `current_video.mp4` | every time OBS starts a clip |
| **Audio DJ** | Keeps the next random track (`.mp3`, `.wav`, `.flac`, `.m4a`, `.ogg`) from `dj/music/` ready as `current_audio.mp3`, updates `now_playing.txt` and `youtube_chapters.txt` when OBS starts it | every time OBS starts a track |
| **Text Engine** | Picks a random line from `wisdom_pool.txt` and writes it to `wisdom_current.txt` | every 10 minutes |

**Why it is needed.** OBS can loop a fixed playlist, but it cannot pick from a growing library, shuffle across folders, show what is playing or build chapter timestamps. Doing that by hand on a 24/7 stream is not realistic. The bot solves it without any OBS plugin or WebSocket connection, which also means a bot crash can never take the stream down.

**How the timing works.** The bot does not guess when a track ends. VLC in OBS reopens `current_audio.mp3` at the end of every loop, and the bot gets that "file opened" event from the Linux kernel (inotify). At that moment it knows exactly which track is on air: it writes the title and chapter, waits 3 seconds for VLC to finish reading the file header, and puts the next track in place for the end of the loop. So nothing gets skipped, and "Now Playing" always matches what viewers hear, even after OBS or the bot is restarted on its own. No track plays twice in a row.

**How the swap works.** The bot hardlinks the chosen file to a temporary name and renames it over `current_*.mp4/mp3`. The rename is atomic, so OBS never reads a half-written file, and because it is a hardlink, a 4 GB video is not copied on every switch. If the media sits on another filesystem, the bot falls back to a normal copy.

## Media folder layout

The repository is cloned straight into **`/mnt/storage/valtersit-stream`** (change it with `STREAM_DIR` in `.env`). Your media goes into the `dj/` folder next to the bot:

```text
/mnt/storage/valtersit-stream/        # git clone of this repository
├── docker-compose.yml
├── Dockerfile                        # OBS image
├── .env                              # your GIDs and web password (not in git)
├── config/                           # OBS settings, scenes, stream key (created on first start)
└── dj/
    ├── valtersit_dj_v1.py            # the DJ bot
    ├── Dockerfile
    ├── music/                        # your audio, any number of subfolders
    │   ├── lofi/
    │   └── ambient/
    ├── video/                        # your .mp4 videos, any number of subfolders
    │   ├── aquarium/
    │   └── city-night/
    ├── text/
    │   ├── wisdom_pool.txt           # you write this
    │   ├── now_playing.txt           # written by the bot
    │   ├── wisdom_current.txt        # written by the bot
    │   └── youtube_chapters.txt      # written by the bot
    ├── current_audio.mp3             # written by the bot, read by OBS
    └── current_video.mp4             # written by the bot, read by OBS
```

`dj/music/`, `dj/video/`, `dj/text/` and the `current_*` files are in `.gitignore` and `.dockerignore`, so your media never ends up in git or inside an image.

| Folder | Format | Notes |
| --- | --- | --- |
| `dj/music/` | `.mp3`, `.wav`, `.flac`, `.m4a`, `.ogg` | Subfolders are scanned. The file name becomes the title. `night_drive.mp3` shows as **Night Drive**, `Slack at 3AM.wav` stays **Slack at 3AM**. |
| `dj/video/` | `.mp4`, **H.264** | Subfolders are scanned. 1080p at 8 Mbit/s or less works well. The video's own audio is not needed. |
| `dj/text/wisdom_pool.txt` | UTF-8 text | One quote per line. Lines shorter than 6 characters are skipped. |

Whatever the source format, the bot always publishes audio as `current_audio.mp3`. VLC (and OBS) detect the real format from the file content, so a WAV under that name plays fine and the OBS source never has to change.

**Use H.264 for background video, not ProRes.** The Intel GPU decodes H.264 in hardware but not Apple ProRes. A 37 Mbit/s ProRes clip costs a lot of CPU and gigabytes of disk. Convert it once on the same GPU:

```bash
ffmpeg -vaapi_device /dev/dri/renderD128 -i input.mov \
  -vf format=nv12,hwupload -c:v h264_vaapi -profile:v high \
  -b:v 8M -maxrate 8M -g 50 -an -movflags +faststart output.mp4
```

Adding or removing files needs no restart. The bot rescans the folders before every pick.

## Text overlays

| File | Written by | Use in OBS |
| --- | --- | --- |
| `dj/text/now_playing.txt` | bot, on every track change | `Now Playing: Night Drive` |
| `dj/text/wisdom_current.txt` | bot, every 10 minutes | a random line from `wisdom_pool.txt` |
| `dj/text/youtube_chapters.txt` | bot, on every track change | chapter list for the YouTube description |

Both overlay texts end with trailing spaces, so they loop cleanly with the OBS **Scroll** filter.

Example `wisdom_pool.txt`:

```text
Every breath is a fresh start.
Stay curious and keep learning.
Small steps every day.
```

Example `youtube_chapters.txt` after a few tracks:

```text
# Stream started 2026-10-23 08:30
00:00 - Stream Started
00:00 - Night Drive
03:34 - Rain On Glass
07:12 - Neon Harbor
```

A new `# Stream started` header is added each time the container starts, because timestamps restart from `00:00`.

## Requirements

- A **Zima** with Intel Alder Lake-N (`8086:46d4`), 16 GB RAM. Other Intel CPUs with Quick Sync and an integrated GPU should work too. [Zima deal](https://www.valtersit.com/deals/zima/).
- **Ubuntu Server 26.04 LTS** (kernel 7.0). Ubuntu 24.04 works with the HWE kernel (`linux-image-generic-hwe-24.04`).
- Docker with Compose v2, `docker-buildx`.
- About 10 GB free disk for the images, plus your media.
- A YouTube channel with live streaming enabled.

`i915.force_probe` is **not** needed on kernel 6.17 or newer.

## Quick start

Short version. The full guide with explanations is on [valtersit.com](https://valtersit.com/blog/BLOG-POST-SLUG).

```bash
# 1. Host packages (log out and back in afterwards for the groups)
sudo apt install -y git intel-media-va-driver vainfo intel-gpu-tools docker.io docker-compose-v2 docker-buildx
sudo systemctl enable --now docker
sudo usermod -aG video,render,docker $USER

# 2. Check the GPU encoder
vainfo --display drm --device /dev/dri/renderD128 | grep EncSliceLP

# 3. Folders and the repository
sudo mkdir -p /mnt/storage && sudo chown $USER:$USER /mnt/storage
git clone https://gitlab.com/hugovalters/docker-obs-vaapi-stream.git /mnt/storage/valtersit-stream
cd /mnt/storage/valtersit-stream
mkdir -p config dj/{music,video,text}
# now copy your audio to dj/music/, videos to dj/video/, quotes to dj/text/wisdom_pool.txt

# 4. .env with this machine's group IDs (change the password)
cp .env.example .env
sed -i "s/^VIDEO_GID=.*/VIDEO_GID=$(getent group video | cut -d: -f3)/; s/^RENDER_GID=.*/RENDER_GID=$(getent group render | cut -d: -f3)/; s/^WEB_PASSWORD=.*/WEB_PASSWORD=ChangeMe123/" .env
chmod 600 .env

# 5. Build and start both containers (first build takes about 10 minutes)
docker compose up -d --build
docker logs valtersit-obs 2>&1 | grep -E "dev/dri|OpenGL|VAAPI H264"
```

Expected output:

```text
**** adding /dev/dri/renderD128 to video group render with id 991 ****
info: Loading up OpenGL on adapter Intel Mesa Intel(R) Graphics (ADL-N)
info: FFmpeg VAAPI H264 encoding supported
```

Then open **`https://<host>:3021`** (with `https://`), accept the self-signed certificate and log in with `WEB_USER` / `WEB_PASSWORD`.

Restart the stream every 8 hours so YouTube keeps each part as a VOD (live streams over 12 hours are not archived):

```bash
(crontab -l 2>/dev/null; echo "30 0,8,16 * * * cd /mnt/storage/valtersit-stream && /usr/bin/docker compose down && sleep 550 && /usr/bin/docker compose up -d") | crontab -
```

## OBS setup

**Stream key:** Settings → Stream → Service `YouTube - RTMPS`, paste the key from YouTube Studio (Create → Go live → Stream).

**GPU encoding** (the step most people miss):

| Setting | Value |
| --- | --- |
| Settings → Output → Output Mode | `Advanced` |
| Video Encoder | `FFmpeg VAAPI H.264` |
| Rate Control / Bitrate | `CBR` / `6000` Kbps |
| Keyframe Interval | `2` s |
| Profile / B-frames | `High` / `0` |
| Settings → Video | Base `1920x1080`, Output `1280x720`, `30` FPS |

**Sources** (paths are inside the container):

| Source type | Path | Option |
| --- | --- | --- |
| VLC Video Source | `/opt/valtersit-stream/dj/current_video.mp4` | Loop Playlist |
| VLC Video Source | `/opt/valtersit-stream/dj/current_audio.mp3` | Loop Playlist |
| Text (FreeType 2) | `/opt/valtersit-stream/dj/text/now_playing.txt` | Read from file |
| Text (FreeType 2) | `/opt/valtersit-stream/dj/text/wisdom_current.txt` | Read from file |

Use **VLC Video Source** for both media files and tick **Loop Playlist** on both. VLC reopens the file on every loop, which picks up the next file and tells the bot the track is on air. Without Loop Playlist the music stops after the first track.

After saving, restart OBS so it goes live on its own: `docker compose restart valtersit-obs`.

## Performance: GPU vs CPU encoding

Measured on a Zima (Alder Lake-N), same background clip, 60 seconds, 1280x720 at 30 fps and 6000 Kbps. 100% equals one full CPU core (the machine has four).

| Encoder | Background video | OBS CPU | Idle CPU | Package power | GPU video engine |
| --- | --- | --- | --- | --- | --- |
| x264 (CPU) | ProRes | 211.9% | 45% | 7.2 W | 0% |
| VAAPI (GPU) | ProRes | 99.3% | 73% | 4.2 W | 7.7% |
| VAAPI (GPU) | H.264 | 88.8% | 75% | 3.8 W | 5.6% |

Output quality was the same in all three runs (H.264 High, ~6.2 Mbit/s). Check that your stream really uses the GPU with `sudo intel_gpu_top`: the **VCS** column must be above 0% while streaming.

## Security

- Always set `WEB_PASSWORD`. Without it anyone on your network can open OBS and read your stream key.
- Do not expose ports `3020`/`3021` to the internet. Use a VPN (WireGuard, Tailscale) for remote access.
- `.env` and `config/` hold secrets and are in `.gitignore`. Keep it that way.
- Never show the stream key on screen. If it leaks, reset it in YouTube Studio.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `usermod: group 'docker' does not exist` | Install `docker.io` first, then run `usermod`. |
| `400 Bad Request: The plain HTTP request was sent to HTTPS port` | Open `https://<host>:3021`, not `http://`. A private window avoids autocompleted old URLs. |
| Web desktop returns `401` | Expected: log in with `WEB_USER` / `WEB_PASSWORD`. |
| OBS log: `Could not save scene data` | `sudo chown -R 1000:1000 /mnt/storage/valtersit-stream/config` (use your `PUID`). |
| Streaming, high CPU, VCS at 0% | OBS still encodes with x264. Switch to `FFmpeg VAAPI H.264`. |
| VCS works, CPU still high | Background video is ProRes or very high bitrate. Convert to H.264. |
| `Connection to rtmp://a.rtmp.youtube.com/live2 failed: -3` | YouTube rejected the stream key. Create a new one. |
| `tls: bad record MAC` during build | Download got corrupted in transit. Run the build again. |
| Background video never changes | Use VLC Video Source, not Media Source. |
| Music stops after the first track | Tick **Loop Playlist** on the audio VLC source. The bot log also warns after 15 minutes without a new track. |

## FAQ

**Which hardware was this tested on?**
A Zima with an Intel Alder Lake-N CPU. You can get one at a deal price at [valtersit.com/deals/zima](https://www.valtersit.com/deals/zima/).

**Can I run this on another Intel N100 or N150 machine?**
Very likely yes. They belong to the same Alder Lake-N family the project was tested on.

**Do I need `i915.force_probe` in GRUB?**
No, not on kernel 6.17 or newer. Old forum posts recommend it for kernels from 2022.

**Does it work with AMD or NVIDIA?**
Not as is. The image ships the Intel `iHD` driver and OBS is set to Intel VAAPI.

**Can I stream to Twitch, Rumble or Odysee at the same time?**
Yes, add the extra targets in the Multi-RTMP dock inside OBS.

**Do I have to restart anything after adding new songs or videos?**
No. Copy them into `dj/music/` or `dj/video/` and the bot picks them up on the next switch.

**Why does the bot hardlink instead of copying?**
Copying a multi-gigabyte video on every switch wears out eMMC storage and keeps the disk busy. A hardlink is instant.

## Links

- Full guide: [https://www.valtersit.com/guides/zima/zimaboard-2-obs-vaapi-247-streaming-server-docker/](https://www.valtersit.com/guides/zima/zimaboard-2-obs-vaapi-247-streaming-server-docker/)
- Video: [https://youtu.be/f9yFd9LlBCA](https://youtu.be/f9yFd9LlBCA)
- Website: [www.valtersit.com](https://www.valtersit.com)
- Zima deal: [valtersit.com/deals/zima](https://www.valtersit.com/deals/zima/)
- YouTube: [https://www.youtube.com/@hugovalters](https://www.youtube.com/@hugovalters)
- X: [@hugovalters](https://x.com/hugovalters)
- LinkedIn: [Hugo Valters](https://www.linkedin.com/in/hugo-valters/)
- GitLab: [hugovalters](https://gitlab.com/hugovalters)

Issues and merge requests are welcome.

## License

[MIT](LICENSE) © 2026 Hugo Valters (ValtersIT). * Valters Capital, SIA - www.valtersit.com

The built image contains OBS Studio and third-party plugins, which are distributed under their own licenses (GPL). This repository only contains the build files and the DJ bot.
