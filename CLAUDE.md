# YouTube Transcriber - CLAUDE.md

## Projektbeskrivning
Portabel Windows-app (.exe) som laddar ner YouTube-videor och transkriberar dem till svenska SRT-filer.
Mattelärare använder den för att studera föreläsningsstilar: ta snapshots av tavlan + exportera PDF med transkription.

## Teknisk stack
- **GUI**: CustomTkinter (dark mode)
- **Nedladdning**: yt-dlp (video, spellistor, kanaler)
- **Transkribering**: faster-whisper med `KBLab/kb-whisper-large` (~3 GB, cachas i `~/.cache/youtube_transcriber/models/`)
- **AI-korrigering**: Ollama (localhost:11434) + Qwen3.5:9b – strikt "minimal change"-prompt, dropdown (CTkComboBox) för modellval
- **Videoförhandsgranskning**: OpenCV (cv2) + PIL/Pillow
- **PDF-export**: fpdf2 med Unicode-font (DejaVu/Arial fallback)
- **Paketering**: PyInstaller (--onedir --windowed), exe i `dist/YouTubeTranscriber.exe`
- **Python**: 3.12.10, venv i `venv/`

## Arkitektur (youtube_transcriber.py, ~1100 rader)
- `YouTubeTranscriberApp(ctk.CTk)` – huvudfönstret med alla inställningar, nedladdning, transkribering
- `PreviewWindow(ctk.CTkToplevel)` – förhandsgranskare: slider, navigeringsknappar, snapshots, PDF-export
- `TranscriptPDF(FPDF)` – PDF-klass med Unicode-font och header/footer
- `export_pdf()` – skapar PDF med snapshot-bilder + transkription filtrerad till senaste snapshot-tid
- Hjälpfunktioner: `parse_srt_file()`, `segments_to_srt()`, `ollama_generate()`, `ollama_is_available()`, `ollama_has_model()`

## Viktiga designbeslut
1. **Allt 100% lokalt** – inga API-nycklar, ingen molntjänst
2. **Snapshots** lagras som `self.snapshots = []` lista av `(tid, PIL.Image)` tupler, sorterade kronologiskt
3. **PDF-export** inkluderar bara transkription fram till senaste snapshotens tidpunkt (`latest_time = max(t for t, _ in self.snapshots)`)
4. **Ollama-korrigering** använder batch_size=5 segment, temperature=0.1, strikt system-prompt med 8 regler
5. **CUDA fallback** – fångar CUDA-fel både vid modelladdning OCH under transkribering, faller tillbaka till CPU int8
6. **ffmpeg** – detekteras både i PATH och bundlat med exe

## Whisper-inställningar
beam_size=10, best_of=5, patience=2.0, temperature=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
word_timestamps=True, vad_filter=True, language="sv"

## COMPUTE_TYPES (dropdown-etiketter med kvantitativ info)
- `"GPU Balanserad - 30x realtid, 99% kvalitet [Rekommenderad]"` → (cuda, float16)
- `"GPU Snabbast - 50x realtid, 97% kvalitet"` → (cuda, int8_float16)
- `"CPU Standard - 2x realtid, 97% kvalitet"` → (cpu, int8)
- `"CPU Precision - 0.5x realtid, 100% kvalitet"` → (cpu, float32)

## Kända problem med Edit-verktyget
Svenska tecken (åäö) kan inte skrivas pålitligt med Edit-verktyget.
**Lösning**: Använd Python-skript via Bash för att göra string replacements:
```bash
venv/Scripts/python.exe -c "
content = open('youtube_transcriber.py', 'r', encoding='utf-8').read()
content = content.replace('gammal text', 'ny text med \u00e5\u00e4\u00f6')
open('youtube_transcriber.py', 'w', encoding='utf-8').write(content)
"
```

## Byggprocess
```bash
# Bygg exe (VIKTIGT: använd venv python, inte system-python):
cd E:/YouTubeTranscriber
taskkill /f /im YouTubeTranscriber.exe  # Döda eventuellt körande instans
venv/Scripts/python.exe -m PyInstaller YouTubeTranscriber.spec
# Exe hamnar i dist/YouTubeTranscriber.exe (onedir-läge)
# VIKTIGT: Bygg ALLTID om exe efter kodändringar - användaren testar via exe
```

## Användarens hårdvara
- RTX 4090 (24 GB VRAM)
- Windows 11
- ffmpeg redan i PATH

## Saker som INTE ska finnas
- **Ordlista/wordlist** – användaren sa att det är onödigt, funktionen är borttagen
- **Backup av original-transkription** (.original.srt) – onödigt när den korrigerade versionen är bättre
- **Vaga etiketter** utan kvantitativ info i dropdowns
- **Onödig komplexitet** – håll det enkelt

## Korrigeringsprompt (Qwen2.5)
Strikt "minimal change"-filosofi:
- Rätta BARA uppenbara stavfel och hörfel
- Lägg till skiljetecken där det behövs
- ÄNDRA INTE talspråk till skriftspråk (behåll "dom", "nåt" etc.)
- ÄNDRA INTE betydelsen, ordföljden
- LÄGG INTE TILL eller TA BORT ord

## Filer
- `youtube_transcriber.py` – all kod (enda källfilen)
- `requirements.txt` – customtkinter, yt-dlp, faster-whisper
- `INSTALLERA.md` – installationsdokumentation
- `ordlista.txt` – BORTTAGEN, ska inte finnas
- `YouTubeTranscriber.spec` – PyInstaller spec-fil
