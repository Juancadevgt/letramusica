#!/usr/bin/env python3
"""LetraMusica - Karaoke en consola con estilo para redes sociales."""

import argparse
import hashlib
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

import pygame
import pyfiglet
import requests
import yt_dlp
from rich.align import Align
from rich.console import Console, Group
from rich.live import Live
from rich.padding import Padding
from rich.panel import Panel
from rich.text import Text


# ---------- Configuracion ----------

ROOT = Path(__file__).parent
CACHE_DIR = ROOT / "cache"
AUDIO_CACHE = CACHE_DIR / "audio"
LYRICS_CACHE = CACHE_DIR / "lyrics"

GRADIENT = ["#ff006e", "#fb5607", "#ffbe0b", "#8338ec", "#3a86ff", "#06ffa5"]

LRCLIB_API = "https://lrclib.net/api"

# Sesion HTTP que tolera problemas SSL en entornos con proxy o certificados raros
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

console = Console()


# ---------- Modelos ----------

@dataclass
class LyricLine:
    timestamp: float
    text: str


@dataclass
class Song:
    title: str
    artist: str
    duration: float
    audio_path: Path
    lyrics: list


# ---------- Utilidades ----------

def ensure_cache() -> None:
    AUDIO_CACHE.mkdir(parents=True, exist_ok=True)
    LYRICS_CACHE.mkdir(parents=True, exist_ok=True)


def is_url(s: str) -> bool:
    return s.startswith(("http://", "https://"))


def short_hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def clean_title(raw: str) -> str:
    noise = re.compile(
        r"[\(\[]\s*(official|video|audio|lyric[s]?|hd|4k|mv|m/v|hq|live|remaster(ed)?|explicit|clean|visualizer)[^\)\]]*[\)\]]",
        re.IGNORECASE,
    )
    cleaned = noise.sub("", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -|·")
    return cleaned


def parse_artist_title(metadata: dict):
    artist = metadata.get("artist") or metadata.get("track_artist")
    track = metadata.get("track")
    raw_title = metadata.get("title", "")
    cleaned = clean_title(raw_title)

    if artist and track:
        return artist.strip(), track.strip()

    for sep in [" - ", " – ", " — ", " | "]:
        if sep in cleaned:
            left, right = cleaned.split(sep, 1)
            return left.strip(), right.strip()

    return (metadata.get("uploader") or "Desconocido").strip(), cleaned or "Desconocido"


# ---------- Descarga de audio ----------

def download_audio(url: str) -> tuple:
    key = short_hash(url)
    mp3_path = AUDIO_CACHE / f"{key}.mp3"
    meta_path = AUDIO_CACHE / f"{key}.json"

    if mp3_path.exists() and meta_path.exists():
        console.print("[dim]✓ Audio en cache[/dim]")
        with open(meta_path, "r", encoding="utf-8") as f:
            return mp3_path, json.load(f)

    console.print("[bold cyan]⬇  Descargando audio…[/bold cyan]")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(AUDIO_CACHE / f"{key}.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "nocheckcertificate": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if "entries" in info:
            info = info["entries"][0]
        metadata = {
            "title": info.get("title", ""),
            "uploader": info.get("uploader", ""),
            "duration": info.get("duration", 0),
            "artist": info.get("artist"),
            "track": info.get("track"),
        }
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

    return mp3_path, metadata


# ---------- Letras ----------

def parse_lrc(text: str) -> list:
    lines = []
    pattern = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)")
    for raw in text.splitlines():
        m = pattern.match(raw)
        if not m:
            continue
        minutes = int(m.group(1))
        seconds = float(m.group(2))
        body = m.group(3).strip()
        lines.append(LyricLine(minutes * 60 + seconds, body))
    lines.sort(key=lambda x: x.timestamp)
    return lines


def _http_get(url: str, params: dict):
    headers = {"User-Agent": "LetraMusica/1.0"}
    try:
        return requests.get(url, params=params, timeout=10, headers=headers)
    except requests.exceptions.SSLError:
        return requests.get(url, params=params, timeout=10, headers=headers, verify=False)


def fetch_lyrics(artist: str, title: str, duration: float):
    cache_key = short_hash(f"{artist.lower()}|{title.lower()}")
    cache_file = LYRICS_CACHE / f"{cache_key}.lrc"

    if cache_file.exists():
        console.print("[dim]✓ Letra en cache[/dim]")
        return parse_lrc(cache_file.read_text(encoding="utf-8"))

    console.print(f"[bold cyan]🔎 Buscando letra para '{title}' de '{artist}'…[/bold cyan]")

    try:
        r = _http_get(
            f"{LRCLIB_API}/get",
            {
                "artist_name": artist,
                "track_name": title,
                "duration": int(duration) if duration else None,
            },
        )
        if r.status_code == 200:
            data = r.json()
            synced = data.get("syncedLyrics")
            if synced:
                cache_file.write_text(synced, encoding="utf-8")
                return parse_lrc(synced)
    except Exception as e:
        console.print(f"[yellow]⚠ Error consultando lrclib: {e}[/yellow]")

    # Fallback: busqueda menos estricta
    try:
        r = _http_get(
            f"{LRCLIB_API}/search",
            {"track_name": title, "artist_name": artist},
        )
        if r.status_code == 200:
            for item in r.json():
                if item.get("syncedLyrics"):
                    cache_file.write_text(item["syncedLyrics"], encoding="utf-8")
                    return parse_lrc(item["syncedLyrics"])
    except Exception:
        pass

    return None


# ---------- Renderizado ----------

def gradient_word(word: str, t: float, offset: int = 0) -> Text:
    out = Text()
    for i, ch in enumerate(word):
        idx = int((i + offset + t * 4)) % len(GRADIENT)
        out.append(ch, style=f"bold {GRADIENT[idx]}")
    return out


def render_karaoke_line(line_text: str, progress: float, t: float) -> Text:
    if not line_text:
        return Text("♪ ~ ♪", style="dim italic cyan", justify="center")

    words = line_text.split(" ")
    sung_pos = progress * len(words)
    out = Text(justify="center")

    for i, word in enumerate(words):
        if i > 0:
            out.append(" ")
        if i < int(sung_pos):
            out.append_text(gradient_word(word, t, i * 2))
        elif i == int(sung_pos):
            out.append(word, style="bold white on #8338ec")
        else:
            out.append(word, style="dim grey50")
    return out


def render_intro(artist: str, title: str, duration: float) -> Panel:
    safe_title = title[:25] if title else "..."
    try:
        ascii_art = pyfiglet.figlet_format(safe_title, font="slant")
    except Exception:
        ascii_art = pyfiglet.figlet_format(safe_title)

    art = Text(ascii_art, style="bold magenta")

    info = Text(justify="center")
    info.append("🎤  ", style="bold")
    info.append(f"{artist}\n\n", style="bold cyan")
    info.append("⏱   ", style="bold")
    mins, secs = divmod(int(duration), 60)
    info.append(f"{mins}:{secs:02d}", style="dim")

    return Panel(
        Align.center(Group(Align.center(art), Text(""), info), vertical="middle"),
        title="[bold]♫ LetraMusica ♫[/bold]",
        border_style="magenta",
        padding=(2, 4),
    )


def render_frame(song: Song, current_time: float, t: float) -> Panel:
    current_idx = -1
    for i, line in enumerate(song.lyrics):
        if line.timestamp <= current_time:
            current_idx = i
        else:
            break

    rows = []
    for offset in range(-2, 3):
        idx = current_idx + offset
        if idx < 0 or idx >= len(song.lyrics):
            rows.append(Text(""))
            continue
        line = song.lyrics[idx]
        if offset == 0:
            if idx + 1 < len(song.lyrics):
                line_duration = song.lyrics[idx + 1].timestamp - line.timestamp
            else:
                line_duration = max(song.duration - line.timestamp, 1.0)
            elapsed_in_line = current_time - line.timestamp
            progress = max(0.0, min(elapsed_in_line / max(line_duration, 0.1), 1.0))
            rendered = render_karaoke_line(line.text, progress, t)
            rows.append(rendered)
        elif offset < 0:
            style = "grey50" if offset == -1 else "grey35"
            rows.append(Text(line.text, style=style, justify="center"))
        else:
            style = "grey50" if offset == 1 else "grey35"
            rows.append(Text(line.text, style=style, justify="center"))

    # Header
    header = Text(justify="center")
    header.append("♫  ", style=f"bold {GRADIENT[int(t * 2) % len(GRADIENT)]}")
    header.append(song.title, style="bold white")
    header.append("  ·  ", style="dim")
    header.append(song.artist, style="bold cyan")

    # Barra de progreso
    pct = current_time / song.duration if song.duration > 0 else 0
    bar_width = 50
    filled = int(pct * bar_width)
    bar = Text(justify="center")
    for i in range(bar_width):
        if i < filled:
            c = GRADIENT[int(i / bar_width * len(GRADIENT))]
            bar.append("━", style=f"bold {c}")
        else:
            bar.append("━", style="grey15")

    mins_cur, secs_cur = divmod(int(current_time), 60)
    mins_tot, secs_tot = divmod(int(song.duration), 60)
    time_text = Text(
        f"{mins_cur}:{secs_cur:02d} / {mins_tot}:{secs_tot:02d}",
        style="dim",
        justify="center",
    )

    spacer = Text("")
    content = Group(
        header,
        spacer,
        spacer,
        rows[0],
        rows[1],
        rows[2],
        spacer,
        rows[3],
        rows[4],
        spacer,
        spacer,
        bar,
        time_text,
    )

    border = GRADIENT[int(t) % len(GRADIENT)]
    return Panel(
        Padding(content, (1, 4)),
        border_style=border,
        title=f"[bold {GRADIENT[(int(t * 2) + 2) % len(GRADIENT)]}]♫ NOW PLAYING ♫[/bold {GRADIENT[(int(t * 2) + 2) % len(GRADIENT)]}]",
        subtitle="[dim]ctrl+c para salir[/dim]",
    )


# ---------- Reproduccion ----------

def show_intro(song: Song) -> None:
    console.clear()
    console.print(render_intro(song.artist, song.title, song.duration))
    for i in range(3, 0, -1):
        console.print(f"\n[dim]Iniciando en {i}…[/dim]", end="\r")
        time.sleep(1)


def play(song: Song) -> None:
    pygame.mixer.init()
    pygame.mixer.music.load(str(song.audio_path))
    pygame.mixer.music.play()

    start = time.monotonic()
    try:
        with Live(console=console, refresh_per_second=20, screen=True) as live:
            while pygame.mixer.music.get_busy():
                pos_ms = pygame.mixer.music.get_pos()
                if pos_ms < 0:
                    current = time.monotonic() - start
                else:
                    current = pos_ms / 1000.0
                if current > song.duration + 1:
                    break
                live.update(render_frame(song, current, time.monotonic() - start))
                time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        pygame.mixer.music.stop()
        pygame.mixer.quit()

    console.print("\n[bold magenta]♫ Gracias por escuchar ♫[/bold magenta]\n")


# ---------- Resolucion de audio ----------

def resolve_audio(args):
    if args.search:
        url = f"ytsearch1:{args.search}"
        return download_audio(url)

    src = args.source
    if is_url(src):
        return download_audio(src)

    path = Path(src)
    if not path.exists():
        console.print(f"[red]✗ No existe el archivo: {path}[/red]")
        sys.exit(1)

    metadata = {"title": path.stem, "uploader": "", "duration": 0}
    return path, metadata


def get_duration(audio_path: Path, metadata: dict) -> float:
    if metadata.get("duration"):
        return float(metadata["duration"])
    pygame.mixer.init()
    try:
        sound = pygame.mixer.Sound(str(audio_path))
        return sound.get_length()
    finally:
        pygame.mixer.quit()


# ---------- CLI ----------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="🎤 LetraMusica - Karaoke con estilo en consola",
        epilog="""Ejemplos:
  python player.py "https://youtube.com/watch?v=..."
  python player.py cancion.mp3
  python player.py cancion.mp3 --lrc letra.lrc
  python player.py --search "bad bunny monaco"
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("source", nargs="?", help="URL (YouTube, etc.) o ruta MP3")
    parser.add_argument("--lrc", help="Archivo .lrc con letra sincronizada")
    parser.add_argument("--search", help="Buscar en YouTube por texto")
    parser.add_argument("--artist", help="Override del artista")
    parser.add_argument("--title", help="Override del titulo")

    args = parser.parse_args()
    if not args.source and not args.search:
        parser.print_help()
        sys.exit(1)

    ensure_cache()

    audio_path, metadata = resolve_audio(args)
    artist, title = parse_artist_title(metadata)
    if args.artist:
        artist = args.artist
    if args.title:
        title = args.title

    duration = get_duration(audio_path, metadata)

    if args.lrc:
        lyrics = parse_lrc(Path(args.lrc).read_text(encoding="utf-8"))
    else:
        lyrics = fetch_lyrics(artist, title, duration)

    if not lyrics:
        console.print(
            f"\n[yellow]⚠ No se encontro letra sincronizada para '{title}' de '{artist}'.[/yellow]"
        )
        console.print("[dim]Opciones:[/dim]")
        console.print("[dim]  • Busca un .lrc en https://lrclib.net y usa --lrc archivo.lrc[/dim]")
        console.print("[dim]  • Pasa --artist y --title manuales para mejorar la busqueda[/dim]\n")
        sys.exit(1)

    song = Song(title=title, artist=artist, duration=duration, audio_path=audio_path, lyrics=lyrics)
    show_intro(song)
    play(song)


if __name__ == "__main__":
    main()
