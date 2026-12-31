# Porting DERNIER ARRÊT from TypeScript to Blood

The game in `src/` (TypeScript, live, finished) is being rewritten in [Blood](https://blood-lang.org) under `blood/`. It must look, sound and play the same.
**The TypeScript is the specification.** Port behaviour, numbers and order of operations; do not redesign, retune or "improve". Never edit `src/`.

## Layout

| package | port of | depends on |
|---|---|---|
| `host` | the browser: one `extern service host.Js`, implemented by `web/host.js` | |
| `core` | `contracts.ts`, `engine/math.ts`: V3/Quat/m4, enums, `Event`, `Settings`, `Level`, JSON helpers, `Rng` | |
| `model` | `engine/gltf.ts`, `engine/anim.ts` | core |
| `physics` | `src/physics` | model |
| `gfx` | `engine/{gpu,textures,lights,decals,gi,occlusion,lods,dynres}.ts`, frame types | model |
| `fx` | `engine/passes`, `engine/fx` | gfx, physics |
| `engine` | `engine/{index,scene,world}.ts` | gfx, fx |
| `sim` | `Ctx`, settings | engine, physics |
| `zbody` | `zombies/{m,rig,clips,body,ragdoll,gibs}.ts`: no engine, no rules | model, physics |
| `zombies` | `zombies/{system,assets}.ts` | sim, zbody |
| `weapons` | `src/weapons` | sim, zombies |
| `game` | `src/game` | weapons, zombies |
| `audio` | `src/audio` | sim |
| `ui` | `src/ui` | game |
| `app` | `main.ts`: owns everything, boot, frame order, event dispatch, exports | all |

Browser-only things that cannot be Blood stay: `web/host.js` (bridge), `web/assets*.js` and `web/lod*` (worker threads), `web/worklet.js` (audio thread), WGSL, CSS, `index.html`.
No game logic goes into JavaScript. If `host.Js` truly lacks something, first use `call`/`get`/`set`; for a hot path add one op at the END of the service in `host/host.blood` and one line at the end of `env` in `web/host.js`, then publish `host`.

The public functions and struct fields already in each `api.blood` (and `gfx/frame.blood`, `fx/fx.blood`, `gfx/timer.blood`) are used by other packages: keep their names and meaning. You may add fields, functions and files. Replace the stub bodies. If a signature really cannot work, change it, fix all callers, and say so in your report.

## How the design differs from the TypeScript

- **No shared mutable objects, no callbacks.** `app.World` owns each system; `sim.Ctx` (`cx`) holds what they share and is passed `mut`. Closures exist only as call arguments.
- **Events** go `cx.push(core.Event.X { .. })`. `app` delivers them to every system's `on_event` right after the system that pushed them has finished its update, in order, including ones pushed meanwhile. A handler that TypeScript registered with `events.on('x')` becomes a `match`/`is` arm in `on_event`.
- `hurtPlayer(...)` is the event `HurtPlayer`. `setTimeout`s become timers counted down in `update`.
- **Loading never blocks**: `load(..) -> engine.Progress` is called once per frame. Start all fetches at once, poll `host.Js.state`, do bounded work per call.
- **DOM events** arrive in `on_dom(tag, ..)`; `game` owns tags 0x1000–0x1fff, `ui` 0x2000–0x2fff.
- Zombies, instances, lamps, emitters are integers (index or id), not objects.
- `f32` for geometry and gameplay, `f64` for clocks that grow. Random draws come from `cx.rng` in the same order as the TypeScript, so that a seeded run stays comparable (`Rng.next` yields the same sequence).
- Matrices are flat `[f32]`/`Vec<f32>` with offsets, or `[f32; 16]` values. Poses are `nodes * 16`.
- No allocation in per-frame hot paths once warm: keep scratch `Vec`s in the struct, `clear()` them (`std.mem.take` + put back when a borrow is in the way).

## Working

Always build through your private space, so nobody breaks anybody:

```sh
blood/tools/w.sh PKG[,PKG2] check            # < 1 s
blood/tools/w.sh PKG test                    # native `test "…" { assert … }` blocks in *_tests.blood
blood/tools/w.sh PKG wasm NAME out.wasm      # a module for node or the browser
blood/tools/w.sh PKG play work/blood/play-X  # whole game + pack; serve: DA_DB=… node server/serve.mjs --port P --no-open --dir work/blood/play-X
blood/tools/w.sh PKG publish                 # makes your version the one others build against; refused unless the whole game checks
```

Before publishing, also run `wasm app /path/x.wasm` once: a few things may pass `check` but not the WebAssembly build (`view str` in a `const` did in 0.0.19; the `check` of 0.0.24 refuses it).

Publish early (types and signatures first), then whenever something works.

**Parity tests** are the proof. `parity/model` is the example: a small package that exports functions, and `run.mjs` that runs the TypeScript original and the wasm side by side on real game files and compares numbers (`tools/wasm.mjs` has `load`, `asset`, `give`, `take`, `worst`, `check`; node imports the `.ts` files directly). Compare against the original code, never against expectations you typed. Measure speed there too: hot loops should be as fast as the TypeScript or faster.

Browser: `blood/tools/chrome.sh PORT` (real GPU, headless), `blood/tools/cdp.mjs` (`connect(PORT)` → `ev`, `shot`, `key`, `mouse`, `size`, `logs`, `bad`), `work/blood/boot.mjs` as an example. `window.__game.NAME(...)` reaches `Game.command`, plus `ready()`, `stage()`, `step(n, dt)`. The TypeScript build for comparison: `node server/serve.mjs --port P --no-open` (serves `dist/`), same `__game` commands. Use only the ports you were given; stop what you started.

Keep every check short (about a minute), run independent ones side by side, and do not hog the machine: others are building too.

Rules: no git commits, no pushes, nothing published, nothing sent to any outside service, no new downloads. Work only in your packages, `parity/YOURS`, `work/blood/YOURS`. Do not delete anything you did not make.

## Blood 0.0.28, as met here

- Method = `fn Type.name(x: Type, ..)`; there is no `self`. Call-site: `mut` is needed for `mut` arguments, not for the receiver.
- `let` is mutable. No `let mut`. No `as`: `x.to_f32()`. One statement per line; commas or newlines between struct fields and match arms.
- Constants inside functions are not allowed: put `const` at file level. `const` arrays of structs/strings are fine.
- Literals take the type of their slot; write `0u64..n` in a `for` when both ends are literals, `let i: u64 = 0`. A bare `-x` at the start of a line is a new statement; `0.0 - x` is always safe.
- Indexing takes `u64`. Integer overflow, bad index and bad shift trap (the whole frame dies): mark hash/bit code `@overflow(wrap)`, guard subtraction on unsigned.
- `v[i].field = x` writes in place; `let r = v[i]` is a read view for structs that are not `Copy`. You cannot hold a view of `v` while writing to `v`: copy the numbers out, or index each time. Sibling fields (`cx.rng`, `cx.engine.lamps`) can be borrowed at the same time; a `mut cx` call borrows all of it.
- `@derive(Copy)` for small plain structs (needs all fields Copy). `==` needs `Eq`. Enums inside `const` need full names (`Weapon.Pistol`).
- `Option`: `if o is .Some(x) { }`, `let .Some(x) = o else { return }`, `o ?? d`; assign `.Some(v)`, `.None`.
- Use `x.to_owned()` for borrowed payloads such as JSON values. For a map of `u64`, `get_view` and `get_view_str` already give you a number to use directly. Use `s[a..b].clone()` for text. In an `if … else` expression both sides must be owners.
- Failing std calls: `try { f()? } catch { _ => fallback }`; `v.try_pop()` gives an Option.
- Closures `{ x => … }` may read and change the locals around them, but only as direct call arguments.
- Strings: `"$name ${expr}"`, `\"`; build with `s.push(..)`. `str` passes where `[u8]` is wanted.
- `std.simd.f32x4` (`load_slice`, `store_slice`, `splat`, `+ - *`) is fast wasm SIMD.
- Every function that reaches the browser needs `needs { host.Js }`; keep simulation free of it, then native tests can run it.
- `blood guide TOPIC` (`language`, `ownership`, `traps`, `std`, `perf`, `ffi`), `blood map --sig std/FILE.blood`, `blood show NAME` work offline (`. work/blood/env.sh`, then `$BL`). When the compiler itself misbehaves, make a tiny reproduction, work around it, and list it in your report.
