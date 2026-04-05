# YouTube Transcriber - UI/UX Redesign

## Syfte

Modernisera gränssnittet för YouTube Transcriber med fokus på:
- Ren, minimalistisk design (Notion/Linear-inspirerad)
- Tydlig visuell hierarki
- Läsbarhet från 4-5 meters avstånd på 55" 4K TV
- Förbättrad preview-tabb med bättre navigation och snapshot-hantering

## Approach

**Hybrid CustomTkinter** - behålla CTk som ramverk men använda Canvas-tricks och custom widgets för att uppnå modern känsla. Ingen ramverksbyte.

## Designbeslut

### Inte i scope
- Flödesändringar (steg 4 i brainstorming - fungerar bra redan)
- Ny funktionalitet
- Ordlista eller andra borttagna features
- Nya beroenden (ingen tkinterdnd2 etc)

### Bevarade beteenden
- Befintliga disabled/error-states bevaras (disabled knappar, statusfärger)
- Windows-only antagande (Consolas font, etc)

---

## 1. Visuell Stil

### Färgpalett

| Syfte | Färg | Hex |
|-------|------|-----|
| Bakgrund (app) | Djupt mörk | `#0f0f14` |
| Bakgrund (kort) | Mörk sektion | `#111118` |
| Kort-border | Subtil | `#1a1a25` |
| Accent primär | Indigo | `#6366f1` |
| Accent ljus | Indigo ljus | `#818cf8` |
| Text primär | Ljusgrå | `#e8e8ed` |
| Text sekundär | Grå | `#888888` |
| Text label | Dämpad | `#555555` |
| Framgång (status-dot) | Grön | `#4ade80` |
| Hover-accent | Indigo hover | `#4f46e5` |

Bort med: skrikig grön (#1a7f37), skrikig röd (#c93c37), stark blå (#2563eb). Ersätts av indigo-skalan + subtila varianter.

### Förberäknade rgba-värden (mot #0f0f14 bakgrund)

| CSS rgba | Solid hex |
|----------|-----------|
| `rgba(99,102,241,0.12)` | `#191a30` |
| `rgba(255,255,255,0.04)` | `#171720` |
| `rgba(255,255,255,0.06)` | `#1c1c23` |
| `rgba(255,255,255,0.03)` | `#141419` |
| `rgba(255,255,255,0.08)` | `#1f1f27` |

### Typografi (4K TV-optimerad, 55" från 4-5m)

| Element | Storlek | Vikt | Extra |
|---------|---------|------|-------|
| App-titel | 48px | Bold | letter-spacing: -0.5px |
| Tabb-labels | 28px | Medium | |
| Kort-labels | 22px | Medium | uppercase, letter-spacing: 0.5px |
| Kort-värden | 28px | Semibold | |
| CTA-knapp | 32px | Bold | |
| Status/logg | 24px | Regular | |
| URL-input | 26px | Regular | |
| Preview tidstämplar | 28px | Mono (Consolas) | |
| Preview subtextning | 32px | Semibold | |
| Snapshot-tidstämplar | 24px | Regular | |
| Transkriptionstext | 24px | Regular | |

### Spacing & Dimensioner

- Knappar: minst 56px höga
- Kort-padding: 20px
- Gap mellan kort: 12-16px
- Yttre marginaler: 24px
- Border-radius: 12px (kort), 10px (inputs), 8px (knappar)
- Fönster startar maximerat på 4K

---

## 2. Huvudtabb: Transkribera

### Layout (top-down)

```
+----------------------------------------------------------+
|  YouTube Transcriber              [Transkribera] [Granska]|  <- Header
+----------------------------------------------------------+
|  +------------------------------------------------------+|
|  | Klistra in YouTube-länk eller dra filer hit           ||  <- URL-kort
|  | [https://youtube.com/watch?v=...                    ] ||
|  | [📋 Klistra in]  [📁 Välj filer]                     ||
|  +------------------------------------------------------+|
|                                                          |
|  +----------------+ +----------------+ +----------------+|
|  | KVALITET       | | BERÄKNING      | | AI-KORRIGERING ||  <- 3 inställningskort
|  | Max (8K/4K)  ▾ | | GPU · 30x    ▾ | | ● Qwen 3.5  ▾ ||
|  +----------------+ +----------------+ +----------------+|
|                                                          |
|  [============ Starta transkribering → ================] |  <- CTA
|                                                          |
|  +------------------------------------------------------+|
|  | SPARA TILL                                            ||  <- Utmatningskort
|  | C:\Users\...\Videos\YouTubeTranscriber       [Bläddra]||
|  +------------------------------------------------------+|
|                                                          |
|  +------------------------------------------------------+|
|  | Redo att börja                           Logg ▾      ||  <- Statusbar
|  | ▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔ (progressbar)||
|  +------------------------------------------------------+|
+----------------------------------------------------------+
```

### Komponenter i detalj

**Header:**
- App-titel vänsterställd (48px bold)
- Tabb-pills högerställda: aktiv tabb har bg `#191a30` + color `#818cf8`, inaktiv har bg `#171720` + color `#555`
- Ingen subtitel ("yt-dlp + KB-Whisper + Qwen2.5" tas bort - onödig info)
- **Implementation**: CTkTabview ersätts med två CTkButtons i headern + två CTkFrames. `_switch_tab(name)` gör `pack_forget` på inaktiv frame och `pack` på aktiv. Pill-knapparna uppdaterar sin fg_color/text_color.

**URL-kort:**
- Ett CTkFrame med bg `#111118`, border `1px #1a1a25`, border-radius 12px
- Placeholder-text "Klistra in YouTube-länk eller dra filer hit" (26px, #555)
- CTkTextbox inuti med bg `#0f0f14`, border `1px #222233`
- Två ghost-buttons under: "Klistra in" och "Välj filer" med bg `rgba(255,255,255,0.06)`, text `#999`

**Inställningskort (3 st i rad):**
- Varje kort: CTkFrame, bg `#111118`, border `1px #1a1a25`, padding 20px
- Överst: uppercase label (22px, #555, letter-spacing 0.5px)
- Under: aktuellt värde (28px, #c8c8d0, semibold)
- AI-korrigeringskortet har en grön dot (6x6 ellips) + "Qwen 3.5"
- ▾-pil till höger indikerar att kortet är klickbart

**Expanderade inställningar (vid klick) - alla kort expanderar inline:**
- Klick på kortet gör `pack()` på dolda barn-widgets inuti kortet
- **Kvalitet**: CTkOptionMenu med alla presets + checkboxar för "Bädda in undertext" och "Behåll ljudfil"
- **Beräkning**: CTkOptionMenu med compute types
- **AI-korrigering**: CTkSwitch on/off + CTkComboBox för modellval + statustext (igång/saknas/offline)
- Nytt klick på kortet (eller klick utanför) kollapsar tillbaka med `pack_forget()`

**Utmatningskort (Spara till):**
- CTkFrame, bg `#111118`, border `1px #1a1a25`, padding 20px
- Label "SPARA TILL" (22px uppercase, #555)
- CTkEntry med aktuell sökväg (24px, #c8c8d0) + "Bläddra" CTkButton högerställd
- Samma stil som övriga kort

**CTA-knapp:**
- Full bredd, 56px hög, border-radius 10px
- Bakgrund: `#6366f1` (solid, inte gradient - CTk stödjer inte gradient)
- Hover: `#4f46e5`
- Text: "Starta transkribering" 32px bold vit
- Under körning: knappen byter till "Stoppa..." med bg `#dc2626` (subtil röd)

**Status-bar:**
- CTkFrame, bg `#111118`, border `1px #1a1a25`
- Vänster: statustext (24px, #888)
- Höger: "Logg ▾" toggle-knapp (24px, #555)
- Under: CTkProgressBar, indigo-färgad
- Vid klick på "Logg ▾": expanderar ett CTkTextbox med Consolas 24px

### Borttagna/förenklade element

| Nuvarande | Nytt |
|-----------|------|
| "Transkribera till SRT" checkbox | Alltid på (det är appens syfte) |
| "Bädda in undertext i video" checkbox | Flyttas till expanderad inställning under Kvalitet-kortet |
| "Behåll separat ljudfil" checkbox | Flyttas till expanderad inställning under Kvalitet-kortet |
| Ollama-modell dropdown (alltid synlig) | Gömd i AI-korrigeringskortet |
| Ollama status-label | Integrerad i AI-korrigeringskortet som dot + text |
| Stoppa-knapp (alltid synlig) | Visas bara under körning, ersätter CTA |
| Logg (alltid synlig, 200px) | Gömd bakom toggle, expanderar vid behov |

---

## 3. Preview-tabb: Granska

### Layout (top-down)

```
+----------------------------------------------------------+
|  +------------------------------------------------------+|
|  |                                                      ||
|  |                   VIDEO CANVAS                       ||  <- Stor, tar mesta ytan
|  |                                                      ||
|  |  [Den här formeln visar att...]     <- overlay text  ||
|  +------------------------------------------------------+|
|                                                          |
|  02:15  ▔▔▔▔▔▔▔▔▔▔████▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔▔  12:34 |  <- Tidslinje
|                                                          |
|  +------------------------------------------------------+|
|  |      <<    <    [ ▶ ]    >    >>        [Snapshot]   ||  <- Transport
|  +------------------------------------------------------+|
|                                                          |
|  +------------------------------------------------------+|
|  | SNAPSHOTS (3)                    TRANSKRIPTION        ||
|  | [thumb1] [thumb2] [thumb3]  | [02:15] Den här...     ||  <- Botten
|  |  02:15    05:30    08:44    | [02:30] Och så...      ||
|  |                              | [02:45] Vi kan se...   ||
|  | [Rensa alla]                 |                        ||
|  +------------------------------------------------------+|
|                                                          |
|  [============== Exportera PDF ========================] |  <- Export
+----------------------------------------------------------+
```

### Komponenter i detalj

**Video Canvas:**
- Maximerar tillgängligt utrymme (expand i båda riktningar)
- tk.Canvas med bg `#000000`
- **Subtitle overlay**: Aktuellt segment visas som overlay längst ner i videon istället för separat label. Implementeras med Canvas `create_rectangle(fill='#000000', stipple='gray50')` för semi-transparent bakgrund + `create_text` med vit text 32px semibold ovanpå. Uppdateras i `_pv_display_frame()` efter att bilden ritats.

**Tidslinje:**
- CTkSlider med custom färger: track `#222233`, progress `#6366f1`
- Tidstämplar vänster/höger i Consolas 28px, #888

**Transport-bar:**
- CTkFrame, bg `#111118`, centrerad layout
- Navigeringsknappar: << < > >> som 48px breda knappar med text 28px
- Play/Pause: CTkButton 56x56 med `corner_radius=28` (approximativt cirkulär), bg `#6366f1`, vit ikon
- Snapshot-knapp: högerställd, outline-stil (border `#6366f1`, text `#818cf8` 24px)
- Knappar har 8px gap

**Botten-sektion (Snapshots + Transkription):**
- Ett gemensamt CTkFrame, bg `#111118`, delat 40/60
- **Snapshots (vänster):**
  - Label "SNAPSHOTS" (22px uppercase) + badge med antal (indigo cirkel)
  - Thumbnails genereras vid capture: `PIL.Image.resize((80,50))`, renderas som CTkImage i CTkLabel
  - Alla thumbnails i en horisontell CTkScrollableFrame (scrollbar vid >4 snapshots)
  - Aktiv/senaste snapshot markerad med indigo border (2px)
  - "Rensa alla" som liten textknapp (inte röd - använd #888 text)
- **Transkription (höger):**
  - Label "TRANSKRIPTION" (22px uppercase)
  - CTkTextbox med segment: `[MM:SS] text` format, 24px
  - Tidstämplar i #818cf8, text i #ccc
  - Auto-scroll till aktuellt segment under uppspelning

**Export-knapp:**
- Full bredd, 56px hög
- Outline-stil: bg `#111118`, border 1px `#6366f1`, text `#818cf8` 28px
- Distinkt från CTA (outline vs filled) - sekundär action

### Förbättringar jämfört med nuvarande

| Nuvarande | Nytt |
|-----------|------|
| 6 små knappar i rad (<<10s, <1s, <Frame, Frame>, 1s>, 10s>>) | 4 knappar (<< < > >>) med tydlig play-cirkel i mitten |
| Separat "Lägg till snapshot" grön knapp | Subtil snapshot-knapp integrerad i transport-baren |
| Snapshot-lista som textbox med "#1 02:15" | Visuella thumbnails med tidstämpel |
| Aktuellt segment som separat label under video | Overlay direkt på videon |
| "Välj videofil..." knapp i egen sektion | Subtil "Välj video" knapp i övre högra hörnet + klick på tom canvas öppnar filväljare |
| Snapshot-lista och transkription separerade i grid | Samlade i en sektion med tydlig uppdelning |

---

## 4. Implementeringsnoteringar

### CustomTkinter-begränsningar och lösningar

| Önskat | CTk-stöd | Lösning |
|--------|----------|---------|
| rgba/transparens | Nej | Beräkna solid färger mot bakgrunden |
| Gradient-knappar | Nej | Solid indigo (#6366f1) fungerar bra |
| Subtitle overlay | Nej (Canvas ja) | tk.Canvas `create_text` + `create_rectangle` |
| Rounded thumbnails | Delvis | CTkFrame med corner_radius |
| Dot-indikator | Nej | Liten CTkFrame med corner_radius=höjd/2 |
| Expanderbara kort | Nej inbyggt | Visa/dölj CTkFrame-barn med pack/pack_forget |

### Custom Theme

Skapa en custom CTk-theme genom att sätta:
```python
ctk.set_appearance_mode("dark")
# Override med configure() på alla widgets:
# fg_color="#111118" för kort
# bg_color="#0f0f14" för bakgrund
# border_color="#1a1a25"
# etc.
```

### Stegvis navigering (förenklad)

Nuvarande 6 knappar (<<10s, <1s, <Frame, Frame>, 1s>, 10s>>) ersätts med 4 synliga knappar + tangentbordsgenvägar:
- `<<` = -10 sekunder
- `<` = -1 sekund
- `>` = +1 sekund
- `>>` = +10 sekunder

Frame-stepping bevaras via tangentbord (viktigt för exakta whiteboard-snapshots):
- Vänsterpil / Högerpil = 1 frame
- Shift+Vänster / Shift+Höger = 1 sekund
- Ctrl+Vänster / Ctrl+Höger = 10 sekunder

### Fönsterstorlek

```python
self.minsize(1200, 800)
# Starta maximerat direkt:
self.state("zoomed")
```

---

## 5. Migrationsplan

Ändringarna görs i `youtube_transcriber.py` (enda källfilen). Ingen ny fil skapas.

### Vad ändras
- `_build_ui()` - ny header med pill-tabs
- `_build_download_tab()` - helt ombyggd med kortbaserad layout
- `_build_preview_tab()` - ombyggd transport, overlay-text, thumbnails
- Ny: `_toggle_log()` - expandera/kollapsa logg
- Ny: `_expand_setting(which)` - expandera inställningskort
- Alla CTkFont-storlekar uppdateras till TV-optimerade värden
- Alla färgreferenser uppdateras till ny palett

### Vad bevaras exakt som det är
- All logik: nedladdning, transkribering, Ollama, PDF-export
- Alla hjälpfunktioner och klasser utanför UI
- Video-uppspelning och frame-reader-tråden
- Pygame-ljud
- PyInstaller-paketering

### Sista steget: Bygg exe
Efter alla kodändringar byggs exe:
```bash
cd E:/YouTubeTranscriber
taskkill /f /im YouTubeTranscriber.exe
venv/Scripts/python.exe -m PyInstaller YouTubeTranscriber.spec
# Resultat: dist/YouTubeTranscriber.exe
```
