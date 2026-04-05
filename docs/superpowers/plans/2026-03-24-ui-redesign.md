# UI/UX Redesign Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Modernize the YouTube Transcriber UI with minimalist design, 4K TV-readable typography, and improved preview tab - all within CustomTkinter.

**Architecture:** Single-file rewrite of UI methods in `youtube_transcriber.py`. All business logic (download, transcribe, Ollama, PDF, video playback) is preserved untouched. Only `_build_ui()`, `_build_download_tab()`, `_build_preview_tab()`, and related UI helper methods change. New methods added for tab switching, expandable cards, log toggle, and keyboard shortcuts.

**Tech Stack:** Python 3.12, CustomTkinter, tkinter Canvas, PIL/Pillow, pygame

**Spec:** `docs/superpowers/specs/2026-03-24-ui-redesign-design.md`

**Important:** This project has Swedish characters (a-ring, a-umlaut, o-umlaut). The Edit tool cannot reliably write these. Use Python scripts via Bash for all string replacements containing Swedish text. See CLAUDE.md for the pattern.

---

## File Structure

**Modified:** `youtube_transcriber.py` (the only source file, ~1598 lines)

Sections being rewritten:
- Lines 33-44: Constants - add color/font constants
- Lines 294-335: `__init__` - window size, maximize, new state vars
- Lines 338-358: `_build_ui()` - complete rewrite (header + pill tabs)
- Lines 360-484: `_build_download_tab()` - complete rewrite (cards layout)
- Lines 486-609: `_build_preview_tab()` - complete rewrite (transport, overlay, thumbnails)
- Lines 611-628: `_check_ollama_status()` - minor update (writes to card instead of label)
- Lines 665-678: `_set_running()` - update to swap CTA button text/color

New methods added:
- `_switch_tab(name)` - toggle between tabs via pack/pack_forget
- `_toggle_log()` - expand/collapse log textbox
- `_expand_setting(which)` - expand/collapse settings cards
- `_collapse_all_settings()` - collapse all expanded cards
- `_setup_keyboard_shortcuts()` - bind arrow keys for frame navigation
- `_pv_display_frame()` update - add subtitle overlay after image

---

## Chunk 1: Constants, Window Setup, and Header

### Task 1: Add color and font constants

**Files:**
- Modify: `youtube_transcriber.py:33-44` (constants section)

- [ ] **Step 1: Add UI constants after existing constants block**

Insert after `CORRECTION_USER_TEMPLATE` (line 94), before the SRT section. Add a new constants block:

```python
# --- UI Theme Constants ---
BG_APP = "#0f0f14"
BG_CARD = "#111118"
BG_CARD_BORDER = "#1a1a25"
BG_INPUT = "#0f0f14"
BG_INPUT_BORDER = "#222233"
BG_GHOST = "#1c1c23"       # rgba(255,255,255,0.06) on BG_APP
BG_TAB_ACTIVE = "#191a30"  # rgba(99,102,241,0.12) on BG_APP
BG_TAB_INACTIVE = "#171720" # rgba(255,255,255,0.04) on BG_APP
BG_HOVER = "#1f1f27"       # rgba(255,255,255,0.08) on BG_APP

ACCENT = "#6366f1"
ACCENT_LIGHT = "#818cf8"
ACCENT_HOVER = "#4f46e5"
ACCENT_RED = "#dc2626"

TEXT_PRIMARY = "#e8e8ed"
TEXT_SECONDARY = "#888888"
TEXT_LABEL = "#555555"
TEXT_VALUE = "#c8c8d0"
TEXT_SUCCESS = "#4ade80"

# Font sizes (4K TV optimized - readable from 4-5m on 55")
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
```

- [ ] **Step 2: Verify constants are syntactically valid**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "exec(open('youtube_transcriber.py', encoding='utf-8').read().split('class YouTubeTranscriberApp')[0]); print('Constants OK')"`

Expected: `Constants OK`

- [ ] **Step 3: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "feat: add UI theme constants for redesign"
```

---

### Task 2: Update window initialization

**Files:**
- Modify: `youtube_transcriber.py` - `__init__` method (lines 294-335)

- [ ] **Step 1: Update window setup in __init__**

Change these lines in `__init__`:
- `self.geometry("1050x850")` -> remove
- `self.minsize(900, 750)` -> `self.minsize(1200, 800)`
- After `self.minsize`, add: `self.state("zoomed")`
- Add new state variables after existing ones:
  ```python
  self._log_expanded = False
  self._expanded_setting = None  # which settings card is expanded
  self._active_tab = "download"
  ```

- [ ] **Step 2: Update appearance mode setup**

Change in `__init__`:
- Keep `ctk.set_appearance_mode("dark")`
- Remove `ctk.set_default_color_theme("blue")`
- After appearance mode, add: `self.configure(fg_color=BG_APP)`

- [ ] **Step 3: Verify app starts**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "import youtube_transcriber; print('Import OK')"`

Expected: `Import OK`

- [ ] **Step 4: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "feat: update window init for maximized 4K layout"
```

---

### Task 3: Rewrite _build_ui with pill-tab header

**Files:**
- Modify: `youtube_transcriber.py` - `_build_ui()` method (lines 338-358)

- [ ] **Step 1: Rewrite _build_ui()**

Replace the entire `_build_ui` method. The new version creates:
1. Header frame with title + two pill-tab buttons
2. Two content frames (download_frame, preview_frame) - only one visible at a time
3. Calls `_build_download_tab()` and `_build_preview_tab()` on respective frames

```python
def _build_ui(self):
    # Header
    header = ctk.CTkFrame(self, fg_color=BG_APP, height=80)
    header.pack(fill="x", padx=OUTER_PAD, pady=(15, 5))
    header.pack_propagate(False)

    ctk.CTkLabel(header, text="YouTube Transcriber",
                 font=ctk.CTkFont(size=FONT_TITLE, weight="bold"),
                 text_color=TEXT_PRIMARY).pack(side="left", pady=10)

    # Tab pills (right-aligned)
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

    # Content frames
    self.download_frame = ctk.CTkFrame(self, fg_color=BG_APP)
    self.preview_frame = ctk.CTkFrame(self, fg_color=BG_APP)

    # Build tab contents
    self.tab_download = self.download_frame
    self.tab_preview = self.preview_frame
    self._build_download_tab()
    self._build_preview_tab()

    # Show download tab by default
    self.download_frame.pack(fill="both", expand=True, padx=0, pady=0)
    self._active_tab = "download"

    self._setup_keyboard_shortcuts()
```

- [ ] **Step 2: Add _switch_tab method**

Add after `_build_ui`:

```python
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
```

- [ ] **Step 3: Add keyboard shortcuts method (stub)**

```python
def _setup_keyboard_shortcuts(self):
    self.bind("<Left>", lambda e: self._pv_step_frames(-1))
    self.bind("<Right>", lambda e: self._pv_step_frames(1))
    self.bind("<Shift-Left>", lambda e: self._pv_step_seconds(-1))
    self.bind("<Shift-Right>", lambda e: self._pv_step_seconds(1))
    self.bind("<Control-Left>", lambda e: self._pv_step_seconds(-10))
    self.bind("<Control-Right>", lambda e: self._pv_step_seconds(10))
```

- [ ] **Step 4: Verify app launches with new header**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe youtube_transcriber.py`

Expected: App opens maximized with "YouTube Transcriber" title and two pill tabs. Clicking tabs switches content.

- [ ] **Step 5: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "feat: replace CTkTabview with pill-tab header"
```

---

## Chunk 2: Download Tab (Transkribera)

### Task 4: Rewrite _build_download_tab with card-based layout

**Files:**
- Modify: `youtube_transcriber.py` - `_build_download_tab()` (lines 360-484)

- [ ] **Step 1: Write the new _build_download_tab()**

Replace the entire method. Key sections:
1. Scrollable container
2. URL card
3. Three settings cards in a row
4. CTA button
5. Output path card
6. Status bar with collapsible log

```python
def _build_download_tab(self):
    tab = self.tab_download

    main_scroll = ctk.CTkScrollableFrame(tab, fg_color=BG_APP)
    main_scroll.pack(fill="both", expand=True, padx=0, pady=0)

    # -- URL Card --
    url_card = ctk.CTkFrame(main_scroll, fg_color=BG_CARD,
                             border_color=BG_CARD_BORDER, border_width=1,
                             corner_radius=CARD_RADIUS)
    url_card.pack(fill="x", padx=OUTER_PAD, pady=(OUTER_PAD, 12))

    ctk.CTkLabel(url_card, text="Klistra in YouTube-lank eller valj filer",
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
    ctk.CTkButton(btn_row, text="Valj filer...", width=140, height=40,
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
        cards_row, "BERAKNING",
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
    ctk.CTkButton(out_row, text="Bladra...", width=120, height=40,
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
```

- [ ] **Step 2: Add _build_setting_card helper**

```python
def _build_setting_card(self, parent, label_text, default_value, card_type):
    card = ctk.CTkFrame(parent, fg_color=BG_CARD,
                         border_color=BG_CARD_BORDER, border_width=1,
                         corner_radius=CARD_RADIUS)

    # Clickable header area
    header = ctk.CTkFrame(card, fg_color="transparent", cursor="hand2")
    header.pack(fill="x", padx=CARD_PAD, pady=(CARD_PAD, 8))
    header.bind("<Button-1>", lambda e: self._expand_setting(card_type))

    lbl = ctk.CTkLabel(header, text=label_text,
                        font=ctk.CTkFont(size=FONT_LABEL),
                        text_color=TEXT_LABEL)
    lbl.pack(anchor="w")
    lbl.bind("<Button-1>", lambda e: self._expand_setting(card_type))

    value_row = ctk.CTkFrame(header, fg_color="transparent")
    value_row.pack(fill="x")
    value_row.bind("<Button-1>", lambda e: self._expand_setting(card_type))

    if card_type == "ai":
        # Green dot + model name
        dot = ctk.CTkFrame(value_row, width=10, height=10,
                            corner_radius=5, fg_color=TEXT_SUCCESS)
        dot.pack(side="left", padx=(0, 8))
        self._ai_dot = dot

    # Shorten display value
    short_val = default_value.split(" - ")[0] if " - " in default_value else default_value
    if card_type == "compute":
        short_val = "GPU \u00b7 30x realtid"  # middle dot
    elif card_type == "quality":
        short_val = default_value.split("(")[0].strip() if "(" in default_value else default_value

    val_lbl = ctk.CTkLabel(value_row, text=short_val,
                            font=ctk.CTkFont(size=FONT_VALUE, weight="bold"),
                            text_color=TEXT_VALUE)
    val_lbl.pack(side="left")
    val_lbl.bind("<Button-1>", lambda e: self._expand_setting(card_type))

    arrow_lbl = ctk.CTkLabel(value_row, text="\u25be",
                              font=ctk.CTkFont(size=FONT_VALUE),
                              text_color=TEXT_LABEL)
    arrow_lbl.pack(side="right")

    # Expandable content (hidden by default)
    expand = ctk.CTkFrame(card, fg_color="transparent")

    if card_type == "quality":
        self.quality_var = ctk.StringVar(value=default_value)
        ctk.CTkOptionMenu(expand, variable=self.quality_var,
                          values=list(QUALITY_PRESETS.keys()),
                          width=400, height=40,
                          font=ctk.CTkFont(size=FONT_STATUS),
                          fg_color=BG_INPUT, button_color=ACCENT,
                          button_hover_color=ACCENT_HOVER
                          ).pack(fill="x", padx=CARD_PAD, pady=(0, 8))
        self.subtitle_embed_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(expand, text="Badda in undertext i video",
                        variable=self.subtitle_embed_var,
                        font=ctk.CTkFont(size=FONT_STATUS),
                        text_color=TEXT_SECONDARY
                        ).pack(anchor="w", padx=CARD_PAD, pady=(0, 4))
        self.keep_audio_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(expand, text="Behall separat ljudfil",
                        variable=self.keep_audio_var,
                        font=ctk.CTkFont(size=FONT_STATUS),
                        text_color=TEXT_SECONDARY
                        ).pack(anchor="w", padx=CARD_PAD, pady=(0, CARD_PAD))

    elif card_type == "compute":
        self.compute_var = ctk.StringVar(value=default_value)
        ctk.CTkOptionMenu(expand, variable=self.compute_var,
                          values=list(COMPUTE_TYPES.keys()),
                          width=500, height=40,
                          font=ctk.CTkFont(size=FONT_STATUS),
                          fg_color=BG_INPUT, button_color=ACCENT,
                          button_hover_color=ACCENT_HOVER
                          ).pack(fill="x", padx=CARD_PAD, pady=(0, CARD_PAD))

    elif card_type == "ai":
        self.llm_correct_var = ctk.BooleanVar(value=True)
        ctk.CTkSwitch(expand, text="AI-korrigering aktiv",
                      variable=self.llm_correct_var,
                      font=ctk.CTkFont(size=FONT_STATUS),
                      text_color=TEXT_SECONDARY, progress_color=ACCENT
                      ).pack(anchor="w", padx=CARD_PAD, pady=(0, 8))
        self.ollama_model_var = ctk.StringVar(value=OLLAMA_MODEL)
        ctk.CTkComboBox(expand, variable=self.ollama_model_var,
                       values=["qwen3.5:9b", "qwen3.5:latest", "qwen3:8b", "qwen3:14b", "qwen2.5:14b"],
                       font=ctk.CTkFont(size=FONT_STATUS), width=280, height=40,
                       fg_color=BG_INPUT, border_color=BG_INPUT_BORDER,
                       button_color=ACCENT, button_hover_color=ACCENT_HOVER
                       ).pack(anchor="w", padx=CARD_PAD, pady=(0, 8))
        self.ollama_status_label = ctk.CTkLabel(
            expand, text="", font=ctk.CTkFont(size=FONT_STATUS),
            text_color=TEXT_SECONDARY)
        self.ollama_status_label.pack(anchor="w", padx=CARD_PAD, pady=(0, CARD_PAD))

    # Store expand frame for toggling
    card._expand_frame = expand
    card._card_type = card_type
    card._value_label = val_lbl

    return card
```

- [ ] **Step 3: Add _expand_setting and _collapse_all_settings**

```python
def _expand_setting(self, card_type):
    cards = {"quality": self._quality_card,
             "compute": self._compute_card,
             "ai": self._ai_card}

    if self._expanded_setting == card_type:
        # Collapse current
        cards[card_type]._expand_frame.pack_forget()
        self._expanded_setting = None
        return

    # Collapse any open card
    self._collapse_all_settings()

    # Expand requested card
    card = cards[card_type]
    card._expand_frame.pack(fill="x")
    self._expanded_setting = card_type

def _collapse_all_settings(self):
    for card in [self._quality_card, self._compute_card, self._ai_card]:
        card._expand_frame.pack_forget()
    self._expanded_setting = None
```

- [ ] **Step 4: Add _toggle_log**

```python
def _toggle_log(self):
    if self._log_expanded:
        self.log_box.pack_forget()
        self._log_expanded = False
        self.log_toggle_btn.configure(text="Logg")
    else:
        self.log_box.pack(fill="both", expand=True, padx=CARD_PAD, pady=(0, CARD_PAD))
        self._log_expanded = True
        self.log_toggle_btn.configure(text="Logg (dolj)")
```

- [ ] **Step 5: Update _set_running to swap CTA button**

The existing `_set_running` method needs updating to change the CTA button appearance:

```python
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
```

- [ ] **Step 6: Remove the old stop_btn references**

The old code creates a separate `self.stop_btn`. Search and remove any reference to it since the CTA now toggles. The `_stop` method itself is unchanged.

- [ ] **Step 7: Verify download tab renders correctly**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe youtube_transcriber.py`

Expected: App opens with new card-based layout. URL input, 3 settings cards, CTA button, output path, status bar all visible. Clicking settings cards expands them. Log toggle works.

- [ ] **Step 8: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "feat: rewrite download tab with card-based layout"
```

---

## Chunk 3: Preview Tab (Granska)

### Task 5: Rewrite _build_preview_tab with new transport and overlay

**Files:**
- Modify: `youtube_transcriber.py` - `_build_preview_tab()` (lines 486-609)

- [ ] **Step 1: Write the new _build_preview_tab()**

Replace the entire method:

```python
def _build_preview_tab(self):
    tab = self.tab_preview

    # -- Video load button (top right, subtle) --
    load_bar = ctk.CTkFrame(tab, fg_color="transparent", height=44)
    load_bar.pack(fill="x", padx=OUTER_PAD, pady=(8, 4))

    self.preview_file_label = ctk.CTkLabel(
        load_bar, text="Ingen video laddad",
        font=ctk.CTkFont(size=FONT_STATUS), text_color=TEXT_LABEL, anchor="w")
    self.preview_file_label.pack(side="left", fill="x", expand=True)

    ctk.CTkButton(load_bar, text="Valj video...", width=160, height=44,
                  corner_radius=BTN_RADIUS, font=ctk.CTkFont(size=FONT_STATUS),
                  fg_color=BG_GHOST, hover_color=BG_HOVER,
                  text_color=TEXT_SECONDARY,
                  command=self._load_preview_video).pack(side="right")

    # -- Video Canvas --
    video_frame = ctk.CTkFrame(tab, fg_color=BG_CARD,
                                border_color=BG_CARD_BORDER, border_width=1,
                                corner_radius=CARD_RADIUS)
    video_frame.pack(fill="both", expand=True, padx=OUTER_PAD, pady=(0, 8))

    self.preview_canvas = tk.Canvas(video_frame, bg="black", highlightthickness=0)
    self.preview_canvas.pack(fill="both", expand=True, padx=4, pady=4)
    self.preview_canvas.bind("<Button-1>", lambda e: self._load_preview_video()
                              if not self.cap else None)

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
        inner_transport, text="\u25b6", width=BTN_HEIGHT, height=BTN_HEIGHT,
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
```

- [ ] **Step 2: Update _pv_display_frame to add subtitle overlay**

After the existing image drawing code in `_pv_display_frame`, add subtitle overlay:

```python
# After: self.preview_canvas.create_image(...)
# Add subtitle overlay
current_time = self.selected_time
subtitle_text = ""
for seg in self.preview_segments:
    if seg["start"] <= current_time <= seg["end"]:
        subtitle_text = seg["text"].strip()
        break

if subtitle_text:
    cx = canvas_w // 2
    cy = canvas_h - 40
    # Semi-transparent background
    self.preview_canvas.create_rectangle(
        10, cy - 25, canvas_w - 10, cy + 25,
        fill="#000000", stipple="gray50", outline="")
    self.preview_canvas.create_text(
        cx, cy, text=subtitle_text,
        fill="white", font=("Segoe UI", 18, "bold"),
        width=canvas_w - 40, anchor="center")
```

- [ ] **Step 3: Update _pv_update_current_segment**

This method now updates the overlay instead of a label. Keep it for compatibility but simplify:

```python
def _pv_update_current_segment(self, time_sec: float):
    # During playback, _pv_display_frame handles the overlay.
    # But we must keep selected_time in sync for the overlay code.
    self.selected_time = time_sec
```

Note: `_pv_update_display` (the playback loop) already updates `self.selected_time` at line 978 before calling `_pv_display_frame`, so the overlay will work during playback.

- [ ] **Step 4: Update play/pause button styling in existing methods**

In `_pv_stop_playback` (around source line 947), find:
```python
self.play_btn.configure(text="\u25b6  Spela", fg_color="#2563eb", hover_color="#1d4ed8")
```
Replace with:
```python
self.play_btn.configure(text="\u25b6", fg_color=ACCENT, hover_color=ACCENT_HOVER)
```

In `_pv_start_playback` (around source line 896), find:
```python
self.play_btn.configure(text="\u23f8  Pausa", fg_color="#c93c37", hover_color="#a82a25")
```
Replace with:
```python
self.play_btn.configure(text="\u23f8", fg_color=ACCENT_RED, hover_color="#b91c1c")
```

- [ ] **Step 5: Update _pv_update_snapshot_list for thumbnails**

Replace the old text-based snapshot list with thumbnail rendering:

```python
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
```

- [ ] **Step 6: Verify preview tab renders correctly**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe youtube_transcriber.py`

Expected: Preview tab shows video canvas, timeline slider, centered transport bar with play button, snapshot section with thumbnail support, transcript, and export button.

- [ ] **Step 7: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "feat: rewrite preview tab with transport bar and thumbnail snapshots"
```

---

## Chunk 4: Cleanup, Ollama Status, and Build

### Task 6: Update Ollama status check for new card layout

**Files:**
- Modify: `youtube_transcriber.py` - `_check_ollama_status()` (lines 611-628)

- [ ] **Step 1: Update _check_ollama_status**

The method now writes to `self.ollama_status_label` (inside AI card expand) and updates `self._ai_dot`:

```python
def _check_ollama_status(self):
    def check():
        if ollama_is_available():
            model = self.ollama_model_var.get()
            if ollama_has_model(model):
                self.ollama_status_label.configure(
                    text=f"Ollama redo - {model}", text_color=TEXT_SUCCESS)
                self._ai_dot.configure(fg_color=TEXT_SUCCESS)
            else:
                self.ollama_status_label.configure(
                    text=f"{model} saknas (ollama pull {model})",
                    text_color="#fbbf24")
                self._ai_dot.configure(fg_color="#fbbf24")
        else:
            self.ollama_status_label.configure(
                text="Ollama ej tillganglig", text_color="#f87171")
            self._ai_dot.configure(fg_color="#f87171")
    threading.Thread(target=check, daemon=True).start()
```

- [ ] **Step 2: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "feat: update Ollama status for card layout"
```

---

### Task 7: Remove old stop_btn references and clean up

**Files:**
- Modify: `youtube_transcriber.py`

- [ ] **Step 1: Search and fix any remaining references to old widgets**

Search for references to removed widgets:
- `self.stop_btn` - should be removed (CTA toggles now)
- `self.tabview` - should be removed (pill tabs now)
- `self.tab_download` and `self.tab_preview` - should point to new frames
- `self.pv_snap_list` - replaced by thumbnail scroll

Use grep to find all references:
```bash
cd E:/YouTubeTranscriber && grep -n "stop_btn\|self\.tabview\|pv_snap_list" youtube_transcriber.py
```

Fix each reference found.

- [ ] **Step 2: Verify full app functionality**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe youtube_transcriber.py`

Test:
1. Both tabs switch correctly
2. URL entry accepts text, paste works
3. Settings cards expand/collapse
4. Log toggle works
5. Start button visible (no need to actually download)
6. Preview tab elements render

- [ ] **Step 3: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "fix: clean up old widget references"
```

---

### Task 8: Fix Swedish characters in all UI strings

**Files:**
- Modify: `youtube_transcriber.py`

- [ ] **Step 1: Use Python script to fix all Swedish strings**

The plan code uses ASCII approximations. Use the Python-via-Bash technique from CLAUDE.md to replace all Swedish strings in one pass:

```bash
cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "
content = open('youtube_transcriber.py', 'r', encoding='utf-8').read()
replacements = [
    ('YouTube-lank', 'YouTube-l\u00e4nk'),
    ('Valj filer', 'V\u00e4lj filer'),
    ('Valj video', 'V\u00e4lj video'),
    ('Bladra', 'Bl\u00e4ddra'),
    ('Badda in undertext', 'B\u00e4dda in undertext'),
    ('Behall separat', 'Beh\u00e5ll separat'),
    ('Logg (dolj)', 'Logg (d\u00f6lj)'),
    ('Ollama ej tillganglig', 'Ollama ej tillg\u00e4nglig'),
    ('BERAKNING', 'BER\u00c4KNING'),
]
for old, new in replacements:
    content = content.replace(old, new)
open('youtube_transcriber.py', 'w', encoding='utf-8').write(content)
print('Swedish characters fixed')
"
```

- [ ] **Step 2: Verify app still runs**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe youtube_transcriber.py`

- [ ] **Step 3: Commit**

```bash
cd E:/YouTubeTranscriber && git add youtube_transcriber.py && git commit -m "fix: correct Swedish characters in UI strings"
```

---

### Task 9: Build exe

**Files:**
- Build output: `dist/YouTubeTranscriber.exe`

- [ ] **Step 1: Kill any running instance**

```bash
taskkill /f /im YouTubeTranscriber.exe 2>/dev/null || true
```

- [ ] **Step 2: Build exe with PyInstaller**

```bash
cd E:/YouTubeTranscriber && venv/Scripts/python.exe -m PyInstaller YouTubeTranscriber.spec
```

Expected: Build completes without errors. `dist/YouTubeTranscriber.exe` is updated.

- [ ] **Step 3: Launch exe and verify**

```bash
cd E:/YouTubeTranscriber/dist && start YouTubeTranscriber.exe
```

Expected: Exe launches maximized with new UI. All elements visible and functional.

- [ ] **Step 4: Commit**

```bash
cd E:/YouTubeTranscriber && git add -A && git commit -m "build: rebuild exe with new UI"
```
