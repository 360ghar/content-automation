# Madnis Media Pipeline Architecture Diagram

## Generated Files

### Source Files
- **`pipeline-architecture.md`** - Complete documentation with embedded Mermaid diagram and phase summary tables
- **`pipeline-diagram.mmd`** - Raw Mermaid source code (can be edited and re-rendered)

### Image Files

| File | Format | Resolution | Theme | Size | Description |
|------|--------|------------|--------|-------|-------------|
| `pipeline-diagram.png` | PNG | 2400×1800 | Neutral | 1.4 MB | High-resolution neutral theme |
| `pipeline-diagram-light.png` | PNG | 2400×1800 | Default | 1.4 MB | Light theme version |
| `pipeline-diagram-dark.png` | PNG | 3200×2400 | Dark | ~2.0 MB | Dark theme, highest resolution |
| `pipeline-diagram.svg` | SVG | Scalable | Neutral | 283 KB | Vector format, infinitely scalable |

## Diagram Overview

The diagram illustrates the complete 8-phase video generation pipeline:

1. **Phase 0: Ideation** - Chat-based idea refinement with confidence checking
2. **Phase 1: Script Generation** - Generate master script with shots, characters, locations, props
3. **Phase 2: Asset Generation** - Parallel generation of style frame, character refs, locations, props
4. **Phase 3: Shot Prompt Building** - Build generation prompts for each shot
5. **Phase 4: Frame Generation** - Parallel image frame generation (4 concurrent) with QC
6. **Phase 5: Video Generation** - Parallel video clip generation (3 concurrent) with QC
7. **Phase 6: Audio Production** - Generate dialogue (TTS), background music, and SFX
8. **Phase 7: Assembly & Export** - Assemble, color grade, and export final video

## Key Components Illustrated

- **Pipeline Orchestrator** - Manages state, checkpoints, retries, and progress
- **Parallel Execution** - Semaphore-based concurrency limits (4 for assets/frames, 3 for videos)
- **QC Evaluation Loops** - Quality control with retry logic
- **Checkpoint Flow** - User approval/rejection/responses
- **Data Persistence** - Bundle Store and Database
- **WebSocket Events** - Real-time frontend updates
- **External Services** - AI providers, TTS (ElevenLabs), Music (Suno), Video (Veo3)

## Usage

### Viewing the Diagram
- Open any PNG file directly in an image viewer or browser
- Open the SVG file in a browser (best for zooming/resizing)
- View `pipeline-architecture.md` in a Markdown viewer that supports Mermaid (GitHub, VS Code)

### Editing the Diagram
1. Edit `pipeline-diagram.mmd` with any text editor
2. Re-render using: `mmdc -i pipeline-diagram.mmd -o pipeline-diagram.png -w 2400 -H 1800 -s 4`

### Rendering Options
```bash
# High-resolution PNG (neutral theme)
mmdc -i pipeline-diagram.mmd -o output.png -w 2400 -H 1800 -t neutral -s 4

# Dark theme PNG
mmdc -i pipeline-diagram.mmd -o output-dark.png -w 2400 -H 1800 -t dark -s 4

# SVG (scalable vector)
mmdc -i pipeline-diagram.mmd -o output.svg -t neutral
```

## Rendering Commands Reference

| Option | Description | Example |
|--------|-------------|---------|
| `-i` | Input file | `-i diagram.mmd` |
| `-o` | Output file | `-o output.png` |
| `-w` | Width in pixels | `-w 2400` |
| `-H` | Height in pixels | `-H 1800` |
| `-t` | Theme (`default`, `neutral`, `dark`, `forest`, `base`) | `-t dark` |
| `-s` | Scale factor | `-s 4` |

## Notes

- The diagram uses flowchart TB (top-bottom) orientation
- Subgraphs group related components (phases, parallel execution blocks)
- Colored backgrounds distinguish different phases
- Dashed lines represent data flow (persistence, WebSocket events, external services)
- Diamonds indicate decision points (QC evaluation, checkpoints, retry logic)
