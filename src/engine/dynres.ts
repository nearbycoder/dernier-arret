// Dynamic render resolution. Targets are allocated once at the preset's size; only the part of them that is drawn to changes, so a step costs nothing and
// the output-size TAA history survives it. Owner: engine-core
//
// The signal is missed frames, not GPU milliseconds: laptop GPUs clock down until a frame just fits its slot (the same view reads 9 ms flat out and 13.5 ms
// at 60 fps, and still 13.5 ms at half the pixels), so timestamps say who is late, not how much room is left.
/** px grid of the internal size: every mip of linZ then covers exactly the drawn area */ export const GRID = 16;
const WIN = 45, LATE = 22.5; // frames looked at; a frame later than this missed 60 Hz
export class DynRes {
  enabled = true; /** current linear factor on the preset's internal size, floor..1 */ f = 1; floor = 0.87; changes = 0; /** late frames blamed on the GPU in the window */ late = 0;
  private ring = new Uint8Array(WIN); private n = 0; private skip = 60; private calm = 0; private wait = 150; private sinceUp = 1e9; private seq = -1; private gpu = 0;
  /** ignore what is being measured now (tab hidden, camera cut, loading, resize) */ pause(frames = 20) { this.ring.fill(0); this.late = 0; this.skip = Math.max(this.skip, frames); this.calm = 0; }
  private set(f: number) { f = Math.min(1, Math.max(this.floor, f)); if (Math.abs(f - this.f) < 1e-4) return; this.f = f; this.changes++; this.ring.fill(0); this.late = 0; this.skip = 6; this.calm = 0; }
  /** once per frame. gpu = ms of the latest measured frame (seq tells them apart), null without timestamp queries; wall = ms since the last frame; cpu = main-thread ms of the last frame */
  update(gpu: number | null, seq: number, wall: number, cpu: number) {
    if (!this.enabled) { this.f = 1; return; } this.sinceUp++;
    if (wall > 200) { this.pause(30); return; }   // hidden tab, breakpoint, loading
    if (gpu !== null && seq !== this.seq) { this.seq = seq; this.gpu += (gpu - this.gpu) * 0.25; }
    if (this.skip > 0) { this.skip--; return; }
    // late, and neither our own main thread nor an idle GPU explains it
    const late = wall > LATE && cpu < 11 && (gpu === null || this.gpu > 10.5) ? 1 : 0, i = this.n++ % WIN; this.late += late - this.ring[i]; this.ring[i] = late;
    if (this.late >= 4) { if (this.sinceUp < 240) this.wait = Math.min(1800, this.wait * 2);   /* the last step up was a mistake: try again later */ this.set(this.f * 0.95); return; }
    if (this.late > 1) { this.calm = 0; return; } if (this.f >= 1) return;
    if (++this.calm > this.wait) { this.sinceUp = 0; this.set(this.f + 0.026); } else if (this.sinceUp > 3600) this.wait = 150;
  }
}
