# Local File Transcription Support

**Date:** 2026-03-23
**Status:** Draft (v2)

## Summary

Add support for transcribing local audio and video files, not just YouTube URLs. Users select files via a file chooser button in the existing download tab. The transcription pipeline reuses all existing Whisper + LLM correction logic. For audio files, a video with waveform visualization is automatically created with embedded subtitles.

## Supported Formats

- **Video:** mp4, mkv, avi, mov, webm
- **Audio:** mp3, wav, flac, m4a, ogg, wma

## UI Changes

All changes are in `_build_download_tab()` in the existing download tab:

1. **Label update:** Change "YouTube-lank (video, spellista eller kanal):" to a broader label that includes local files.
2. **"Valj lokala filer..." button:** Added to `hint_frame` alongside the existing "Klistra in" button. Opens `filedialog.askopenfilenames` with file filter:
   ```python
   filetypes = [
       ("Video/Audio", "*.mp4 *.mkv *.avi *.mov *.webm *.mp3 *.wav *.flac *.m4a *.ogg *.wma"),
       ("All files", "*.*"),
   ]
   ```
3. **Hint text update:** Update the tip text to mention local files.
4. **Validation message update:** Change "Klistra in minst en YouTube-lank" to include local files.
5. **Selected files** are inserted into the URL textbox as absolute paths, one per line (same format as URLs).

No new tabs, no new dependencies.

## Pipeline Changes

### `_start()`

Parse the textbox content line by line. Classify each line:
- Lines starting with `http://` or `https://` -> URLs (existing flow)
- Lines that are valid file paths on disk -> local files
- Other lines -> warn and skip

Validate that local file paths exist and have a supported extension. Pass both lists to `_run_pipeline()`.

### `_run_pipeline(self, urls, local_files, output_dir)`

Updated signature adds `local_files: list[Path]` while keeping existing `urls` and `output_dir` parameters.

**URL processing** (unchanged): download via yt-dlp, then transcribe.

**Local file processing** (new): Skip download. Each local file is passed directly to `_transcribe()`. The rest of the pipeline (LLM correction, subtitle embedding) works identically. For audio files, after transcription and LLM correction, automatically generate a video with waveform visualization and embed subtitles into it.

**Processing order:** URLs first, then local files. This is arbitrary -- both could be interleaved, but sequential is simpler.

### SRT Output Location

For local files: SRT is saved next to the original file (this is already the behavior of `_transcribe()` which does `video_path.with_suffix(".srt")`). No code change needed for this.

**Write permission fallback:** If writing next to the source file fails (e.g., read-only network share), fall back to saving the SRT in the configured output directory and log a warning.

For YouTube downloads: unchanged (saved in output directory).

### Audio Files & `_transcribe()`

faster-whisper natively accepts both video and audio files -- `_transcribe()` passes the file path directly to `whisper_model.transcribe()` with no ffmpeg extraction step. **No changes to `_transcribe()` are needed.**

### Audio-to-Video with Waveform Visualization

When a local audio file is transcribed, automatically create a video file with:

1. **Waveform visualization:** Use ffmpeg's `showwaves` filter to render an animated waveform of the audio. The waveform is displayed as a centered visualization on a dark background.
2. **Output format:** MP4 (H.264 video + AAC audio), saved next to the original audio file as `<filename>_video.mp4`.
3. **Resolution:** 1920x1080 (Full HD).
4. **Subtitle embedding:** After the video is created, embed the SRT subtitles into it using the existing `_embed_subtitles()` method.

**Implementation:** New method `_audio_to_video(audio_path, srt_path)` that:
- Runs ffmpeg with `showwaves` filter to create the video
- Returns the path to the created video file
- The existing `_embed_subtitles()` is then called on the resulting video

**ffmpeg command concept:**
```
ffmpeg -i audio.mp3 -filter_complex "[0:a]showwaves=s=1920x1080:mode=cline:rate=25:colors=0x3B82F6:scale=sqrt[v]" -map "[v]" -map 0:a -c:v libx264 -preset fast -crf 23 -c:a aac -b:a 192k -shortest output_video.mp4
```

This uses:
- `showwaves` filter: renders the audio waveform as video frames
- `mode=cline`: centered line style (clean look)
- `colors=0x3B82F6`: blue waveform matching the app's accent color
- `scale=sqrt`: better visual dynamic range
- `rate=25`: 25 fps video output

### Progress Reporting

For local files that skip the download step, adjust the progress range: use 0-75% for transcription instead of the usual 40-75% range used after downloads. This prevents the progress bar from jumping awkwardly.

### Whisper Model Lifecycle

The Whisper model may be unloaded from GPU before LLM correction. Add a guard `if self.whisper_model is None: self._load_model()` before each `_transcribe()` call inside both the URL and local file loops. This also fixes a pre-existing bug with multi-file YouTube playlists.

## What Stays the Same

- All Whisper settings (beam_size, vad_filter, language, compute type)
- LLM correction pipeline
- Subtitle embedding logic (reused for audio-to-video output)
- Preview tab functionality
- Stop/cancel behavior

## Error Handling

- Non-existent file paths: warn in log, skip the file, continue with remaining files
- Unsupported file extensions: warn in log, skip
- Mixed input (URLs + local files): process both, URLs first then local files
- Write permission errors for SRT: fall back to output directory
- ffmpeg failure during audio-to-video: log error, skip video creation but keep the SRT

## No New Dependencies

All functionality uses existing libraries (faster-whisper, ffmpeg, customtkinter, opencv). The waveform visualization uses ffmpeg's built-in `showwaves` filter -- no new Python packages needed.
