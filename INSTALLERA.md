# YouTube Transcriber – Installation & Användning

## Snabbstart (kör direkt med Python)

```bash
# 1. Installera Python 3.10+ från python.org (bocka i "Add to PATH")

# 2. Öppna terminal i denna mapp och kör:
pip install -r requirements.txt

# 3. Starta programmet:
python youtube_transcriber.py
```

## Bygga till portabel EXE

### Förutsättningar
- Python 3.10 eller nyare
- Windows 10/11
- NVIDIA GPU rekommenderas (men CPU fungerar)

### Steg 1: Installera CUDA (valfritt, för GPU-acceleration)
Om du har ett NVIDIA-grafikkort:
1. Installera [CUDA Toolkit 12.x](https://developer.nvidia.com/cuda-downloads)
2. Installera [cuDNN](https://developer.nvidia.com/cudnn)

### Steg 2: Ladda ner ffmpeg
1. Gå till https://www.gyan.dev/ffmpeg/builds/
2. Ladda ner "ffmpeg-release-essentials.zip"
3. Extrahera och kopiera `ffmpeg.exe` till denna mapp

### Steg 3: Bygg EXE
```bash
# Dubbelklicka på build.bat
# ELLER kör manuellt:
build.bat
```

### Steg 4: Använd
1. EXE-filen finns i `dist/YouTubeTranscriber.exe`
2. Kopiera den + `ffmpeg.exe` till valfri mapp
3. Dubbelklicka och kör!
4. Modellen (~3 GB) laddas ner automatiskt första gången

## Så fungerar det

1. **Klistra in** en YouTube-länk (video, spellista eller kanal)
2. **Välj kvalitet** (Max = 8K/4K med bästa codec)
3. **Klicka** "Ladda ner & transkribera"
4. Programmet:
   - Laddar ner videon i vald kvalitet via **yt-dlp**
   - Extraherar ljudet
   - Kör **KBLab/kb-whisper-large** (specialtränad på svenska)
   - Skapar en **.srt-fil** med perfekta tidsstämplar
5. Klart! Video + SRT hamnar i vald utdatamapp

## FAQ

**Q: Hur lång tid tar transkriberingen?**
- GPU (RTX 3060+): ~1-2 min per timme video
- CPU: ~10-20 min per timme video

**Q: Hur stor är modellen?**
~3 GB. Laddas ner en gång och cachas i `~/.cache/youtube_transcriber/models/`

**Q: Fungerar det med dialekter?**
KB-Whisper-large är tränad på 50 000+ timmar svensk taldata inkl. dialekter.
Den klarar de flesta svenska dialekter betydligt bättre än OpenAI Whisper.

**Q: Kan jag transkribera lokala filer?**
Inte i nuvarande version, men stöd kan enkelt läggas till.
