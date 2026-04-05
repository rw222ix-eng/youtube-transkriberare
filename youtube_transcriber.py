"""
YouTube Transcriber v4.0
Ladda ner, transkribera, forhandsgranska och exportera till PDF.
yt-dlp + faster-whisper (KBLab/kb-whisper-large) + Ollama/Qwen2.5
"""

import sys
import os
import threading
import time
import subprocess
import re
import json
import tempfile
import urllib.request
import urllib.error
from pathlib import Path
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

import customtkinter as ctk
from tkinter import filedialog, messagebox
import tkinter as tk

import yt_dlp
from faster_whisper import WhisperModel
import cv2
from PIL import Image, ImageTk
from fpdf import FPDF

os.environ["PATH"] = os.path.dirname(os.path.abspath(__file__)) + os.pathsep + os.environ.get("PATH", "")
try:
    import mpv as mpv_module
    HAS_MPV = True
except OSError:
    HAS_MPV = False


# ─── Konstanter ───────────────────────────────────────────────────────────────

APP_NAME = "YouTube Transcriber"
APP_VERSION = "4.0"
DEFAULT_MODEL = "KBLab/kb-whisper-large"
MODEL_CACHE = Path.home() / ".cache" / "youtube_transcriber" / "models"
DEFAULT_OUTPUT = Path.home() / "Videos" / "YouTubeTranscriber"

SUPPORTED_VIDEO_EXT = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv", ".ts", ".m4v", ".3gp", ".mpg", ".mpeg", ".vob", ".mts", ".m2ts"}
SUPPORTED_AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".wma", ".aac", ".opus", ".aiff", ".aif", ".wv", ".ape", ".mka", ".ac3", ".dts", ".amr", ".au", ".ra", ".spx", ".caf", ".oga", ".mp2"}
SUPPORTED_EXTENSIONS = SUPPORTED_VIDEO_EXT | SUPPORTED_AUDIO_EXT

OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3.5:9b"


QUALITY_PRESETS = {
    "Max kvalitet (8K/4K + b\u00e4sta ljud)": {
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mkv",
    },
    "4K HDR AV1 (om tillg\u00e4ngligt)": {
        "format": "bestvideo[vcodec^=av01][height<=2160]+bestaudio/bestvideo[height<=2160]+bestaudio/best",
        "merge_output_format": "mkv",
    },
    "1080p (snabbare nedladdning)": {
        "format": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
        "merge_output_format": "mkv",
    },
    "720p (liten fil)": {
        "format": "bestvideo[height<=720]+bestaudio/best[height<=720]",
        "merge_output_format": "mp4",
    },
    "Bara ljud (MP3)": {
        "format": "bestaudio/best",
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "320"}],
    },
}

COMPUTE_TYPES = {
    "GPU Balanserad - 30x realtid, 99% kvalitet [Rekommenderad]": ("cuda", "float16"),
    "GPU Snabbast - 50x realtid, 97% kvalitet": ("cuda", "int8_float16"),
}

# Short display names for dropdowns
QUALITY_SHORT = {
    "Max kvalitet (8K/4K + bästa ljud)": "Max (8K/4K)",
    "4K HDR AV1 (om tillgängligt)": "4K HDR AV1",
    "1080p (snabbare nedladdning)": "1080p",
    "720p (liten fil)": "720p",
    "Bara ljud (MP3)": "Bara ljud",
}
COMPUTE_SHORT = {
    "GPU Balanserad - 30x realtid, 99% kvalitet [Rekommenderad]": "GPU Balanserad (30x)",
    "GPU Snabbast - 50x realtid, 97% kvalitet": "GPU Snabb (50x)",
}

CORRECTION_SYSTEM_PROMPT = """\
Du ar en svensk korrekturlasare for automatiskt transkriberat tal.

REGLER (folj dessa EXAKT):
1. Ratta BARA uppenbara felstavningar och horfel (t.ex. "dne" -> "den", "intresant" -> "intressant").
2. Lagg till skiljetecken (punkt, komma, fragetecken) dar det tydligt behovs.
3. ANDRA ALDRIG betydelsen. Om du ar osaker, lamna texten som den ar.
4. LAGG INTE TILL ord som inte finns i originalet.
5. TA INTE BORT ord som finns i originalet.
6. ANDRA INTE ordfoljden.
7. ANDRA INTE talsprak till skriftsprak (behall "dom" om talaren sa "dom", behall "nat" om talaren sa "nat").
8. Svara ENBART med den korrigerade texten, inget annat.
9. Varje rad i din output motsvarar en rad i input. Returnera EXAKT lika manga rader som du fick."""

CORRECTION_USER_TEMPLATE = """\
Korrigera foljande transkribering. Andra sa lite som mojligt. Behall exakt samma betydelse.

TRANSKRIBERING:
{text}"""


# --- UI Theme Constants ---
BG_APP = "#0f0f14"
BG_CARD = "#111118"
BG_CARD_BORDER = "#1a1a25"
BG_INPUT = "#0f0f14"
BG_INPUT_BORDER = "#222233"
BG_GHOST = "#1c1c23"
BG_TAB_ACTIVE = "#191a30"
BG_TAB_INACTIVE = "#171720"
BG_HOVER = "#1f1f27"

ACCENT = "#6366f1"
ACCENT_LIGHT = "#818cf8"
ACCENT_HOVER = "#4f46e5"
ACCENT_RED = "#dc2626"

TEXT_PRIMARY = "#e8e8ed"
TEXT_SECONDARY = "#888888"
TEXT_LABEL = "#555555"
TEXT_VALUE = "#c8c8d0"
TEXT_SUCCESS = "#4ade80"

FONT_TITLE = 48
FONT_TAB = 28
FONT_LABEL = 22
FONT_VALUE = 28
FONT_CTA = 32
FONT_STATUS = 24
FONT_INPUT = 26
FONT_TIMESTAMP = 28
FONT_SUBTITLE = 32
FONT_TRANSCRIPT = 24
FONT_BUTTON = 28

CARD_RADIUS = 12
INPUT_RADIUS = 10
BTN_RADIUS = 8
CARD_PAD = 20
OUTER_PAD = 24
BTN_HEIGHT = 56
SUBTITLE_LINGER = 1.5  # Sekunder extra som undertext visas efter sin sluttid

# ─── SRT-hantering ────────────────────────────────────────────────────────────

# --- Custom Dropdown Widget ---

class CustomDropdown(ctk.CTkFrame):
    """A large, responsive dropdown with big clickable option buttons."""

    def __init__(self, parent, variable, values, font_size=FONT_STATUS,
                 display_map=None, on_change=None, **kwargs):
        super().__init__(parent, fg_color="transparent")
        self._variable = variable
        self._values = values
        self._display_map = display_map or {}
        self._on_change = on_change
        self._is_open = False

        # Header button (shows current value + arrow)
        self._header = ctk.CTkButton(
            self, text=self._get_display_text(),
            font=ctk.CTkFont(size=font_size),
            height=50, corner_radius=BTN_RADIUS,
            fg_color=BG_INPUT, hover_color=BG_HOVER,
            border_color=BG_INPUT_BORDER, border_width=1,
            text_color=TEXT_VALUE, anchor="w",
            command=self._toggle)
        self._header.pack(fill="x")

        # Arrow indicator on right side
        self._arrow = ctk.CTkLabel(
            self._header, text="\u25be", font=ctk.CTkFont(size=font_size),
            text_color=TEXT_LABEL, fg_color="transparent")
        self._arrow.place(relx=0.95, rely=0.5, anchor="e")

        # Options frame (hidden by default)
        self._options_frame = ctk.CTkFrame(
            self, fg_color=BG_CARD, border_color=ACCENT,
            border_width=1, corner_radius=BTN_RADIUS)

        # Build option buttons with short display names
        for val in values:
            short = self._display_map.get(val, val)
            btn = ctk.CTkButton(
                self._options_frame, text=short,
                font=ctk.CTkFont(size=font_size),
                height=46, corner_radius=4,
                fg_color="transparent", hover_color=BG_TAB_ACTIVE,
                text_color=TEXT_VALUE, anchor="w",
                command=lambda v=val: self._select(v))
            btn.pack(fill="x", padx=4, pady=2)

    def _get_display_text(self):
        val = self._variable.get()
        return self._display_map.get(val, val)

    def _toggle(self):
        if self._is_open:
            self._close()
        else:
            self._open()

    def _open(self):
        self._options_frame.pack(fill="x", pady=(4, 0))
        self._is_open = True
        self._arrow.configure(text="\u25b4")
        self._header.configure(border_color=ACCENT)

    def _close(self):
        self._options_frame.pack_forget()
        self._is_open = False
        self._arrow.configure(text="\u25be")
        self._header.configure(border_color=BG_INPUT_BORDER)

    def _select(self, value):
        self._variable.set(value)
        self._header.configure(text=self._get_display_text())
        self._close()
        if self._on_change:
            self._on_change(value)


# --- SRT-hantering ---

def format_timestamp_srt(seconds: float) -> str:
    total_seconds = int(seconds)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    secs = total_seconds % 60
    millis = int((seconds - int(seconds)) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def srt_timestamp_to_seconds(ts: str) -> float:
    """Konverterar '00:01:23,456' till sekunder."""
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])


def segments_to_srt(segments: list[dict], extend_end: float = 1.5) -> str:
    lines = []
    for i, seg in enumerate(segments, 1):
        start = seg["start"]
        end = seg["end"] + extend_end
        # Don't overlap with next segment
        if i < len(segments):
            next_start = segments[i]["start"]
            end = min(end, next_start)
        start_ts = format_timestamp_srt(start)
        end_ts = format_timestamp_srt(end)
        text = seg["text"].strip()
        lines.append(f"{i}\n{start_ts} --> {end_ts}\n{text}\n")
    return "\n".join(lines)


def parse_srt_file(srt_path: Path) -> list[dict]:
    """Parsar en SRT-fil till lista av {start, end, text} i sekunder."""
    text = srt_path.read_text(encoding="utf-8")
    blocks = re.split(r"\n\n+", text.strip())
    segments = []
    for block in blocks:
        lines = block.strip().split("\n")
        if len(lines) >= 3:
            ts_match = re.match(r"(.+?)\s*-->\s*(.+)", lines[1])
            if ts_match:
                start = srt_timestamp_to_seconds(ts_match.group(1))
                end = srt_timestamp_to_seconds(ts_match.group(2))
                seg_text = "\n".join(lines[2:])
                segments.append({"start": start, "end": end, "text": seg_text})
    return segments


def format_time_display(seconds: float) -> str:
    """Formaterar sekunder till MM:SS for visning."""
    m = int(seconds) // 60
    s = int(seconds) % 60
    return f"{m:02d}:{s:02d}"


# ─── Ollama-klient ────────────────────────────────────────────────────────────

def ollama_is_available(base_url: str = OLLAMA_URL) -> bool:
    try:
        req = urllib.request.Request(f"{base_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=3) as resp:
            return resp.status == 200
    except Exception:
        return False


def ollama_has_model(model: str, base_url: str = OLLAMA_URL) -> bool:
    try:
        req = urllib.request.Request(f"{base_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
            names = [m.get("name", "") for m in data.get("models", [])]
            return any(model in n for n in names)
    except Exception:
        return False


def ollama_generate(prompt: str, system: str, model: str = OLLAMA_MODEL,
                    base_url: str = OLLAMA_URL) -> str:
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "think": False,
        "options": {"temperature": 0.1, "top_p": 0.9, "num_predict": 4096, "num_ctx": 2048},
    }, ensure_ascii=True)
    result = subprocess.run(
        ["curl", "-s", "-m", "180", f"{base_url}/api/chat",
         "-H", "Content-Type: application/json", "-d", "@-"],
        input=payload.encode("utf-8"),
        capture_output=True, timeout=200,
        creationflags=0x08000000,  # CREATE_NO_WINDOW
    )
    data = json.loads(result.stdout.decode("utf-8"))
    msg = data.get("message", {})
    return msg.get("content", "").strip()


# ─── PDF-export ───────────────────────────────────────────────────────────────

class TranscriptPDF(FPDF):
    """PDF med snapshot-bild + transkription."""

    def __init__(self, title: str):
        super().__init__()
        self.doc_title = title
        font_dir = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
        dejavu_path = font_dir / "DejaVuSans.ttf"
        dejavu_bold_path = font_dir / "DejaVuSans-Bold.ttf"
        if dejavu_path.exists():
            self.add_font("DejaVu", "", str(dejavu_path), uni=True)
            self.add_font("DejaVu", "B", str(dejavu_bold_path), uni=True)
            self._font_name = "DejaVu"
        else:
            arial_path = Path("C:/Windows/Fonts/arial.ttf")
            arial_bold = Path("C:/Windows/Fonts/arialbd.ttf")
            if arial_path.exists():
                self.add_font("Arial2", "", str(arial_path), uni=True)
                self.add_font("Arial2", "B", str(arial_bold), uni=True)
                self._font_name = "Arial2"
            else:
                self._font_name = "Helvetica"

    def header(self):
        self.set_font(self._font_name, "B", 14)
        self.cell(0, 10, self.doc_title, ln=True, align="C")
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_font(self._font_name, "", 8)
        self.set_text_color(128)
        self.cell(0, 10, f"Sida {self.page_no()}/{{nb}}", align="C")


def export_pdf(video_title: str, snapshot_paths: list[Path],
               segments: list[dict], output_path: Path):
    """Skapar en PDF med snapshot-bilder och transkription."""
    pdf = TranscriptPDF(video_title)
    pdf.alias_nb_pages()
    pdf.add_page()
    fn = pdf._font_name
    page_w = pdf.w - pdf.l_margin - pdf.r_margin

    for i, snap_path in enumerate(snapshot_paths):
        if not snap_path.exists():
            continue
        img = Image.open(snap_path)
        img_w, img_h = img.size
        display_w = page_w
        display_h = (img_h / img_w) * display_w
        max_h = 100 if len(snapshot_paths) > 2 else 120
        if display_h > max_h:
            display_h = max_h
            display_w = (img_w / img_h) * display_h
        if pdf.get_y() + display_h + 15 > pdf.h - pdf.b_margin:
            pdf.add_page()
        pdf.set_font(fn, "B", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 5, f"Bild {i + 1} av {len(snapshot_paths)}", ln=True)
        pdf.set_text_color(0)
        x_offset = pdf.l_margin + (page_w - display_w) / 2
        pdf.image(str(snap_path), x=x_offset, y=pdf.get_y(),
                  w=display_w, h=display_h)
        pdf.ln(display_h + 5)

    pdf.set_draw_color(200)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(5)

    pdf.set_font(fn, "B", 11)
    pdf.cell(0, 8, "Transkription", ln=True)
    pdf.ln(2)

    for seg in segments:
        start_str = format_time_display(seg["start"])
        end_str = format_time_display(seg["end"])
        text = seg["text"].strip()
        pdf.set_font(fn, "B", 9)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 5, f"[{start_str} - {end_str}]", ln=True)
        pdf.set_font(fn, "", 10)
        pdf.set_text_color(0)
        pdf.multi_cell(0, 5, text)
        pdf.ln(2)

    pdf.output(str(output_path))


# ─── Huvudapplikation ────────────────────────────────────────────────────────

class YouTubeTranscriberApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")

        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.minsize(1200, 800)
        self.state("zoomed")
        self.configure(fg_color=BG_APP)

        self.whisper_model = None
        self.is_running = False

        # Preview state
        self.player = None
        self._lingered_srt_path = None
        self.preview_segments = []
        self.snapshots = []
        self.selected_time = 0.0
        self._preview_video_path = None
        self._preview_srt_path = None
        self.fps = 25.0
        self.total_frames = 0
        self.duration = 0
        self._log_expanded = False
        self._active_tab = "download"

        self._build_ui()
        self._check_ollama_status()

    # ── UI ────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=BG_APP, height=80)
        header.pack(fill="x", padx=OUTER_PAD, pady=(15, 5))
        header.pack_propagate(False)

        ctk.CTkLabel(header, text="YouTube Transcriber",
                     font=ctk.CTkFont(size=FONT_TITLE, weight="bold"),
                     text_color=TEXT_PRIMARY).pack(side="left", pady=10)

        tab_frame = ctk.CTkFrame(header, fg_color="transparent")
        tab_frame.pack(side="right", pady=10)

        self.tab_btn_download = ctk.CTkButton(
            tab_frame, text="Transkribera", width=160, height=44,
            corner_radius=22, font=ctk.CTkFont(size=FONT_TAB),
            fg_color=BG_TAB_ACTIVE, text_color=ACCENT_LIGHT,
            hover_color=BG_HOVER,
            command=lambda: self._switch_tab("download"))
        self.tab_btn_download.pack(side="left", padx=(0, 8))

        self.tab_btn_preview = ctk.CTkButton(
            tab_frame, text="Granska", width=130, height=44,
            corner_radius=22, font=ctk.CTkFont(size=FONT_TAB),
            fg_color=BG_TAB_INACTIVE, text_color=TEXT_LABEL,
            hover_color=BG_HOVER,
            command=lambda: self._switch_tab("preview"))
        self.tab_btn_preview.pack(side="left")

        self.download_frame = ctk.CTkFrame(self, fg_color=BG_APP)
        self.preview_frame = ctk.CTkFrame(self, fg_color=BG_APP)

        self.tab_download = self.download_frame
        self.tab_preview = self.preview_frame
        self._build_download_tab()
        self._build_preview_tab()

        self.download_frame.pack(fill="both", expand=True, padx=0, pady=0)
        self._active_tab = "download"

        self._setup_keyboard_shortcuts()

    def _switch_tab(self, name):
        if name == self._active_tab:
            return
        if name == "download":
            self.preview_frame.pack_forget()
            self.download_frame.pack(fill="both", expand=True, padx=0, pady=0)
            self.tab_btn_download.configure(fg_color=BG_TAB_ACTIVE, text_color=ACCENT_LIGHT)
            self.tab_btn_preview.configure(fg_color=BG_TAB_INACTIVE, text_color=TEXT_LABEL)
        else:
            self.download_frame.pack_forget()
            self.preview_frame.pack(fill="both", expand=True, padx=0, pady=0)
            self.tab_btn_preview.configure(fg_color=BG_TAB_ACTIVE, text_color=ACCENT_LIGHT)
            self.tab_btn_download.configure(fg_color=BG_TAB_INACTIVE, text_color=TEXT_LABEL)
        self._active_tab = name

    def _setup_keyboard_shortcuts(self):
        self.bind("<Left>", lambda e: self._pv_step_frames(-1))
        self.bind("<Right>", lambda e: self._pv_step_frames(1))
        self.bind("<Shift-Left>", lambda e: self._pv_step_seconds(-1))
        self.bind("<Shift-Right>", lambda e: self._pv_step_seconds(1))
        self.bind("<Control-Left>", lambda e: self._pv_step_seconds(-10))
        self.bind("<Control-Right>", lambda e: self._pv_step_seconds(10))

    def _build_download_tab(self):
        tab = self.tab_download

        main_scroll = ctk.CTkScrollableFrame(tab, fg_color=BG_APP)
        main_scroll.pack(fill="both", expand=True, padx=0, pady=0)

        # -- URL Card --
        url_card = ctk.CTkFrame(main_scroll, fg_color=BG_CARD,
                                 border_color=BG_CARD_BORDER, border_width=1,
                                 corner_radius=CARD_RADIUS)
        url_card.pack(fill="x", padx=OUTER_PAD, pady=(OUTER_PAD, 12))

        ctk.CTkLabel(url_card, text="Klistra in YouTube-länk eller välj filer",
                     font=ctk.CTkFont(size=FONT_INPUT), text_color=TEXT_LABEL
                     ).pack(anchor="w", padx=CARD_PAD, pady=(CARD_PAD, 6))

        self.url_entry = ctk.CTkTextbox(
            url_card, height=80, font=ctk.CTkFont(size=FONT_INPUT),
            fg_color=BG_INPUT, border_color=BG_INPUT_BORDER, border_width=1,
            corner_radius=INPUT_RADIUS, text_color=TEXT_PRIMARY)
        self.url_entry.pack(fill="x", padx=CARD_PAD, pady=(0, 8))

        btn_row = ctk.CTkFrame(url_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=CARD_PAD, pady=(0, CARD_PAD))
        ctk.CTkButton(btn_row, text="Klistra in", width=130, height=40,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_STATUS),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=self._paste_clipboard).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_row, text="Välj filer...", width=140, height=40,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_STATUS),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=self._browse_local_files).pack(side="left")

        # -- Settings Cards Row --
        cards_row = ctk.CTkFrame(main_scroll, fg_color="transparent")
        cards_row.pack(fill="x", padx=OUTER_PAD, pady=(0, 12))
        cards_row.columnconfigure((0, 1, 2), weight=1, uniform="card")

        # Quality card
        self._quality_card = self._build_setting_card(
            cards_row, "KVALITET",
            list(QUALITY_PRESETS.keys())[0], "quality")
        self._quality_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        # Compute card
        self._compute_card = self._build_setting_card(
            cards_row, "BERÄKNING",
            list(COMPUTE_TYPES.keys())[0], "compute")
        self._compute_card.grid(row=0, column=1, sticky="nsew", padx=4)

        # AI correction card
        self._ai_card = self._build_setting_card(
            cards_row, "AI-KORRIGERING",
            OLLAMA_MODEL, "ai")
        self._ai_card.grid(row=0, column=2, sticky="nsew", padx=(8, 0))


        # -- CTA Button --
        self.start_btn = ctk.CTkButton(
            main_scroll, text="Starta transkribering",
            font=ctk.CTkFont(size=FONT_CTA, weight="bold"),
            height=BTN_HEIGHT, corner_radius=INPUT_RADIUS,
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="white", command=self._start)
        self.start_btn.pack(fill="x", padx=OUTER_PAD, pady=(0, 12))

        # -- Output Path Card --
        out_card = ctk.CTkFrame(main_scroll, fg_color=BG_CARD,
                                 border_color=BG_CARD_BORDER, border_width=1,
                                 corner_radius=CARD_RADIUS)
        out_card.pack(fill="x", padx=OUTER_PAD, pady=(0, 12))

        ctk.CTkLabel(out_card, text="SPARA TILL",
                     font=ctk.CTkFont(size=FONT_LABEL),
                     text_color=TEXT_LABEL).pack(anchor="w", padx=CARD_PAD, pady=(CARD_PAD, 6))

        out_row = ctk.CTkFrame(out_card, fg_color="transparent")
        out_row.pack(fill="x", padx=CARD_PAD, pady=(0, CARD_PAD))
        self.output_var = ctk.StringVar(value=str(DEFAULT_OUTPUT))
        ctk.CTkEntry(out_row, textvariable=self.output_var,
                     font=ctk.CTkFont(size=FONT_STATUS),
                     fg_color=BG_INPUT, border_color=BG_INPUT_BORDER,
                     border_width=1, corner_radius=INPUT_RADIUS,
                     text_color=TEXT_VALUE).pack(side="left", fill="x", expand=True)
        ctk.CTkButton(out_row, text="Bläddra...", width=120, height=40,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_STATUS),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=self._browse_output).pack(side="left", padx=(8, 0))

        # -- Status Bar --
        status_card = ctk.CTkFrame(main_scroll, fg_color=BG_CARD,
                                    border_color=BG_CARD_BORDER, border_width=1,
                                    corner_radius=CARD_RADIUS)
        status_card.pack(fill="x", padx=OUTER_PAD, pady=(0, OUTER_PAD))

        status_top = ctk.CTkFrame(status_card, fg_color="transparent")
        status_top.pack(fill="x", padx=CARD_PAD, pady=(CARD_PAD, 6))

        self.status_label = ctk.CTkLabel(
            status_top, text="Redo.",
            font=ctk.CTkFont(size=FONT_STATUS), text_color=TEXT_SECONDARY,
            anchor="w")
        self.status_label.pack(side="left", fill="x", expand=True)

        self.log_toggle_btn = ctk.CTkButton(
            status_top, text="Logg", width=80, height=36,
            corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_STATUS),
            fg_color="transparent", hover_color=BG_HOVER,
            text_color=TEXT_LABEL, command=self._toggle_log)
        self.log_toggle_btn.pack(side="right")

        self.progress_bar = ctk.CTkProgressBar(
            status_card, progress_color=ACCENT, fg_color=BG_INPUT_BORDER,
            height=4, corner_radius=2)
        self.progress_bar.pack(fill="x", padx=CARD_PAD, pady=(0, 4))
        self.progress_bar.set(0)

        # Log box (hidden by default)
        self.log_box = ctk.CTkTextbox(
            status_card, height=250,
            font=ctk.CTkFont(family="Consolas", size=FONT_STATUS),
            fg_color=BG_INPUT, text_color=TEXT_SECONDARY,
            border_color=BG_INPUT_BORDER, border_width=1,
            corner_radius=INPUT_RADIUS, state="disabled")
        # Not packed yet - shown via _toggle_log()

        # transcribe_var has no checkbox anymore (always on per spec)
        self.transcribe_var = ctk.BooleanVar(value=True)
        # NOTE: subtitle_embed_var, keep_audio_var, llm_correct_var, ollama_model_var
        # are created inside _build_setting_card() - do NOT duplicate here

    def _build_setting_card(self, parent, label_text, default_value, card_type):
        card = ctk.CTkFrame(parent, fg_color=BG_CARD,
                             border_color=BG_CARD_BORDER, border_width=1,
                             corner_radius=CARD_RADIUS)

        # Label
        ctk.CTkLabel(card, text=label_text,
                     font=ctk.CTkFont(size=FONT_LABEL),
                     text_color=TEXT_LABEL).pack(anchor="w", padx=CARD_PAD, pady=(CARD_PAD, 6))

        if card_type == "quality":
            self.quality_var = ctk.StringVar(value=default_value)
            CustomDropdown(card, variable=self.quality_var,
                          values=list(QUALITY_PRESETS.keys()),
                          display_map=QUALITY_SHORT
                          ).pack(fill="x", padx=CARD_PAD, pady=(0, 8))
            self.subtitle_embed_var = ctk.BooleanVar(value=False)
            ctk.CTkCheckBox(card, text="Undertext i video",
                            variable=self.subtitle_embed_var,
                            font=ctk.CTkFont(size=20),
                            text_color=TEXT_SECONDARY,
                            command=self._update_subtitle_options
                            ).pack(anchor="w", padx=CARD_PAD, pady=(0, 4))

            # Branching sub-options (hidden by default, shown when main checkbox is on)
            self._sub_options_frame = ctk.CTkFrame(card, fg_color="transparent")
            # Not packed yet — shown/hidden by _update_subtitle_options

            # Branch line + sub-checkboxes
            branch_inner = ctk.CTkFrame(self._sub_options_frame, fg_color="transparent")
            branch_inner.pack(fill="x", padx=(CARD_PAD + 6, CARD_PAD), pady=(0, 0))

            # Vertical branch line
            branch_line = ctk.CTkFrame(branch_inner, width=2, fg_color=ACCENT, corner_radius=1)
            branch_line.pack(side="left", fill="y", padx=(0, 10), pady=(0, 4))

            sub_col = ctk.CTkFrame(branch_inner, fg_color="transparent")
            sub_col.pack(side="left", fill="x", expand=True)

            self.subtitle_bg_var = ctk.BooleanVar(value=False)
            ctk.CTkCheckBox(
                sub_col, text="Svart bakgrund",
                variable=self.subtitle_bg_var,
                font=ctk.CTkFont(size=18),
                text_color=TEXT_SECONDARY
            ).pack(anchor="w", pady=(2, 1))
            ctk.CTkLabel(
                sub_col, text="MKV: ASS-styling · Hard-burn: alla format",
                font=ctk.CTkFont(size=13),
                text_color=TEXT_LABEL
            ).pack(anchor="w", padx=(26, 0), pady=(0, 6))

            self.subtitle_burn_var = ctk.BooleanVar(value=False)
            ctk.CTkCheckBox(
                sub_col, text="Bränn in (permanent)",
                variable=self.subtitle_burn_var,
                font=ctk.CTkFont(size=18),
                text_color=TEXT_SECONDARY
            ).pack(anchor="w", pady=(0, 1))
            ctk.CTkLabel(
                sub_col, text="Texten kodas in i videobilden · Långsammare",
                font=ctk.CTkFont(size=13),
                text_color=TEXT_LABEL
            ).pack(anchor="w", padx=(26, 0), pady=(0, 4))
            self.keep_audio_var = ctk.BooleanVar(value=False)
            self._keep_audio_cb = ctk.CTkCheckBox(
                card, text="Separat ljud",
                variable=self.keep_audio_var,
                font=ctk.CTkFont(size=20),
                text_color=TEXT_SECONDARY)
            self._keep_audio_cb.pack(anchor="w", padx=CARD_PAD, pady=(0, CARD_PAD))

        elif card_type == "compute":
            self.compute_var = ctk.StringVar(value=default_value)
            CustomDropdown(card, variable=self.compute_var,
                          values=list(COMPUTE_TYPES.keys()),
                          display_map=COMPUTE_SHORT
                          ).pack(fill="x", padx=CARD_PAD, pady=(0, CARD_PAD))

        elif card_type == "ai":
            # Status dot + switch
            ai_row = ctk.CTkFrame(card, fg_color="transparent")
            ai_row.pack(fill="x", padx=CARD_PAD, pady=(0, 8))

            dot = ctk.CTkFrame(ai_row, width=12, height=12,
                                corner_radius=6, fg_color=TEXT_SUCCESS)
            dot.pack(side="left", padx=(0, 8))
            self._ai_dot = dot

            self.llm_correct_var = ctk.BooleanVar(value=True)
            ctk.CTkSwitch(ai_row, text="Aktiv",
                          variable=self.llm_correct_var,
                          width=48, height=24,
                          font=ctk.CTkFont(size=20),
                          text_color=TEXT_SECONDARY,
                          progress_color=ACCENT
                          ).pack(side="left", padx=(0, 10))

            # Model dropdown
            self.ollama_model_var = ctk.StringVar(value=OLLAMA_MODEL)
            CustomDropdown(card, variable=self.ollama_model_var,
                          values=["qwen3.5:9b", "qwen3.5:latest", "qwen3:8b", "qwen3:14b", "qwen2.5:14b"]
                          ).pack(fill="x", padx=CARD_PAD, pady=(0, 8))

            self.ollama_status_label = ctk.CTkLabel(
                card, text="", font=ctk.CTkFont(size=20),
                text_color=TEXT_SECONDARY)
            self.ollama_status_label.pack(anchor="w", padx=CARD_PAD, pady=(0, CARD_PAD))

        return card

    def _update_subtitle_options(self):
        """Visar/döljer förgrenade undertextalternativ."""
        if self.subtitle_embed_var.get():
            self._sub_options_frame.pack(fill="x", pady=(0, 4),
                                          before=self._keep_audio_cb)
        else:
            self.subtitle_bg_var.set(False)
            self.subtitle_burn_var.set(False)
            self._sub_options_frame.pack_forget()

    def _toggle_log(self):
        if self._log_expanded:
            self.log_box.pack_forget()
            self._log_expanded = False
            self.log_toggle_btn.configure(text="Logg")
        else:
            self.log_box.pack(fill="both", expand=True, padx=CARD_PAD, pady=(0, CARD_PAD))
            self._log_expanded = True
            self.log_toggle_btn.configure(text="Logg (dölj)")

    def _build_preview_tab(self):
        tab = self.tab_preview

        # -- Video load button (top right, subtle) --
        load_bar = ctk.CTkFrame(tab, fg_color="transparent", height=44)
        load_bar.pack(fill="x", padx=OUTER_PAD, pady=(8, 4))

        self.preview_file_label = ctk.CTkLabel(
            load_bar, text="Ingen video laddad",
            font=ctk.CTkFont(size=FONT_STATUS), text_color=TEXT_LABEL, anchor="w")
        self.preview_file_label.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(load_bar, text="Välj video...", width=160, height=44,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_STATUS),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=self._load_preview_video).pack(side="right")

        # -- Video Canvas --
        video_frame = ctk.CTkFrame(tab, fg_color=BG_CARD,
                                    border_color=BG_CARD_BORDER, border_width=1,
                                    corner_radius=CARD_RADIUS)
        video_frame.pack(fill="both", expand=True, padx=OUTER_PAD, pady=(0, 8))

        self._mpv_frame = tk.Frame(video_frame, bg="black")
        self._mpv_frame.pack(fill="both", expand=True, padx=4, pady=4)
        self._mpv_frame.bind("<Button-1>", lambda e: self._load_preview_video()
                              if not self.player else None)

        # -- Timeline --
        slider_frame = ctk.CTkFrame(tab, fg_color="transparent")
        slider_frame.pack(fill="x", padx=OUTER_PAD, pady=(0, 4))

        self.pv_time_left = ctk.CTkLabel(
            slider_frame, text="00:00",
            font=ctk.CTkFont(size=FONT_TIMESTAMP, family="Consolas"),
            text_color=TEXT_SECONDARY)
        self.pv_time_left.pack(side="left")

        self.pv_slider = ctk.CTkSlider(
            slider_frame, from_=0, to=1, number_of_steps=1000,
            progress_color=ACCENT, fg_color=BG_INPUT_BORDER,
            button_color=ACCENT, button_hover_color=ACCENT_HOVER,
            height=16, command=self._pv_on_slider)
        self.pv_slider.pack(side="left", fill="x", expand=True, padx=12)
        self.pv_slider.set(0)

        self.pv_time_right = ctk.CTkLabel(
            slider_frame, text="00:00",
            font=ctk.CTkFont(size=FONT_TIMESTAMP, family="Consolas"),
            text_color=TEXT_SECONDARY)
        self.pv_time_right.pack(side="left")

        # -- Transport Bar --
        transport = ctk.CTkFrame(tab, fg_color=BG_CARD,
                                  border_color=BG_CARD_BORDER, border_width=1,
                                  corner_radius=CARD_RADIUS, height=70)
        transport.pack(fill="x", padx=OUTER_PAD, pady=(0, 8))
        transport.pack_propagate(False)

        inner_transport = ctk.CTkFrame(transport, fg_color="transparent")
        inner_transport.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkButton(inner_transport, text="<<", width=60, height=48,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_BUTTON),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=lambda: self._pv_step_seconds(-10)).pack(side="left", padx=4)

        ctk.CTkButton(inner_transport, text="<", width=50, height=48,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_BUTTON),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=lambda: self._pv_step_seconds(-1)).pack(side="left", padx=4)

        self.play_btn = ctk.CTkButton(
            inner_transport, text="▶", width=BTN_HEIGHT, height=BTN_HEIGHT,
            corner_radius=28, font=ctk.CTkFont(size=FONT_CTA),
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            text_color="white", command=self._pv_play_pause)
        self.play_btn.pack(side="left", padx=8)

        ctk.CTkButton(inner_transport, text=">", width=50, height=48,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_BUTTON),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=lambda: self._pv_step_seconds(1)).pack(side="left", padx=4)

        ctk.CTkButton(inner_transport, text=">>", width=60, height=48,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_BUTTON),
                      fg_color=BG_GHOST, hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=lambda: self._pv_step_seconds(10)).pack(side="left", padx=4)

        # Snapshot button (right side of transport)
        self.snapshot_btn = ctk.CTkButton(
            transport, text="Snapshot", width=130, height=44,
            corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_STATUS),
            fg_color="transparent", border_color=ACCENT, border_width=1,
            hover_color=BG_HOVER, text_color=ACCENT_LIGHT,
            command=self._pv_take_snapshot)
        self.snapshot_btn.place(relx=0.95, rely=0.5, anchor="e")

        # -- Subtitle display label (replaces old pv_current_seg) --
        # We still keep this as a fallback; the overlay is drawn on canvas
        self.pv_current_seg = ctk.CTkLabel(
            tab, text="", font=ctk.CTkFont(size=FONT_SUBTITLE, weight="bold"),
            text_color=TEXT_PRIMARY, wraplength=1200, justify="left", anchor="w")
        # Don't pack - overlay on canvas is used instead. Keep for compatibility.

        # -- Bottom Section: Snapshots + Transcript --
        bottom = ctk.CTkFrame(tab, fg_color=BG_CARD,
                               border_color=BG_CARD_BORDER, border_width=1,
                               corner_radius=CARD_RADIUS)
        bottom.pack(fill="both", expand=False, padx=OUTER_PAD, pady=(0, 8), ipady=8)
        bottom.columnconfigure(0, weight=2)
        bottom.columnconfigure(1, weight=3)
        bottom.rowconfigure(0, weight=1)

        # Snapshots (left)
        snap_frame = ctk.CTkFrame(bottom, fg_color="transparent")
        snap_frame.grid(row=0, column=0, sticky="nsew", padx=(CARD_PAD, 8), pady=CARD_PAD)

        snap_header = ctk.CTkFrame(snap_frame, fg_color="transparent")
        snap_header.pack(fill="x")

        ctk.CTkLabel(snap_header, text="SNAPSHOTS",
                     font=ctk.CTkFont(size=FONT_LABEL),
                     text_color=TEXT_LABEL).pack(side="left")

        self.pv_snap_count = ctk.CTkLabel(
            snap_header, text="0", width=30, height=24,
            corner_radius=12, fg_color=ACCENT,
            font=ctk.CTkFont(size=16, weight="bold"), text_color="white")
        self.pv_snap_count.pack(side="left", padx=8)

        ctk.CTkButton(snap_header, text="Rensa", width=70, height=28,
                      corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=18),
                      fg_color="transparent", hover_color=BG_HOVER,
                      text_color=TEXT_SECONDARY,
                      command=self._pv_clear_snapshots).pack(side="right")

        # Thumbnail scroll area
        self.pv_snap_scroll = ctk.CTkScrollableFrame(
            snap_frame, fg_color="transparent", height=70,
            orientation="horizontal")
        self.pv_snap_scroll.pack(fill="x", pady=(8, 0))

        # Transcript (right)
        trans_frame = ctk.CTkFrame(bottom, fg_color="transparent")
        trans_frame.grid(row=0, column=1, sticky="nsew", padx=(8, CARD_PAD), pady=CARD_PAD)

        ctk.CTkLabel(trans_frame, text="TRANSKRIPTION",
                     font=ctk.CTkFont(size=FONT_LABEL),
                     text_color=TEXT_LABEL).pack(anchor="w")

        self.pv_transcript_box = ctk.CTkTextbox(
            trans_frame, height=100,
            font=ctk.CTkFont(size=FONT_TRANSCRIPT),
            fg_color=BG_INPUT, text_color=TEXT_SECONDARY,
            border_color=BG_INPUT_BORDER, border_width=1,
            corner_radius=INPUT_RADIUS)
        self.pv_transcript_box.pack(fill="both", expand=True, pady=(8, 0))
        self.pv_transcript_box.configure(state="disabled")

        # -- Export Button --
        self.pv_export_btn = ctk.CTkButton(
            tab, text="Exportera PDF",
            font=ctk.CTkFont(size=FONT_VALUE, weight="bold"),
            height=BTN_HEIGHT, corner_radius=INPUT_RADIUS,
            fg_color=BG_CARD, border_color=ACCENT, border_width=1,
            hover_color=BG_HOVER, text_color=ACCENT_LIGHT,
            command=self._pv_export_pdf)
        self.pv_export_btn.pack(fill="x", padx=OUTER_PAD, pady=(0, OUTER_PAD))
    # ── Ollama-status ─────────────────────────────────────────────────────

    def _check_ollama_status(self):
        def check():
            if ollama_is_available():
                model = self.ollama_model_var.get()
                if ollama_has_model(model):
                    self.ollama_status_label.configure(
                        text=f"Ollama redo - {model}", text_color=TEXT_SUCCESS)
                    if hasattr(self, "_ai_dot"):
                        self._ai_dot.configure(fg_color=TEXT_SUCCESS)
                else:
                    self.ollama_status_label.configure(
                        text=f"Ollama ig\u00e5ng, men {model} saknas (k\u00f6r: ollama pull {model})",
                        text_color="#fbbf24")
                    if hasattr(self, "_ai_dot"):
                        self._ai_dot.configure(fg_color="#fbbf24")
            else:
                self.ollama_status_label.configure(
                    text="Ollama \u00e4r inte ig\u00e5ng \u2013 korrigering hoppas \u00f6ver",
                    text_color="#f87171")
                if hasattr(self, "_ai_dot"):
                    self._ai_dot.configure(fg_color="#f87171")
        threading.Thread(target=check, daemon=True).start()

    # ── Hj\u00e4lpmetoder ──────────────────────────────────────────────────────

    def _paste_clipboard(self):
        try:
            text = self.clipboard_get()
            self.url_entry.delete("1.0", "end")
            self.url_entry.insert("1.0", text)
        except Exception:
            pass

    def _browse_local_files(self):
        filetypes = [
            ("Video/Audio", "*.mp4 *.mkv *.avi *.mov *.webm *.flv *.wmv *.ts *.m4v *.3gp *.mpg *.mpeg *.vob *.mts *.m2ts *.mp3 *.wav *.flac *.m4a *.ogg *.wma *.aac *.opus *.aiff *.aif *.wv *.ape *.mka *.ac3 *.dts *.amr *.au *.ra *.spx *.caf *.oga *.mp2"),
            ("Alla filer", "*.*"),
        ]
        files = filedialog.askopenfilenames(title="V\u00e4lj video-/ljudfiler", filetypes=filetypes)
        if files:
            current = self.url_entry.get("1.0", "end").strip()
            new_text = "\n".join(files)
            if current:
                new_text = current + "\n" + new_text
            self.url_entry.delete("1.0", "end")
            self.url_entry.insert("1.0", new_text)

    def _browse_output(self):
        d = filedialog.askdirectory()
        if d:
            self.output_var.set(d)

    def _log(self, msg: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _set_status(self, msg: str):
        self.status_label.configure(text=msg)

    def _set_progress(self, value: float):
        self.progress_bar.set(min(max(value, 0), 1))

    def _set_running(self, running: bool):
        self.is_running = running
        if running:
            self.start_btn.configure(
                text="Stoppa...",
                fg_color=ACCENT_RED, hover_color="#b91c1c",
                command=self._stop)
        else:
            self.start_btn.configure(
                text="Starta transkribering",
                fg_color=ACCENT, hover_color=ACCENT_HOVER,
                command=self._start)

    def _stop(self):
        self.is_running = False
        self._log("Stoppar efter nuvarande fil...")

    # ══════════════════════════════════════════════════════════════════════
    # PREVIEW TAB - Video + Audio playback
    # ══════════════════════════════════════════════════════════════════════

    def _extract_embedded_srt(self, video_path: Path) -> Path | None:
        """Extract embedded subtitle track from video to a temp SRT file."""
        app_dir = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
        ffmpeg = app_dir / "ffmpeg.exe"
        if not ffmpeg.exists():
            ffmpeg = "ffmpeg"

        # Extract first subtitle stream to SRT
        tmp_srt = video_path.with_suffix(".embedded.srt")
        cmd = [str(ffmpeg), "-y", "-i", str(video_path),
               "-map", "0:s:0", "-c:s", "srt", str(tmp_srt)]
        try:
            kwargs = {}
            if sys.platform == "win32":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            result = subprocess.run(cmd, capture_output=True, timeout=30, **kwargs)
            if result.returncode == 0 and tmp_srt.exists() and tmp_srt.stat().st_size > 0:
                return tmp_srt
        except Exception:
            pass

        # Clean up if failed
        if tmp_srt.exists():
            try:
                tmp_srt.unlink()
            except Exception:
                pass
        return None

    def _load_preview_video(self):
        """Laddar en video i preview-tabben."""
        video_path = filedialog.askopenfilename(
            title="Välj en videofil",
            filetypes=[
                ("Videofiler", "*.mkv *.mp4 *.webm *.avi *.mov"),
                ("Alla filer", "*.*"),
            ],
            initialdir=self.output_var.get(),
        )
        if not video_path:
            return

        video_path = Path(video_path)

        # Try to find subtitles: 1) external SRT, 2) embedded in video
        srt_path = video_path.with_suffix(".srt")
        if not srt_path.exists():
            # Try extracting embedded subtitles
            extracted = self._extract_embedded_srt(video_path)
            if extracted:
                srt_path = extracted

        # Stäng eventuell tidigare video
        if self.player:
            try:
                self.player.quit()
            except Exception:
                pass
            self.player = None

        # Ladda video med mpv (GPU-accelererad)
        self._preview_video_path = video_path
        self._preview_srt_path = srt_path if srt_path.exists() else None
        self._mpv_frame.update()
        wid = str(int(self._mpv_frame.winfo_id()))
        try:
            self.player = mpv_module.MPV(
                wid=wid,
                hwdec='auto',
                vo='gpu-next',
                keep_open='yes',
                sid='no',
                osc='no',
                input_default_bindings='no',
                input_vo_keyboard='no',
            )
        except Exception:
            # Fallback utan gpu-next
            self.player = mpv_module.MPV(
                wid=wid,
                hwdec='auto',
                keep_open='yes',
                sid='no',
                osc='no',
                input_default_bindings='no',
                input_vo_keyboard='no',
            )
        self.player.play(str(video_path))
        # Vänta på att metadata laddas
        try:
            self.player.wait_until_playing()
        except Exception:
            pass
        self.fps = self.player.container_fps or 25.0
        self.duration = self.player.duration or 0
        self.total_frames = int(self.duration * self.fps)
        self.player.pause = True

        # Ladda SRT (om den finns)
        self.preview_segments = parse_srt_file(srt_path) if srt_path.exists() else []
        self.snapshots = []
        self.selected_time = 0.0

        # Uppdatera UI
        self.preview_file_label.configure(
            text=f"{video_path.stem[:80]}", text_color="white")
        self.pv_slider.configure(to=max(self.duration, 0.1),
                                  number_of_steps=min(int(self.duration * 10), 2000))
        self.pv_time_right.configure(text=format_time_display(self.duration))
        self._pv_update_snapshot_list()

        # Fyll i transkription
        self.pv_transcript_box.configure(state="normal")
        self.pv_transcript_box.delete("1.0", "end")
        for seg in self.preview_segments:
            start_str = format_time_display(seg["start"])
            end_str = format_time_display(seg["end"])
            self.pv_transcript_box.insert("end", f"[{start_str}-{end_str}]  {seg['text'].strip()}\n")
        self.pv_transcript_box.configure(state="disabled")

        # Ladda undertexter i mpv med linger-effekt
        if self.preview_segments and self._preview_srt_path:
            self._load_mpv_subtitles(self._preview_srt_path)

        self._pv_poll_position()

    # ── Video-navigering ─────────────────────────────────────────────────────────

    def _pv_poll_position(self):
        """Pollar mpv-position och uppdaterar UI (6-7 ggr/sek)."""
        if not self.player:
            return
        try:
            t = self.player.time_pos
            if t is not None:
                self.selected_time = t
                self.pv_time_left.configure(text=format_time_display(t))
                self.pv_slider.set(t)
                self._pv_update_current_segment(t)
            paused = self.player.pause
            if paused:
                self.play_btn.configure(text="\u25b6", fg_color=ACCENT, hover_color=ACCENT_HOVER)
            else:
                self.play_btn.configure(text="\u23f8", fg_color=ACCENT_RED, hover_color="#b91c1c")
        except Exception:
            pass
        self.after(150, self._pv_poll_position)

    def _pv_seek_to(self, frame_num):
        if not self.player:
            return
        target_time = frame_num / self.fps if self.fps > 0 else 0
        self.player.seek(target_time, 'absolute')
        self.selected_time = target_time
        self.pv_time_left.configure(text=format_time_display(target_time))

    def _pv_on_slider(self, value):
        if not self.player:
            return
        target_time = float(value)
        self.player.seek(target_time, 'absolute')
        self.selected_time = target_time

    def _pv_step_frames(self, delta):
        if not self.player:
            return
        if delta > 0:
            self.player.command('frame-step')
        else:
            self.player.command('frame-back-step')

    def _pv_step_seconds(self, delta):
        if not self.player:
            return
        self.player.seek(delta, 'relative')

    def _pv_update_current_segment(self, time_sec: float):
        self.selected_time = time_sec

    # ── Uppspelning ─────────────────────────────────────────────────────────────

    def _pv_play_pause(self):
        if not self.player:
            return
        self.player.pause = not self.player.pause

    def _pv_stop_playback(self):
        if not self.player:
            return
        self.player.pause = True
        self.play_btn.configure(text="\u25b6", fg_color=ACCENT, hover_color=ACCENT_HOVER)

    # ── Undertexter ─────────────────────────────────────────────────────────────

    def _load_mpv_subtitles(self, srt_path):
        """Laddar undertexter i mpv med linger-effekt."""
        try:
            segments = parse_srt_file(srt_path)
            if not segments:
                return
            # Skapa temp SRT med förlängda sluttider
            lines = []
            for i, seg in enumerate(segments):
                effective_end = seg["end"] + SUBTITLE_LINGER
                if i + 1 < len(segments):
                    effective_end = min(effective_end, segments[i + 1]["start"])
                lines.append(str(i + 1))
                lines.append(f"{self._srt_timestamp(seg['start'])} --> {self._srt_timestamp(effective_end)}")
                lines.append(seg["text"].strip())
                lines.append("")
            # Skriv temp-fil
            if self._lingered_srt_path and os.path.exists(self._lingered_srt_path):
                os.remove(self._lingered_srt_path)
            fd, self._lingered_srt_path = tempfile.mkstemp(suffix='.srt', prefix='yt_sub_')
            os.close(fd)
            with open(self._lingered_srt_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(lines))
            self.player.sub_add(self._lingered_srt_path)
            self.player.sid = 1
            # Stil: vit text med svart kontur
            self.player.sub_font_size = 38
            self.player.sub_color = '#FFFFFF'
            self.player.sub_border_size = 2
            self.player.sub_back_color = '#00000080'
        except Exception as e:
            print(f"Subtitle load error: {e}")

    @staticmethod
    def _srt_timestamp(seconds):
        """Konverterar sekunder till SRT-tidstämpel (HH:MM:SS,mmm)."""
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        ms = int((seconds % 1) * 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    # ── Snapshots ────────────────────────────────────────────────────────────────

    def _pv_take_snapshot(self):
        if not self.player:
            return
        try:
            was_paused = self.player.pause
            if not was_paused:
                self.player.pause = True
            img = self.player.screenshot_raw()
            t = self.player.time_pos or self.selected_time
            self.snapshots.append((t, img))
            self.snapshots.sort(key=lambda x: x[0])
            self._pv_update_snapshot_list()
            if not was_paused:
                self.player.pause = False
        except Exception as e:
            print(f"Snapshot error: {e}")

    def _pv_clear_snapshots(self):
        self.snapshots.clear()
        self._pv_update_snapshot_list()

    def _pv_update_snapshot_list(self):
        self.pv_snap_count.configure(text=str(len(self.snapshots)))

        # Clear existing thumbnails
        for widget in self.pv_snap_scroll.winfo_children():
            widget.destroy()

        for i, (time_val, img) in enumerate(self.snapshots):
            thumb_frame = ctk.CTkFrame(self.pv_snap_scroll, fg_color="transparent")
            thumb_frame.pack(side="left", padx=(0, 8))

            # Generate thumbnail
            thumb = img.copy()
            thumb.thumbnail((80, 50))
            ctk_img = ctk.CTkImage(light_image=thumb, dark_image=thumb,
                                    size=(80, 50))

            border_color = ACCENT if i == len(self.snapshots) - 1 else BG_CARD_BORDER
            img_frame = ctk.CTkFrame(thumb_frame, fg_color=BG_INPUT,
                                      border_color=border_color, border_width=2,
                                      corner_radius=4)
            img_frame.pack()

            lbl = ctk.CTkLabel(img_frame, image=ctk_img, text="")
            lbl.pack(padx=2, pady=2)

            ctk.CTkLabel(thumb_frame, text=format_time_display(time_val),
                         font=ctk.CTkFont(size=18, family="Consolas"),
                         text_color=ACCENT_LIGHT if i == len(self.snapshots) - 1 else TEXT_SECONDARY
                         ).pack()

    # ── PDF-export ───────────────────────────────────────────────────────

    def _pv_export_pdf(self):
        if not self.snapshots:
            messagebox.showwarning("Inga snapshots",
                                   "L\u00e4gg till minst en snapshot f\u00f6rst.")
            return
        if not self._preview_video_path:
            return

        default_name = f"{self._preview_video_path.stem} - genomgang.pdf"
        save_path = filedialog.asksaveasfilename(
            title="Spara PDF",
            defaultextension=".pdf",
            filetypes=[("PDF", "*.pdf")],
            initialfile=default_name,
            initialdir=str(self._preview_video_path.parent),
        )
        if not save_path:
            return

        save_path = Path(save_path)
        tmp_files = []

        try:
            snapshot_paths = []
            for i, (time, img) in enumerate(self.snapshots):
                tmp = save_path.with_suffix(f".tmp{i}.png")
                img.save(str(tmp), "PNG")
                snapshot_paths.append(tmp)
                tmp_files.append(tmp)

            latest_time = max(t for t, _ in self.snapshots)
            segments_until = [s for s in self.preview_segments if s["end"] <= latest_time]
            for s in self.preview_segments:
                if s["start"] <= latest_time < s["end"] and s not in segments_until:
                    segments_until.append(s)

            export_pdf(
                video_title=self._preview_video_path.stem,
                snapshot_paths=snapshot_paths,
                segments=segments_until,
                output_path=save_path,
            )

            messagebox.showinfo("PDF exporterad",
                                f"PDF sparad med {len(self.snapshots)} bilder:\n{save_path}")
        except Exception as e:
            messagebox.showerror("Fel", f"Kunde inte skapa PDF:\n{e}")
        finally:
            for tmp in tmp_files:
                if tmp.exists():
                    tmp.unlink()

    # ══════════════════════════════════════════════════════════════════════
    # DOWNLOAD TAB - Pipeline
    # ══════════════════════════════════════════════════════════════════════

    def _unload_ollama(self):
        """Be Ollama att lossa alla modeller från GPU-minnet."""
        try:
            # Snabb unload utan att generera något
            subprocess.run(
                ["curl", "-s", "-m", "5",
                 f"{OLLAMA_URL}/api/generate",
                 "-H", "Content-Type: application/json",
                 "-d", json.dumps({"model": self.ollama_model_var.get(), "keep_alive": 0})],
                capture_output=True, timeout=10,
                creationflags=0x08000000,
            )
        except Exception:
            pass

    def _load_model(self):
        if self.whisper_model is not None:
            return

        # Frigör GPU: lossa Ollama-modell innan Whisper laddas
        self._unload_ollama()

        device, compute_type = COMPUTE_TYPES[self.compute_var.get()]
        self._log(f"Laddar KB-Whisper-large ({device}, {compute_type})...")
        self._log("Första gången laddas modellen ner (~3 GB). Vanta...")
        self._set_status("Laddar Whisper-modell...")

        try:
            self.whisper_model = WhisperModel(
                DEFAULT_MODEL, device=device, compute_type=compute_type,
                download_root=str(MODEL_CACHE))
            self._log("Modell laddad!")
        except Exception as e:
            if device == "cuda":
                self._log(f"CUDA misslyckades ({e}), testar CPU...")
                self.whisper_model = WhisperModel(
                    DEFAULT_MODEL, device="cpu", compute_type="int8",
                    download_root=str(MODEL_CACHE))
                self._log("Modell laddad på CPU (fallback).")
            else:
                raise

    def _download(self, url: str, output_dir: Path) -> list[Path]:
        preset = QUALITY_PRESETS[self.quality_var.get()]

        def progress_hook(d):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes", 0)
                if total > 0:
                    pct = downloaded / total
                    self._set_progress(pct * 0.4)
                    speed = d.get("speed")
                    speed_str = f" ({speed / 1024 / 1024:.1f} MB/s)" if speed else ""
                    self._set_status(f"Laddar ner: {pct:.0%}{speed_str}")
            elif d["status"] == "finished":
                filepath = d.get("filename", "")
                self._log(f"Nedladdad: {Path(filepath).name}")

        ydl_opts = {
            "format": preset.get("format", "bestvideo+bestaudio/best"),
            "merge_output_format": preset.get("merge_output_format", "mkv"),
            "outtmpl": str(output_dir / "%(title)s [%(id)s].%(ext)s"),
            "progress_hooks": [progress_hook],
            "ignoreerrors": True, "no_warnings": False, "quiet": True,
            "retries": 5, "fragment_retries": 5,
        }

        if "postprocessors" in preset:
            ydl_opts["postprocessors"] = preset["postprocessors"]

        app_dir = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
        ffmpeg_path = app_dir / "ffmpeg.exe"
        if ffmpeg_path.exists():
            ydl_opts["ffmpeg_location"] = str(app_dir)

        existing_files = set(output_dir.iterdir()) if output_dir.exists() else set()

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            self._log(f"Hämtar info för: {url}")
            info = ydl.extract_info(url, download=False)
            if info is None:
                self._log(f"Kunde inte hämta info för: {url}")
                return []
            entries = info.get("entries", [info])
            total = len(entries) if entries else 1
            self._log(f"Hittade {total} video(r). Startar nedladdning...")
            ydl.download([url])

        # Hitta bara NYA filer (som inte fanns innan nedladdning)
        downloaded_files = []
        for f in sorted(output_dir.iterdir()):
            if f.suffix in (".mkv", ".mp4", ".webm", ".mp3", ".m4a", ".opus"):
                if f not in downloaded_files and f not in existing_files:
                    downloaded_files.append(f)
        return downloaded_files

    def _convert_to_wav(self, audio_path: Path) -> Path | None:
        """Convert audio file to WAV for reliable Whisper compatibility."""
        wav_path = audio_path.with_suffix(".wav")
        if wav_path.exists() and wav_path.stat().st_size > 0:
            return wav_path  # already converted

        app_dir = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
        ffmpeg_exe = app_dir / "ffmpeg.exe"
        if not ffmpeg_exe.exists():
            ffmpeg_exe = "ffmpeg"

        cmd = [
            str(ffmpeg_exe), "-y", "-i", str(audio_path),
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            str(wav_path),
        ]
        try:
            kwargs = {}
            if sys.platform == "win32":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, **kwargs)
            if result.returncode != 0:
                self._log(f"Kunde inte konvertera till WAV: {result.stderr[:200]}")
                return None
            self._log(f"Konverterade till WAV: {wav_path.name}")
            return wav_path
        except Exception as e:
            self._log(f"Fel vid WAV-konvertering: {e}")
            return None

    def _transcribe(self, video_path: Path, progress_offset: float = 0.4) -> tuple[Path, list[dict]]:
        srt_path = video_path.with_suffix(".srt")
        self._log(f"Transkriberar: {video_path.name}")
        self._set_status(f"Transkriberar: {video_path.stem[:50]}...")

        # Convert audio-only files to WAV for reliable Whisper decoding
        transcribe_path = video_path
        temp_wav = None
        if video_path.suffix.lower() in SUPPORTED_AUDIO_EXT:
            wav = self._convert_to_wav(video_path)
            if wav:
                transcribe_path = wav
                temp_wav = wav

        def _do_transcribe():
            segs, inf = self.whisper_model.transcribe(
                str(transcribe_path), language="sv", beam_size=1, best_of=1,
                temperature=0.0,
                compression_ratio_threshold=2.4, log_prob_threshold=-1.0,
                no_speech_threshold=0.6, word_timestamps=True,
                vad_filter=True,
                vad_parameters=dict(min_silence_duration_ms=500, speech_pad_ms=200),
            )
            result = []
            dur = inf.duration if inf.duration else 1
            for s in segs:
                if not self.is_running:
                    break
                result.append({"start": s.start, "end": s.end, "text": s.text})
                pct = progress_offset + (s.end / dur) * (0.75 - progress_offset)
                self._set_progress(min(pct, 0.75))
                self._set_status(f"Transkriberar: {s.end:.0f}s / {dur:.0f}s")
            return result

        segments_list = []
        try:
            segments_list = _do_transcribe()
        except RuntimeError as e:
            if "cuda" in str(e).lower() or "cublas" in str(e).lower() or "cudnn" in str(e).lower():
                self._log(f"CUDA-fel under transkribering: {e}")
                self._log("Laddar om modellen p\u00e5 CPU och f\u00f6rs\u00f6ker igen...")
                self.whisper_model = WhisperModel(
                    DEFAULT_MODEL, device="cpu", compute_type="int8",
                    download_root=str(MODEL_CACHE))
                self._log("Modell laddad p\u00e5 CPU (fallback).")
                segments_list = _do_transcribe()
            else:
                raise

        srt_content = segments_to_srt(segments_list)
        try:
            srt_path.write_text(srt_content, encoding="utf-8")
        except PermissionError:
            fallback = Path(self.output_var.get()) / srt_path.name
            self._log(f"VARNING: Kan inte skriva till {srt_path.parent}, sparar i {fallback.parent}")
            fallback.write_text(srt_content, encoding="utf-8")
            srt_path = fallback
        self._log(f"SRT sparad: {srt_path.name} ({len(segments_list)} segment)")

        # Clean up temp WAV if we created one
        if temp_wav and temp_wav.exists():
            try:
                temp_wav.unlink()
            except Exception:
                pass

        return srt_path, segments_list

    def _correct_with_llm(self, srt_path: Path, segments: list[dict]) -> Path:
        model = self.ollama_model_var.get()

        if not ollama_is_available():
            self._log("Ollama inte tillgänglig, hoppar över AI-korrigering.")
            return srt_path
        if not ollama_has_model(model):
            self._log(f"Modellen {model} saknas. Kör: ollama pull {model}")
            return srt_path

        self._log(f"AI-korrigering med {model}...")
        self._set_status("Laddar AI-modell...")

        # Warmup: ladda modellen i GPU (tar ~10-20s)
        try:
            warmup_payload = json.dumps({
                "model": model,
                "messages": [{"role": "user", "content": "Hej"}],
                "stream": False, "think": False,
                "options": {"num_predict": 1, "num_ctx": 2048},
            })
            subprocess.run(
                ["curl", "-s", "-m", "300", f"{OLLAMA_URL}/api/chat",
                 "-H", "Content-Type: application/json", "-d", warmup_payload],
                capture_output=True, timeout=310,
                creationflags=0x08000000,
            )
            self._log("AI-modell redo.")
        except Exception as e:
            self._log(f"Varning: kunde inte ladda AI-modell: {e}")
        self._set_status("AI-korrigering...")

        batch_size = 10
        total = len(segments)
        max_workers = 4

        batches = []
        for i in range(0, total, batch_size):
            batches.append((i, segments[i:i + batch_size]))

        results = {}
        completed = 0

        def process_batch(batch_idx, batch):
            batch_text = chr(10).join(seg["text"].strip() for seg in batch)
            prompt = CORRECTION_USER_TEMPLATE.format(text=batch_text)
            try:
                corrected_text = ollama_generate(prompt, CORRECTION_SYSTEM_PROMPT, model)
                corrected_lines = [l.strip() for l in corrected_text.strip().splitlines() if l.strip()]
                # Om AI returnerar fel antal rader, behåll originalen
                if len(corrected_lines) != len(batch):
                    return list(batch)
                corrected = []
                for j, seg in enumerate(batch):
                    new_seg = seg.copy()
                    new_seg["text"] = corrected_lines[j]
                    corrected.append(new_seg)
                return corrected
            except Exception as e:
                self._log(f"Korrigeringsfel batch {batch_idx // batch_size + 1}: {e}")
                return list(batch)

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {}
            for batch_idx, batch in batches:
                if not self.is_running:
                    break
                future = executor.submit(process_batch, batch_idx, batch)
                futures[future] = batch_idx

            for future in as_completed(futures):
                if not self.is_running:
                    break
                batch_idx = futures[future]
                results[batch_idx] = future.result()
                completed += 1
                pct = 0.75 + (completed / len(batches)) * 0.2
                self._set_progress(min(pct, 0.95))
                self._set_status(f"AI-korrigering: {completed}/{len(batches)} batchar")

        corrected_segments = []
        for batch_idx, _ in batches:
            if batch_idx in results:
                corrected_segments.extend(results[batch_idx])
            else:
                corrected_segments.extend(segments[batch_idx:batch_idx + batch_size])

        corrected_srt = segments_to_srt(corrected_segments)
        srt_path.write_text(corrected_srt, encoding="utf-8")

        changes = sum(1 for o, c in zip(segments, corrected_segments) if o["text"] != c["text"])
        self._log(f"Korrigering klar: {changes}/{total} segment ändrade")
        return srt_path

    @staticmethod
    def _srt_to_ass(srt_path: Path) -> Path:
        """Konverterar SRT till ASS med svart bakgrund (BorderStyle=3 + opaque box)."""
        segments = parse_srt_file(srt_path)
        ass_path = srt_path.with_suffix(".ass")

        def _ass_ts(seconds):
            h = int(seconds) // 3600
            m = (int(seconds) % 3600) // 60
            s = int(seconds) % 60
            cs = int((seconds - int(seconds)) * 100)
            return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

        lines = []
        lines.append("[Script Info]")
        lines.append("ScriptType: v4.00+")
        lines.append("PlayResX: 1920")
        lines.append("PlayResY: 1080")
        lines.append("")
        lines.append("[V4+ Styles]")
        lines.append("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding")
        # BorderStyle=3 = opaque box, BackColour=&H80000000 = semi-transparent black
        lines.append("Style: Default,Arial,56,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,3,2,0,2,20,20,40,1")
        lines.append("")
        lines.append("[Events]")
        lines.append("Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text")
        for seg in segments:
            start = _ass_ts(seg["start"])
            end = _ass_ts(seg["end"])
            text = seg["text"].strip().replace("\n", "\\N")
            lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")

        ass_path.write_text("\n".join(lines), encoding="utf-8-sig")
        return ass_path

    def _embed_subtitles(self, video_path: Path, srt_path: Path):
        is_mp4 = video_path.suffix.lower() in (".mp4", ".m4v")
        output = video_path.with_stem(video_path.stem + "_sub")
        hardburn = self.subtitle_burn_var.get()

        app_dir = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
        ffmpeg = app_dir / "ffmpeg.exe"
        if not ffmpeg.exists():
            ffmpeg = "ffmpeg"

        if hardburn:
            # Bränn in undertext permanent i videon med ffmpeg subtitles-filter
            use_bg = self.subtitle_bg_var.get()
            if use_bg:
                sub_file = self._srt_to_ass(srt_path)
            else:
                sub_file = srt_path
            # Escape Windows-sökväg för ffmpeg filter (: och \ måste escapas)
            sub_str = str(sub_file).replace("\\", "/").replace(":", "\\:")
            cmd = [str(ffmpeg), "-i", str(video_path),
                   "-vf", f"subtitles='{sub_str}'",
                   "-c:v", "libx264", "-crf", "18", "-preset", "fast",
                   "-c:a", "copy",
                   str(output), "-y"]
        else:
            # Soft subs (ASS med bakgrund eller SRT/mov_text)
            use_ass = self.subtitle_bg_var.get() and not is_mp4
            if use_ass:
                sub_file = self._srt_to_ass(srt_path)
                sub_codec = "ass"
            else:
                sub_file = srt_path
                sub_codec = "mov_text" if is_mp4 else "srt"

            cmd = [str(ffmpeg), "-i", str(video_path), "-i", str(sub_file),
                   "-c:v", "copy", "-c:a", "copy", "-c:s", sub_codec,
                   "-metadata:s:s:0", "language=swe",
                   str(output), "-y"]

        try:
            kwargs = {}
            if sys.platform == "win32":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            subprocess.run(cmd, capture_output=True, check=True, **kwargs)
            video_path.unlink()
            output.rename(video_path)
            self._log(f"Undertext inbäddad i: {video_path.name}")
        except Exception as e:
            self._log(f"Kunde inte bädda in undertext: {e}")
            if output.exists():
                output.unlink()

    def _audio_to_video(self, audio_path: Path):
        """Create a video with waveform visualization from an audio file."""
        output_dir = Path(self.output_var.get())
        output_dir.mkdir(parents=True, exist_ok=True)
        video_path = output_dir / f"{audio_path.stem}_video.mp4"
        self._log(f"Skapar video med v\u00e5gform fr\u00e5n: {audio_path.name}")
        self._set_status(f"Skapar video: {audio_path.stem[:50]}...")

        # Find ffmpeg
        app_dir = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
        ffmpeg_exe = app_dir / "ffmpeg.exe"
        if not ffmpeg_exe.exists():
            ffmpeg_exe = "ffmpeg"  # fallback to PATH

        cmd = [
            str(ffmpeg_exe), "-y", "-i", str(audio_path),
            "-filter_complex",
            "[0:a]showwaves=s=1920x1080:mode=cline:rate=25:colors=0x3B82F6:scale=sqrt[v]",
            "-map", "[v]", "-map", "0:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(video_path),
        ]

        try:
            kwargs = {}
            if sys.platform == "win32":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, **kwargs)
            if result.returncode != 0:
                self._log(f"FEL vid videoskapande: {result.stderr[:300]}")
                return None
            self._log(f"Video skapad: {video_path.name}")
            return video_path
        except subprocess.TimeoutExpired:
            self._log("FEL: Timeout vid videoskapande (>30 min)")
            return None
        except FileNotFoundError:
            self._log("FEL: ffmpeg hittades inte, kan inte skapa video")
            return None

    # ── Huvudprocess ─────────────────────────────────────────────────────

    def _start(self):
        text = self.url_entry.get("1.0", "end").strip()
        if not text:
            messagebox.showwarning("Ingen input", "Klistra in en YouTube-l\u00e4nk eller v\u00e4lj lokala filer.")
            return

        urls = []
        local_files = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("http://") or line.startswith("https://"):
                urls.append(line)
            else:
                p = Path(line)
                if not p.exists():
                    self._log(f"VARNING: Filen finns inte, hoppar \u00f6ver: {line}")
                    continue
                if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
                    self._log(f"VARNING: Format st\u00f6ds ej ({p.suffix}), hoppar \u00f6ver: {p.name}")
                    continue
                local_files.append(p)

        if not urls and not local_files:
            messagebox.showwarning("Ingen input", "Inga giltiga l\u00e4nkar eller filer hittades.")
            return

        output_dir = Path(self.output_var.get())
        output_dir.mkdir(parents=True, exist_ok=True)

        self._set_running(True)
        self.is_running = True
        thread = threading.Thread(
            target=self._run_pipeline, args=(urls, local_files, output_dir), daemon=True)
        thread.start()

    def _run_pipeline(self, urls: list[str], local_files: list, output_dir: Path):
        try:
            if self.transcribe_var.get():
                self._load_model()

            # ── Process YouTube URLs ──
            for i, url in enumerate(urls):
                if not self.is_running:
                    break

                self._log(f"\n{'='*60}")
                self._log(f"URL {i+1}/{len(urls)}: {url}")
                self._log(f"{'='*60}")
                self._set_progress(0)

                video_files = self._download(url, output_dir)

                if self.transcribe_var.get() and video_files:
                    for j, vf in enumerate(sorted(video_files)):
                        if not self.is_running:
                            break
                        self._log(f"\nFil {j+1}/{len(video_files)}")
                        if self.whisper_model is None:
                            self._load_model()
                        srt_path, segments = self._transcribe(vf)

                        if self.llm_correct_var.get() and segments:
                            if self.whisper_model is not None:
                                del self.whisper_model
                                self.whisper_model = None
                                import gc; gc.collect()
                            srt_path = self._correct_with_llm(srt_path, segments)

                        if self.subtitle_embed_var.get() and vf.suffix in (".mkv", ".mp4"):
                            self._embed_subtitles(vf, srt_path)

                        self._set_progress(1.0)

            # ── Process local files ──
            if local_files and self.is_running:
                for i, lf in enumerate(local_files):
                    if not self.is_running:
                        break

                    self._log(f"\n{'='*60}")
                    self._log(f"Lokal fil {i+1}/{len(local_files)}: {lf.name}")
                    self._log(f"{'='*60}")
                    self._set_progress(0)

                    if self.transcribe_var.get():
                        if self.whisper_model is None:
                            self._load_model()
                        srt_path, segments = self._transcribe(lf, progress_offset=0.0)

                        # Copy SRT to output dir for local files
                        import shutil
                        out_srt = output_dir / srt_path.name
                        if out_srt != srt_path:
                            shutil.copy2(srt_path, out_srt)
                            srt_path = out_srt

                        if self.llm_correct_var.get() and segments:
                            if self.whisper_model is not None:
                                del self.whisper_model
                                self.whisper_model = None
                                import gc; gc.collect()
                            srt_path = self._correct_with_llm(srt_path, segments)

                        # For audio files: create video with waveform + embed subtitles
                        if lf.suffix.lower() in SUPPORTED_AUDIO_EXT:
                            video_path = self._audio_to_video(lf)
                            if video_path and self.subtitle_embed_var.get() and segments:
                                self._embed_subtitles(video_path, srt_path)
                            elif video_path and not segments:
                                self._log("Ingen transkription att b\u00e4dda in (0 segment).")
                        elif self.subtitle_embed_var.get() and lf.suffix.lower() in (".mkv", ".mp4"):
                            # Copy local video to output dir to avoid destroying the original
                            import shutil
                            copy_path = output_dir / lf.name
                            if copy_path != lf:
                                shutil.copy2(lf, copy_path)
                                self._log(f"Kopierade {lf.name} till {output_dir}")
                                self._embed_subtitles(copy_path, srt_path)
                            else:
                                self._embed_subtitles(lf, srt_path)

                        self._set_progress(1.0)

            if self.is_running:
                self._set_progress(1.0)
                self._set_status("Klart!")
                total = len(urls) + len(local_files)
                self._log(f"\nAllt klart! {total} källa(or) bearbetade.")
            else:
                self._set_status("Stoppad.")
                self._log("Processen stoppades av användaren.")

        except Exception as e:
            self._log(f"\nFEL: {e}")
            self._set_status(f"Fel: {e}")
            import traceback
            self._log(traceback.format_exc())
        finally:
            self._set_running(False)

    def destroy(self):
        """Rensa resurser vid stängning."""
        if self.player:
            try:
                self.player.quit()
            except Exception:
                pass
        if self._lingered_srt_path and os.path.exists(self._lingered_srt_path):
            try:
                os.remove(self._lingered_srt_path)
            except Exception:
                pass
        super().destroy()


# ─── Main ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = YouTubeTranscriberApp()
    app.mainloop()
