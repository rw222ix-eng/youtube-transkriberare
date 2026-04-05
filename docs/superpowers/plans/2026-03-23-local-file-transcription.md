# Local File Transcription - Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Allow users to transcribe local video/audio files in addition to YouTube URLs. For audio files, automatically create a video with waveform visualization and embedded subtitles.

**Architecture:** Add a file chooser button to the existing download tab UI. Extend `_start()` to classify input as URLs vs local file paths. Extend `_run_pipeline()` to process local files by skipping the download step and going directly to transcription. For audio files, use ffmpeg's `showwaves` filter to generate a video with waveform visualization.

**Tech Stack:** CustomTkinter (filedialog), faster-whisper, existing pipeline.

**Spec:** `docs/superpowers/specs/2026-03-23-local-file-transcription-design.md`

---

## File Structure

Only one file is modified: `youtube_transcriber.py`

Changes are localized to:
- Constants section (~line 40): add `SUPPORTED_EXTENSIONS` constant
- `_build_download_tab()` (lines 350-472): UI changes (label, button, hint)
- New method `_browse_local_files()`: file chooser handler
- `_start()` (lines 1309-1322): input classification logic
- `_run_pipeline()` (lines 1324-1376): add local file processing loop
- `_transcribe()` (lines 1144-1187): add progress offset parameter

No new files. No new dependencies.

---

## Chunk 1: Constants and UI

### Task 1: Add supported file extensions constant

**Files:**
- Modify: `youtube_transcriber.py:39` (after `DEFAULT_OUTPUT`)

- [ ] **Step 1: Add the constant**

Add after line 39 (`DEFAULT_OUTPUT = ...`):

```python
SUPPORTED_VIDEO_EXT = {".mp4", ".mkv", ".avi", ".mov", ".webm"}
SUPPORTED_AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".wma"}
SUPPORTED_EXTENSIONS = SUPPORTED_VIDEO_EXT | SUPPORTED_AUDIO_EXT
```

- [ ] **Step 2: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add supported file extension constants for local file transcription"
```

### Task 2: Update download tab UI

**Files:**
- Modify: `youtube_transcriber.py:360-371` (label, hint, button in `_build_download_tab`)

- [ ] **Step 1: Update the label text**

Change line 360 from:
```python
ctk.CTkLabel(url_frame, text="YouTube-länk (video, spellista eller kanal):",
```
to:
```python
ctk.CTkLabel(url_frame, text="YouTube-länk eller lokala filer:",
```

- [ ] **Step 2: Update hint text**

Change line 368 from:
```python
ctk.CTkLabel(hint_frame, text="Tips: Flera länkar (en per rad) for batch",
```
to:
```python
ctk.CTkLabel(hint_frame, text="Tips: YouTube-länkar eller lokala filer (en per rad)",
```

- [ ] **Step 3: Add "Välj filer..." button**

After the "Klistra in" button (line 371), add:
```python
ctk.CTkButton(hint_frame, text="Välj filer...", width=90, height=28,
              command=self._browse_local_files).pack(side="right", padx=(0, 5))
```

- [ ] **Step 4: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: update download tab UI for local file support"
```

### Task 3: Add `_browse_local_files()` method

**Files:**
- Modify: `youtube_transcriber.py` (add method after `_paste_clipboard` at line 626)

- [ ] **Step 1: Add the method**

Add after `_paste_clipboard()` (after line 626):

```python
def _browse_local_files(self):
    filetypes = [
        ("Video/Audio", "*.mp4 *.mkv *.avi *.mov *.webm *.mp3 *.wav *.flac *.m4a *.ogg *.wma"),
        ("Alla filer", "*.*"),
    ]
    files = filedialog.askopenfilenames(title="Välj video-/ljudfiler", filetypes=filetypes)
    if files:
        current = self.url_entry.get("1.0", "end").strip()
        new_text = "\n".join(files)
        if current:
            new_text = current + "\n" + new_text
        self.url_entry.delete("1.0", "end")
        self.url_entry.insert("1.0", new_text)
```

- [ ] **Step 2: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add file chooser method for local files"
```

---

## Chunk 2: Pipeline Logic

### Task 4: Update `_start()` to classify input

**Files:**
- Modify: `youtube_transcriber.py:1309-1322` (`_start` method)

- [ ] **Step 1: Replace `_start()` method**

Replace the current `_start()` (lines 1309-1322) with:

```python
def _start(self):
    text = self.url_entry.get("1.0", "end").strip()
    if not text:
        messagebox.showwarning("Ingen input", "Klistra in en YouTube-länk eller välj lokala filer.")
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
                self._log(f"VARNING: Filen finns inte, hoppar över: {line}")
                continue
            if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
                self._log(f"VARNING: Format stöds ej ({p.suffix}), hoppar över: {p.name}")
                continue
            local_files.append(p)

    if not urls and not local_files:
        messagebox.showwarning("Ingen input", "Inga giltiga länkar eller filer hittades.")
        return

    output_dir = Path(self.output_var.get())
    output_dir.mkdir(parents=True, exist_ok=True)

    self._set_running(True)
    self.is_running = True
    thread = threading.Thread(
        target=self._run_pipeline, args=(urls, local_files, output_dir), daemon=True)
    thread.start()
```

- [ ] **Step 2: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: classify input as URLs vs local files in _start()"
```

### Task 5: Update `_run_pipeline()` to handle local files

**Files:**
- Modify: `youtube_transcriber.py:1324-1376` (`_run_pipeline` method)

- [ ] **Step 1: Replace `_run_pipeline()` method**

Replace the current `_run_pipeline()` (lines 1324-1376) with:

```python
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

                    if self.llm_correct_var.get() and segments:
                        if self.whisper_model is not None:
                            del self.whisper_model
                            self.whisper_model = None
                            import gc; gc.collect()
                        srt_path = self._correct_with_llm(srt_path, segments)

                    # For audio files: create video with waveform + embed subtitles
                    if lf.suffix.lower() in SUPPORTED_AUDIO_EXT:
                        video_path = self._audio_to_video(lf)
                        if video_path and self.subtitle_embed_var.get():
                            self._embed_subtitles(video_path, srt_path)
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
```

- [ ] **Step 2: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: extend _run_pipeline() to process local files"
```

### Task 6: Add `progress_offset` parameter to `_transcribe()`

**Files:**
- Modify: `youtube_transcriber.py:1144-1187` (`_transcribe` method)

- [ ] **Step 1: Update `_transcribe()` signature and progress calculation**

Change line 1144 from:
```python
def _transcribe(self, video_path: Path) -> tuple[Path, list[dict]]:
```
to:
```python
def _transcribe(self, video_path: Path, progress_offset: float = 0.4) -> tuple[Path, list[dict]]:
```

Change line 1164 from:
```python
pct = 0.4 + (s.end / dur) * 0.35
```
to:
```python
pct = progress_offset + (s.end / dur) * (0.75 - progress_offset)
```

This way: YouTube files use default offset 0.4 (40-75%), local files pass offset 0.0 (0-75%).

- [ ] **Step 2: Add SRT write-permission fallback**

Replace line 1185 (`srt_path.write_text(...)`) with:

```python
try:
    srt_path.write_text(srt_content, encoding="utf-8")
except PermissionError:
    fallback = Path(self.output_var.get()) / srt_path.name
    self._log(f"VARNING: Kan inte skriva till {srt_path.parent}, sparar i {fallback.parent}")
    fallback.write_text(srt_content, encoding="utf-8")
    srt_path = fallback
```

- [ ] **Step 3: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add progress_offset and SRT write fallback to _transcribe()"
```

### Task 7: Add `_audio_to_video()` method

**Files:**
- Modify: `youtube_transcriber.py` (add method after `_embed_subtitles`, around line 1307)

- [ ] **Step 1: Add the method**

Add the `_audio_to_video()` method:

```python
def _audio_to_video(self, audio_path: Path) -> Path | None:
    """Create a video with waveform visualization from an audio file."""
    video_path = audio_path.with_name(f"{audio_path.stem}_video.mp4")
    self._log(f"Skapar video med vågform från: {audio_path.name}")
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
```

- [ ] **Step 2: Commit**

```bash
git add youtube_transcriber.py
git commit -m "feat: add _audio_to_video() with waveform visualization"
```

---

## Chunk 3: Build and Test

### Task 8: Build exe and manual test

**Files:**
- Build: `dist/YouTubeTranscriber.exe`

- [ ] **Step 1: Kill any running instance**

```bash
taskkill /f /im YouTubeTranscriber.exe 2>/dev/null || true
```

- [ ] **Step 2: Build exe**

```bash
cd E:/YouTubeTranscriber && venv/Scripts/python.exe -m PyInstaller YouTubeTranscriber.spec
```

- [ ] **Step 3: Verify the exe launches**

Launch `dist/YouTubeTranscriber.exe` and verify:
- The label says "YouTube-länk eller lokala filer:"
- The "Välj filer..." button appears next to "Klistra in"
- Clicking "Välj filer..." opens a file dialog with Video/Audio filter
- Selecting files inserts their paths into the textbox
- The hint text mentions local files

- [ ] **Step 4: Test with a local video file**

Select a local .mp4 file, click "Ladda ner & transkribera", verify:
- Progress bar starts from 0% (not 40%)
- Transcription produces an SRT file next to the original
- LLM correction works if enabled
- If subtitle embedding is on: original file is NOT destroyed (a copy in output dir gets subtitles)

- [ ] **Step 5: Test with a local audio file**

Select a local .mp3 or .wav file, verify:
- Transcription works without errors
- SRT file is created next to the audio file
- A `_video.mp4` file is created with waveform visualization
- The video has embedded subtitles
- The video plays correctly with audio and waveform animation

- [ ] **Step 6: Commit final state**

```bash
git add youtube_transcriber.py
git commit -m "feat: local file transcription support complete"
```
