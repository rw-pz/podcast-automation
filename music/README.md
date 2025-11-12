# Podcast Music

This directory contains intro and outro music for podcast episodes.

## Directory Structure

```
music/
├── intro/          # Intro music files (MP3)
└── outro/          # Outro music files (MP3)
```

## Adding Music

1. **Find Royalty-Free Music**:
   - [YouTube Audio Library](https://www.youtube.com/audiolibrary) (free, no attribution required)
   - [Free Music Archive](https://freemusicarchive.org/)
   - [Incompetech](https://incompetech.com/music/royalty-free/)
   - [Bensound](https://www.bensound.com/)

2. **Recommendations**:
   - **Length**: 5-15 seconds for intro, 5-20 seconds for outro
   - **Style**: Instrumental, upbeat, tech-themed
   - **Volume**: Background level (will be mixed with fade)
   - **Format**: MP3, 192kbps or higher

3. **Add Files**:
   ```bash
   # Intro music
   cp your_intro_music.mp3 music/intro/
   
   # Outro music
   cp your_outro_music.mp3 music/outro/
   ```

4. **Multiple Files**:
   - System will randomly select one file per episode
   - Add multiple files for variety

## Example Music Suggestions

### Intro (Energetic, Tech)
- "Tech Ambient" vibes
- Short electronic stingers
- Uplifting synth pads

### Outro (Warm, Closing)
- Mellow electronic fade
- Gentle acoustic ending
- Thoughtful ambient close

## Testing

Test music selection:
```bash
python -m src.audio.music_manager
```

## Notes

- Music is **optional** - pipeline works without it
- If no music files present, episodes generated without intro/outro
- System picks random file each time for variety

