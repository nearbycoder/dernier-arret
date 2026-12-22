# Audio

`createAudio(): AudioSystem` from `src/audio/index.ts`. Call `await audio.init(ctx)` once, `audio.unlock()` from the first user gesture, `audio.update(dt)` every frame. Everything else is driven by `ctx.events`, `ctx.phase` and the `window` CustomEvents below. If the banks fail to load, the game keeps running silently.

| File | Role |
|---|---|
| `index.ts` | event wiring, per-frame state (low hp, slow-mo, breath, heartbeat, music intensity) |
| `voices.ts` | pooled one-shots and loops: HRTF, distance and air absorption, occlusion, priorities, 46 live sources (up to 26 HRTF) |
| `graph.ts` | buses, five convolution spaces, wall slaps, ducking, blast deafness, master |
| `zones.ts` | which acoustic space a point is in, and how spaces leak into each other |
| `music.ts` | adaptive score: stems, bar-locked gates, solos |
| `ambience.ts` | beds, positioned emitters from `level.json`, sparse random events |
| `worklet.js` | `da-mic` (bodycam capsule, AGC, clipping) and `da-limit` (2 ms look-ahead limiter) |
| `test.html` | soundboard and scripted scene at `/src/audio/test.html` (`?mute` = no speakers) |

## Signal flow
    guns ─┬──────────────┐
          └ 5 wall slaps ┤
    emitters/beds → amb ─┼→ world → muffle → deaf → da-mic → sfx ┐
    one-shots → HRTF ────┤                                       ├→ master → da-limit → out
              └ send → zone IR ×5 ┘        body (heart, breath) →┤
    ui ──────────────────────────────────────────────────────────┤
    music → low cut → pause filter → duck ───────────────────────┘

## Events with no `GameEvents` entry
Dispatch on `window`: `new CustomEvent('ui:<name>', { detail })`, with `hover click flap punch stamp comboUp comboBreak waveSlam tick print`. `comboUp` reads `detail.mult`. `combo` / `comboEnd` game events already trigger the same sounds; duplicates within 0.25 s are ignored.

Zombie voices follow `ctx.zombies.positions()`. A zombie keeps the same voice for life (chosen from its id). A head kill silences it.

## Banks
`public/assets/audio/<bank>.pak` = `"DAPK"`, u32 little-endian JSON length, JSON, then concatenated Ogg/Opus (IRs are FLAC). JSON: `{ key: { lu, ch, loop?, clips: [[offset, length, seconds]] } }`. `lu` is the measured loudness of the group, so code asks for a **target loudness** (`level`, LUFS at `ref` metres) and never cares how hot a file is. Loops have 0.1 s of circular padding on both ends to hide codec edges.

## Tuning
- Weapon balance: `GUN` in `index.ts`. Zombie voices: `VLEVEL`. Music: `MIX` (levels) and `GATE` (intensity to enter / leave) in `music.ts`. Beds: `BEDS` in `ambience.ts`.
- Reverb amount per space: `i.gain.value` in `graph.ts`; per sound: `send`.
- Music grid: 12/8, bar = 87 360 samples (1.82 s), 16-bar loops, D minor, odd waves use harmony A, even waves B.

## Rebuild
    work/audio/run.sh irs guns foley world zombies ui music   # sequential, logs in work/audio
    work/audio/pyenv/bin/python tools/audio/pak.py                                                # banks, manifest, credits/audio.json

Raw recordings and the licence text read from each source page are in `work/audio/raw/`. Every third-party recording used is listed in `credits/audio.json`.

## Checking without speakers
In the bench page: `bench.render(52, { post: 'http://localhost:5199/full' })` renders the real engine offline and posts a WAV plus a JSON log to `work/audio/recv.py`. `bench.probes` has reverb, stress and kill-ladder scripts, `bench.seams()` checks loops. `tools/audio/scene_plot.py in.wav out.png` prints loudness and draws the picture.

## Measured (offline and live renders of the real engine)
| | |
|---|---|
| 52 s scene | −18.2 LUFS, peak −1.0 dBFS; calm ≈ −30, gunfire ≈ −12 LUFS momentary |
| T60 at 1 kHz, IR alone | hall 2.6 s, tunnel 1.4, corridor 1.4, train 0.38, collapse 1.3 |
| Same, pistol shot through the whole chain | hall 3.2 s, tunnel 2.3, corridor 1.7, train 0.37, collapse 2.5 (the bodycam AGC lengthens tails) |
| Main-thread cost, live | 0.11 ms mean, 0.6 ms p99, 4.6 ms worst (machine load ≈ 110) |
| Voices | 39 peak in the scene, held at 46 under stress |
| Size | 20.6 MB download, about 450 MB decoded |
