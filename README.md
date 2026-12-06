# GORA Technology Group: commercial (horizontal + vertical)

Commercial for AgroTV, 3:34, in two versions:

| Version | Resolution | Audio | Notes |
|---|---|---|---|
| `GORA_comercial_ORIZONTAL_16x9.mp4` | 1920×1080 25p | −23 LUFS (TV) | lower thirds, info chips, price card |
| `GORA_comercial_VERTICAL_9x16.mp4` | 1080×1920 25p | −14 LUFS (social) | + burned-in captions, logo bug |

**The final videos and the music are in [Releases](../../releases)** (too large for git).

## Structure
Open (logo) → VO1 → SB1 (C3703 00:24–01:12) → VO2 → SB2 (04:53–06:04) → VO3 → SB3 (06:41–07:14) → VO4 → end card (gora.md, +373 799 66 599).

## Pipeline (`09_WORK/`)
- `edit.py`: timeline: segments, b-roll shot list (H/V), graphics cues, caption corrections
- `music.py`: original music, synthesized and arranged to the edit
- `gfx.py H|V`: graphics as a PNG sequence (logo reveal, lower third, chips, price card, end card, captions)
- `render.py H|V`: shots → concat → overlay → audio mix + loudnorm → export
- `go.bat`: runs everything for both versions

Raw footage (`02_FOOTAGE/`, from `\media\agrotv\Bruturi\2026\Decembrie\03\Comercial`) is not in the repo.

## Voiceover (later)
Save the recordings as `04_AUDIO/vo1.wav … vo4.wav` (texts in `01_BRIEF/texte_VO.txt`) and run `09_WORK/go.bat`. The voice is placed automatically and the music ducks under it.
