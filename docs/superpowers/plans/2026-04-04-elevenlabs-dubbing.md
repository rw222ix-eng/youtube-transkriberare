# ElevenLabs Dubbing Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add English-to-Swedish dubbing via ElevenLabs API as an optional post-processing step in the YouTube Transcriber pipeline.

**Architecture:** New dubbing functionality is added directly to `youtube_transcriber.py` (single-file codebase). A new settings card column for "DUBBNING" is added to the download tab. The dubbing step runs after transcription/correction in `_run_pipeline()`. Uses `urllib.request` for HTTP calls (no new dependencies) with multipart/form-data encoding. API key stored in a persistent config file at `~/.cache/youtube_transcriber/config.json`.

**Tech Stack:** ElevenLabs REST API (`/v1/dubbing`), `urllib.request` for multipart upload, `json` for config persistence.

---

## File Structure

All changes are in a single file:

- **Modify:** `youtube_transcriber.py` — add dubbing constants, helper functions, UI card, pipeline integration, config persistence
- **Modify:** `requirements.txt` — no new dependencies needed (using stdlib `urllib.request`)
- **Modify:** `CLAUDE.md` — document the new dubbing feature

---

## Chunk 1: ElevenLabs API Helper Functions & Config Persistence

### Task 1: Add ElevenLabs Constants

**Files:**
- Modify: `youtube_transcriber.py:39-53` (constants section)

- [ ] **Step 1: Add constants after the existing OLLAMA constants**

Add these constants after `OLLAMA_MODEL = "qwen3.5:9b"` (line 53):

```python
# ─── ElevenLabs ──────────────────────────────────────────────────────────────
ELEVENLABS_API_URL = "https://api.elevenlabs.io/v1"
ELEVENLABS_CONFIG_PATH = Path.home() / ".cache" / "youtube_transcriber" / "config.json"
```

- [ ] **Step 2: Verify the file still parses**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "import py_compile; py_compile.compile('youtube_transcriber.py', doraise=True); print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add ElevenLabs API constants"
```

---

### Task 2: Add Config Persistence Functions

**Files:**
- Modify: `youtube_transcriber.py` (after Ollama helpers, before PDF section ~line 341)

- [ ] **Step 1: Add config load/save functions**

Insert before the `# ─── PDF-export ───` section:

```python
# ─── Konfiguration ───────────────────────────────────────────────────────────

def load_config() -> dict:
    """Laddar sparad konfiguration (API-nycklar etc.)."""
    try:
        if ELEVENLABS_CONFIG_PATH.exists():
            return json.loads(ELEVENLABS_CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def save_config(config: dict):
    """Sparar konfiguration till disk."""
    ELEVENLABS_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ELEVENLABS_CONFIG_PATH.write_text(
        json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
```

- [ ] **Step 2: Verify syntax**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "import py_compile; py_compile.compile('youtube_transcriber.py', doraise=True); print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add config persistence for API keys"
```

---

### Task 3: Add ElevenLabs API Helper Functions

**Files:**
- Modify: `youtube_transcriber.py` (after config functions, before PDF section)

- [ ] **Step 1: Add the three ElevenLabs API functions**

Insert after `save_config()`:

```python
# ─── ElevenLabs-klient ───────────────────────────────────────────────────────

def elevenlabs_create_dubbing(file_path: Path, api_key: str,
                               target_lang: str = "sv",
                               source_lang: str = "en") -> dict:
    """Skickar en fil till ElevenLabs dubbing API.
    Returnerar {"dubbing_id": str, "expected_duration_sec": float}."""
    import mimetypes
    boundary = f"----WebKitFormBoundary{int(time.time()*1000)}"

    mime_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    file_data = file_path.read_bytes()

    body_parts = []
    # file field
    body_parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: {mime_type}\r\n\r\n".encode("utf-8")
    )
    body_parts.append(file_data)
    body_parts.append(b"\r\n")

    # target_lang field
    body_parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="target_lang"\r\n\r\n'
        f"{target_lang}\r\n".encode("utf-8")
    )

    # source_lang field
    body_parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="source_lang"\r\n\r\n'
        f"{source_lang}\r\n".encode("utf-8")
    )

    # highest_resolution field
    body_parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="highest_resolution"\r\n\r\n'
        f"true\r\n".encode("utf-8")
    )

    # watermark = false
    body_parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="watermark"\r\n\r\n'
        f"false\r\n".encode("utf-8")
    )

    body_parts.append(f"--{boundary}--\r\n".encode("utf-8"))

    body = b"".join(body_parts)

    req = urllib.request.Request(
        f"{ELEVENLABS_API_URL}/dubbing",
        data=body,
        headers={
            "xi-api-key": api_key,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read())


def elevenlabs_get_dubbing_status(dubbing_id: str, api_key: str) -> dict:
    """Hämtar status för ett dubbing-jobb.
    Returnerar dict med 'status', 'error' etc."""
    req = urllib.request.Request(
        f"{ELEVENLABS_API_URL}/dubbing/{dubbing_id}",
        headers={"xi-api-key": api_key},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def elevenlabs_download_dubbed(dubbing_id: str, language_code: str,
                                api_key: str, output_path: Path):
    """Laddar ner den dubbade filen och sparar till output_path."""
    req = urllib.request.Request(
        f"{ELEVENLABS_API_URL}/dubbing/{dubbing_id}/audio/{language_code}",
        headers={"xi-api-key": api_key},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        output_path.write_bytes(resp.read())
```

- [ ] **Step 2: Verify syntax**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "import py_compile; py_compile.compile('youtube_transcriber.py', doraise=True); print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add ElevenLabs dubbing API helper functions"
```

---

## Chunk 2: UI — Dubbing Settings Card

### Task 4: Add Dubbing Settings Card to Download Tab

**Files:**
- Modify: `youtube_transcriber.py:568-589` (settings cards row in `_build_download_tab`)

The current layout has 3 columns: quality, compute, AI correction. We add a 4th column for dubbing.

- [ ] **Step 1: Change the grid to 4 columns**

Change the line:
```python
cards_row.columnconfigure((0, 1, 2), weight=1, uniform="card")
```
to:
```python
cards_row.columnconfigure((0, 1, 2, 3), weight=1, uniform="card")
```

- [ ] **Step 2: Add the dubbing card after the AI card**

After the AI card grid placement (after `self._ai_card.grid(...)` around line 589):

First, change the existing AI card padding from `padx=(8, 0)` to `padx=4` for consistent spacing with the new 4th column:
```python
        self._ai_card.grid(row=0, column=2, sticky="nsew", padx=4)
```

Then add the dubbing card:
```python
        # Dubbing card
        self._dub_card = self._build_setting_card(
            cards_row, "DUBBNING",
            "", "dubbing")
        self._dub_card.grid(row=0, column=3, sticky="nsew", padx=(8, 0))
```

- [ ] **Step 3: Add the "dubbing" card_type handler in `_build_setting_card`**

In `_build_setting_card()`, after the `elif card_type == "ai":` block (before `return card`), add:

```python
        elif card_type == "dubbing":
            # Enable/disable switch
            dub_row = ctk.CTkFrame(card, fg_color="transparent")
            dub_row.pack(fill="x", padx=CARD_PAD, pady=(0, 8))

            self.dub_enabled_var = ctk.BooleanVar(value=False)
            ctk.CTkSwitch(dub_row, text="Aktivera",
                          variable=self.dub_enabled_var,
                          width=48, height=24,
                          font=ctk.CTkFont(size=20),
                          text_color=TEXT_SECONDARY,
                          progress_color=ACCENT
                          ).pack(side="left")

            # API key entry
            ctk.CTkLabel(card, text="ElevenLabs API-nyckel",
                         font=ctk.CTkFont(size=18),
                         text_color=TEXT_LABEL).pack(anchor="w", padx=CARD_PAD, pady=(0, 4))

            config = load_config()
            saved_key = config.get("elevenlabs_api_key", "")

            self.elevenlabs_key_var = ctk.StringVar(value=saved_key)
            key_entry = ctk.CTkEntry(
                card, textvariable=self.elevenlabs_key_var,
                font=ctk.CTkFont(size=18), show="*",
                fg_color=BG_INPUT, border_color=BG_INPUT_BORDER,
                border_width=1, corner_radius=INPUT_RADIUS,
                text_color=TEXT_VALUE, placeholder_text="xi-...")
            key_entry.pack(fill="x", padx=CARD_PAD, pady=(0, 8))

            # Save key button
            ctk.CTkButton(card, text="Spara nyckel", height=32,
                          corner_radius=BTN_RADIUS,
                          font=ctk.CTkFont(size=18),
                          fg_color=BG_GHOST, hover_color=BG_HOVER,
                          text_color=TEXT_SECONDARY,
                          command=self._save_elevenlabs_key
                          ).pack(anchor="w", padx=CARD_PAD, pady=(0, CARD_PAD))
```

- [ ] **Step 4: Add the `_save_elevenlabs_key` method**

Add to the `YouTubeTranscriberApp` class (e.g. near other helper methods):

```python
    def _save_elevenlabs_key(self):
        key = self.elevenlabs_key_var.get().strip()
        if not key:
            messagebox.showwarning("Ingen nyckel", "Ange en ElevenLabs API-nyckel.")
            return
        config = load_config()
        config["elevenlabs_api_key"] = key
        save_config(config)
        self._log("ElevenLabs API-nyckel sparad.")
```

- [ ] **Step 5: Verify syntax**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "import py_compile; py_compile.compile('youtube_transcriber.py', doraise=True); print('OK')"`
Expected: `OK`

- [ ] **Step 6: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add dubbing settings card with API key management"
```

---

## Chunk 3: Pipeline Integration — Dubbing Step

### Task 5: Add `_dub_with_elevenlabs` Method

**Files:**
- Modify: `youtube_transcriber.py` (add method to `YouTubeTranscriberApp` class, near `_correct_with_llm`)

- [ ] **Step 1: Find `_correct_with_llm` for reference**

Read the `_correct_with_llm` method to understand the pattern (status updates, logging, error handling).

- [ ] **Step 2: Add the `_dub_with_elevenlabs` method**

Add to the `YouTubeTranscriberApp` class:

```python
    def _dub_with_elevenlabs(self, video_path: Path) -> Path | None:
        """Dubbar en video/ljudfil via ElevenLabs API. Returnerar sökväg till dubbad fil."""
        api_key = self.elevenlabs_key_var.get().strip()
        if not api_key:
            self._log("VARNING: Ingen ElevenLabs API-nyckel angiven, hoppar över dubbning.")
            return None

        self._set_status("Laddar upp för dubbning...")
        self._log(f"Skickar {video_path.name} till ElevenLabs för dubbning (EN → SV)...")

        try:
            result = elevenlabs_create_dubbing(video_path, api_key,
                                                target_lang="sv", source_lang="en")
            dubbing_id = result["dubbing_id"]
            expected_sec = result.get("expected_duration_sec", 0)
            self._log(f"Dubbing-jobb skapat: {dubbing_id}")
            if expected_sec:
                self._log(f"Beräknad tid: {int(expected_sec)}s")

            # Poll for completion
            self._set_status("Dubbar video...")
            poll_count = 0
            max_polls = 360  # 30 min max (5s interval)
            while poll_count < max_polls:
                if not self.is_running:
                    self._log("Dubbning avbruten av användaren.")
                    return None

                time.sleep(5)
                poll_count += 1

                try:
                    status_data = elevenlabs_get_dubbing_status(dubbing_id, api_key)
                except Exception as e:
                    self._log(f"Statusförfrågan misslyckades: {e}")
                    continue

                status = status_data.get("status", "unknown")

                if status == "dubbed":
                    self._log("Dubbning klar! Laddar ner...")
                    break
                elif "error" in status.lower() or status_data.get("error"):
                    error_msg = status_data.get("error", status)
                    self._log(f"FEL vid dubbning: {error_msg}")
                    return None
                else:
                    if poll_count % 6 == 0:  # Log every 30s
                        self._log(f"  Dubbar... (status: {status}, {poll_count * 5}s)")
            else:
                self._log("FEL: Dubbning tog för lång tid (timeout efter 30 min).")
                return None

            # Download dubbed file
            self._set_status("Laddar ner dubbad fil...")
            dubbed_suffix = video_path.suffix if video_path.suffix in (".mp4", ".mkv") else ".mp4"
            dubbed_path = video_path.with_name(
                video_path.stem + "_sv_dub" + dubbed_suffix)
            elevenlabs_download_dubbed(dubbing_id, "sv", api_key, dubbed_path)
            self._log(f"Dubbad fil sparad: {dubbed_path.name}")
            return dubbed_path

        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8", errors="replace")
            self._log(f"FEL vid dubbning (HTTP {e.code}): {error_body}")
            return None
        except Exception as e:
            self._log(f"FEL vid dubbning: {e}")
            import traceback
            self._log(traceback.format_exc())
            return None
```

- [ ] **Step 3: Verify syntax**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "import py_compile; py_compile.compile('youtube_transcriber.py', doraise=True); print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add _dub_with_elevenlabs method"
```

---

### Task 6: Integrate Dubbing into `_run_pipeline`

**Files:**
- Modify: `youtube_transcriber.py` — `_run_pipeline` method (~line 1749)

- [ ] **Step 1: Add dubbing step for YouTube URLs**

In `_run_pipeline`, the YouTube URL section (around lines 1782-1785) currently looks like:

```python
                        if self.subtitle_embed_var.get() and vf.suffix in (".mkv", ".mp4"):
                            self._embed_subtitles(vf, srt_path)

                        self._set_progress(1.0)
```

Insert the dubbing block BETWEEN the subtitle embed block and `self._set_progress(1.0)`, at the SAME indentation level as the `if self.subtitle_embed_var` block (NOT nested inside it):

```python
                        if self.subtitle_embed_var.get() and vf.suffix in (".mkv", ".mp4"):
                            self._embed_subtitles(vf, srt_path)

                        # Dubbing step (after transcription + correction)
                        if self.dub_enabled_var.get():
                            self._dub_with_elevenlabs(vf)

                        self._set_progress(1.0)
```

- [ ] **Step 2: Add dubbing step for local files**

In the local files section, the code around lines 1817-1835 has an `if/elif` chain for audio vs. video files. Insert the dubbing block AFTER the entire `if/elif` chain and BEFORE `self._set_progress(1.0)` (line 1835), at the same indentation level:

```python
                        # ... (existing if/elif chain for audio/video files ends here)

                        # Dubbing step
                        if self.dub_enabled_var.get():
                            if lf.suffix.lower() in SUPPORTED_AUDIO_EXT:
                                dub_target = video_path if video_path else lf
                            else:
                                dub_target = lf
                            self._dub_with_elevenlabs(dub_target)

                        self._set_progress(1.0)
```

Note: `video_path` is only defined inside the `if lf.suffix.lower() in SUPPORTED_AUDIO_EXT:` branch, so we must check the suffix first to avoid a NameError.

- [ ] **Step 3: Verify syntax**

Run: `cd E:/YouTubeTranscriber && venv/Scripts/python.exe -c "import py_compile; py_compile.compile('youtube_transcriber.py', doraise=True); print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: integrate dubbing into pipeline"
```

---

## Chunk 4: Build & Documentation

### Task 7: Build Exe and Test

**Files:**
- No file changes — build verification

- [ ] **Step 1: Kill any running instance**

```bash
taskkill /f /im YouTubeTranscriber.exe 2>/dev/null; echo "done"
```

- [ ] **Step 2: Build the exe**

```bash
cd E:/YouTubeTranscriber && venv/Scripts/python.exe -m PyInstaller YouTubeTranscriber.spec
```
Expected: Build completes without errors, exe at `dist/YouTubeTranscriber.exe`

- [ ] **Step 3: Commit**

```bash
git add -A
git commit -m "build: rebuild exe with dubbing feature"
```

---

### Task 8: Update CLAUDE.md

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Add dubbing documentation to CLAUDE.md**

Add the following section after the "## Korrigeringsprompt (Qwen2.5)" section:

```markdown
## ElevenLabs-dubbning
- **Funktion**: Dubbar engelska videor/ljud till svenska med ElevenLabs API (EN -> SV)
- **API**: POST `/v1/dubbing` (multipart/form-data), GET `/v1/dubbing/{id}` (poll), GET `/v1/dubbing/{id}/audio/sv` (download)
- **API-nyckel**: Sparas i `~/.cache/youtube_transcriber/config.json` (klartext, lokal fil)
- **Sprak**: source_lang="en", target_lang="sv", highest_resolution=true
- **Polling**: 5s intervall, timeout 30 min (360 polls), loggar var 30:e sekund
- **Output**: `<filnamn>_sv_dub.mp4` i samma mapp som originalfilen
- **Krav**: ElevenLabs-konto + API-nyckel (Starter-plan eller hogre)
- **Inga nya beroenden**: Anvander stdlib urllib.request for HTTP, multipart/form-data manuellt
- **UI**: 4:e settings-kort "DUBBNING" med switch + API-nyckel-falt + spara-knapp
```

- [ ] **Step 2: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: document ElevenLabs dubbing feature"
```
