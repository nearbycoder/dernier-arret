# Integration (src/main.ts, lead)
Frame order: `input.poll()` → `game.update(realDt)` (sets ctx.time incl. scaled dt; player; director) → `zombies.update(dt)` (playing/dying) → `weapons.update(dt)` (owns camera while playing/dying only) → `ui.update(realDt)` → `audio.update(realDt)` → `engine.render(dt, realDt)`.
game.update does NOT call zombies/weapons/ui/audio/engine updates itself.

Expected factory signatures:
- `createEngine(canvas, { quality, renderScale }): Promise<Engine>`
- `createPhysics(url)`, `createNav(url)`
- `createInput(canvas, settings): { state: InputState; poll(): void; requestLock(): void; exitLock(): void }`
- `createGame(ctx, { input, saveSettings }): GameActions & { update(realDt): void; init?(): Promise<void>; toMenu?(): void }` — called before the engine exists; touch ctx.engine/physics only from init()/toMenu()/update(). In menu/paused/results phases game owns the camera (slow drift over level.shots), including post.focusBlur.
- `installDebug(ctx, game, loop: { manual: boolean; frame(realDt): void })` — `__game.step(n, dt)` sets loop.manual=true and calls loop.frame(dt) n times.
- `ctx.engine`, `level`, `physics`, `nav` are assigned after `ui.init` (UI must read them lazily).
