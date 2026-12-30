# SPACE INVADERS (1978)
## Inside the original 8080 game — movement, memory, pixels and timing

*Technical companion to the public v1.0.1 GitHub release. The original Taito/Midway Intel 8080 arcade routines are cross-referenced to named functions in the ROM-free native Python translation — not emulated instruction by instruction.*

> **The question that started this document:** Why do the remaining invaders speed up as the player shoots them? The answer is in the *sequence of drawing the aliens*, not in a conventional difficulty multiplier. The original game selects just **one living alien per display refresh**. When fewer remain, its cursor loops back to each one more often. This is an unusually elegant consequence of working within the 1978 machine's limitations.

![Original indexed rack](figures/rack_index.svg)

### Reading this document

- **Original** means a behaviour established by the annotated 8080 disassembly. ROM addresses are written `$0141` etc.
- **Python** names the actual readable source-level translation in this project.
- **Demonstrated** means a deterministic fixture or reproducer included here. It is not automatically a claim of cycle-perfect MAME equivalence.
- Figures are generated from original ROM-derived graphics or the project's own translated routines by `docs/tools/build_technical_figures.py` (standard library only). Figure colours are explanatory; the native game video RAM is **monochrome**.

---

## 1. Why the game gets faster — the actual mechanism

The invader formation is not a collection of independent animated objects with individual velocity values. It is an **11-column × 5-row grid** of 55 positions and a table of 55 living/dead flags. A single **reference alien** stores the location from which every other position is calculated.

The mid-screen interrupt calls **`CursorNextAlien`** (`$0141`) to select the next living alien. The end-screen interrupt calls **`DrawAlien`** (`$0100`) to write the selected bitmap into video RAM. On passing the end of the 55-slot table, the cursor calls **`MoveRefAlien`** (`$01A1`): the reference position advances, and the two-frame animation state toggles.

**The decisive point:** `CursorNextAlien` *skips dead entries*. There is still only one drawn alien per normal refresh, but the cycle is now shorter. The last alien can be redrawn and repositioned on almost every refresh.

![Movement rates](figures/movement_rates.svg)

| Invaders surviving | Refreshes per whole-rack step | Approx. whole-rack steps/s at 60 Hz |
|---:|---:|---:|
| 55 | 55 | 1.09 |
| 40 | 40 | 1.50 |
| 20 | 20 | 3.00 |
| 10 | 10 | 6.00 |
| 5 | 5 | 12.00 |
| 1 | 1 | 60.00 |

These are **steady-state rates**, not guaranteed exact wall-clock intervals during explosions, pauses, phase gates or startup. The original video rate is near 60 Hz; some MAME recordings use a **59.541985 fps** timestamp rate. A convenient description of the mechanic is `rate ≈ display_refresh_rate / living_invaders`, but **there is no division like that inside the original rack movement routine**. It is the outcome of cursor scheduling.

The release includes `check_acceleration.py`, a reproducible diagnostic for 55, 40, 20, 10, 5 and 1 survivors, including survivors scattered across the 55 slots. It checks the translated cursor mechanism: *how many remain* matters, not which entries happen to survive. Its rack-only fixture isolates that mechanism and should not be mistaken for an independent MAME measurement.

### It's not *just* the CPU running out of work

The Intel 8080 and software-drawn graphics make one-invader-per-refresh a practical way to get an entire game onto the hardware. But the important source-level distinction is this: **the interrupts pace the updates and the cursor skips dead invaders**. Saying merely that the CPU “runs faster once it has fewer sprites to draw” misses the actual scheduling logic. The machine clock does not increase, nor are all 55 invaders re-rendered each frame.

### The final alien has one more nasty trick

The normal reference displacement is **2 pixels** to either side. At the left-edge reversal, ROM routine `$18F1` deliberately changes the rightward displacement to **3 pixels when only one alien survives**; the leftward displacement remains **−2**. This makes the last survivor harder to lead with the player's shot and, as we will see, causes an original graphics artifact.

---

## 2. Hardware, video RAM and the unusual coordinate system

The original game runs on an **Intel 8080** with a roughly 2 MHz clock. It has a **1-bit framebuffer** rather than the later arcade approach of hardware sprite objects. The arcade monitor is mounted in portrait orientation; the memory and game logic mostly reflect a landscape scan arrangement.

| Item | Original / translation |
|---|---|
| CPU | Intel 8080, approximately 2 MHz |
| Video RAM | `$2400–$3FFF` inclusive = **7,168 bytes** |
| Physical bitmap represented | **256 × 224** pixels, 1 bit per pixel |
| Portrait view exported by Python | **224 × 256** monochrome pixels |
| Stride in byte memory | **32 bytes** per portrait-screen column |
| ROM images | Alien frames at `$1C00–$1C5F`, player around `$1C60`, explosion `$1CC0`, shields `$1D20` |
| Player alien-state banks | `$2100` (player 1), `$2200` (player 2), 55 bytes each |

One white or black pixel is a *bit*, not a colour component. For that reason the display source in this project is the original `bytearray` memory, not a Pygame sprite surface. The Python window enlarges the resulting pixels with nearest-neighbour scaling; that is a **presentation layer**, not a change in video RAM.

### Turning an 8080 pixel coordinate into a byte address

`Rack.pixel_to_address()` translates the original `$1474 CnvtPixNumber` / `$1A47 ConvToScr` address arithmetic:

```python
location = (y << 8) | x
address  = 0x2000 | (location >> 3)
shift    = x & 7
```

Here `x` and `y` are the **unrotated 8080 coordinates**, not ordinary Python `pygame.draw()` portrait `x,y`. The calculated address falls within `$2400–$3FFF` for visible pixels. As the image is mounted sideways, incrementing a screen-byte address by **32** advances one pixel column in the displayed portrait view.

The byte alignment matters. The original **hardware shift-register output** places the bitmap at an arbitrary pixel offset: when `shift` is non-zero, one source byte is divided between *two adjacent bytes* in the framebuffer. The Python code models the resulting bytes, not the hardware's register instructions:

```python
first  = (source << shift) & 0xFF
second = (source >> (8 - shift)) if shift else 0
```

These two bytes are then used by one of several *different* drawing functions. It is important not to collapse them all into “blit sprite.”

---

## 3. One reference position, 55 positions, two animation frames

The original source computes an individual alien's position from its slot number. There is no array of 55 independent `x,y` coordinates:

```python
row, column = divmod(index, 11)
alien_x = (ref_x + row * 16) & 0xFF
alien_y = (ref_y + column * 16) & 0xFF
```

In this code, `row` is counted in the **unrotated hardware orientation**. On the turned cabinet, slots 0–10 form the bottom row; the highest-numbered 11 are at the top. The original routines `$017A GetAlienCoords`, `$01A1 MoveRefAlien` and `$0141 CursorNextAlien` are translated in `rack.py`.

| RAM location | Meaning in the translation |
|---|---|
| `$2000` | `waitOnDraw`: pending draw handshake between interrupt phases |
| `$2002` | Alien explosion active / pixel hit flag |
| `$2003` | Alien explosion countdown |
| `$2004` | Current alien's row/type index |
| `$2005` | Alien animation phase (0 or 1) |
| `$2006` | Current alien slot index, 0–54 |
| `$2007` | One-shot formation drop delta (in unrotated coordinates) |
| `$2008` | Horizontal formation movement delta (in cabinet orientation) |
| `$2009/$200A` | Reference-alien coordinates |
| `$200B/$200C` | Selected alien's position for drawing |
| `$200D` | Current rack direction |
| `$200E` | Stored drop magnitude, `$F8` = −8 in 8-bit arithmetic |
| `$2067` | High byte of the current player’s alien-state bank |
| `$2082` | Number of surviving invaders |
| `$206D` | Invasion-end latch (nonzero means the rack has reached the player area) |
| `$2100…$2136` | Player 1's 55 alive flags (bank 2 at `$2200`) |

**Watch the naming trap:** the 8080 addresses and byte arithmetic are oriented differently from a human looking at the upright monitor. The `Rack.move_ref_alien()` comments explicitly call out that `$2007` and `$2008` do not align intuitively with portrait-screen “vertical” and “horizontal.”

### A rack step does two things

1. Apply the pending one-off 8-pixel drop, if the edge-checker armed it; move the reference by the horizontal step, 2 or 3 pixels as appropriate.
2. Toggle `$2005` between the two alien animation images. The **entire formation's two-frame animation** is coupled to its movement cycle, not running on a separate per-alien timer.

It follows that the animation also appears to accelerate naturally as the number of survivors falls.

### When the formation reaches the bottom: the v1.0.1 invasion-ending correction

There is a second, easily overlooked test in the same original cursor path. After `$0141 CursorNextAlien` calculates a living invader's position, the ROM checks its coordinate at **`$016A–$016D`** against **`$28`**. This is **not** the routine that changes horizontal direction at a screen edge; it is the **invasion-ending condition**.

The public v1.0.1 source now follows the original branch through **`$1971` / `$16E6`** rather than letting the rack become stuck or respawning another reserve ship:

```python
# From rack.py: Rack.cursor_next_alien()
if loc.x < 0x28:
    self.is_over = True
    self.mem[0x206D] = 1  # original 'invaded' RAM byte
    # Continue through the translated player-death sequence.
```

The resulting path is worth following across three modules:

1. **`rack.py`** sets `$206D` and begins the normal animated player-explosion sequence, instead of treating the boundary as an ordinary projectile hit.
2. **`lives.py`** checks `$206D` when that explosion finishes. This forces **Game Over even if spare ships remain**; a normal missile death may instead consume a reserve and restart the player.
3. **`two_players.py`** clears the invasion latch when switching to the other player's rack. That player's independent formation, damaged shields and remaining lives are not accidentally terminated by the previous player's invasion.

This was the final **v1.0.1 maintenance fix** recorded in the root README. It changes a real game-state transition, not the bitmap drawing or acceleration mechanism. To observe it, start a game, allow the rack to descend without shooting, and follow the player's explosion into Game Over. In two-player mode, verify the handover to the second player.

---

## 4. The two interrupt phases, and why the scan position matters

The hardware provides two interrupt entry points during a raster refresh. The ROM uses them for different jobs:

```text
                 8080 / video scan
                         │
              MID interrupt / $0008
                 near scanline 96
                         │
               $0141 CursorNextAlien
              skip dead flags, prepare
               one pending alien draw
                         │
           $2000 waitOnDraw = 1
                         │
              END interrupt / $0010
                 near scanline 224
                         │
                $0100 DrawAlien
            write one alien to video RAM
                         │
           $2000 waitOnDraw = 0
                         │
             next refresh / repeat
```

The handshake ensures the cursor cannot get ahead of the drawing side. The end-screen phase also services the object dispatcher and fleet-sound timing; the mid-screen phase handles non-player objects in gameplay. The 16-byte **object records** live from `$2010` onward and contain timers plus handler addresses. The player, the player's shot, and the three enemy shot types are not simply updated in one undifferentiated loop.

The original main loop runs between interrupts. Our `InterruptScheduler` models the important *named paths and their order*, with extra phase-sensitive refinements for attract mode. It **does not execute all individual 8080 instruction cycles**. The technical distinction matters for claims about exact beam-time visual updates and explosion frames.

---

## 5. The bitmaps are in ROM — no high-level sprite artwork

![All six ROM alien frames and the explosion bitmap](figures/rom_sprite_atlas.svg)

There are **three alien shapes** and **two bitmap frames per shape**, each **16 bytes** long. Each source byte contributes an 8-bit slice; 16 slices create a **16 × 8 pixel** bitmap in portrait orientation. Which of the six pictures to use comes from the alien row and shared animation phase:

```python
sprite_offset = ((row & 0xFE) << 3) + (0x30 if animation else 0)
```

The ROM layout is:

| ROM location | Visual role | Row score |
|---|---|---:|
| `$1C00` / `$1C30` | Bottom two rows, octopus, frames A/B | 10 |
| `$1C10` / `$1C40` | Middle two rows, crab, frames A/B | 20 |
| `$1C20` / `$1C50` | Top row, squid, frames A/B | 30 |
| `$1CC0–$1CCF` | Alien explosion shape, 16 bytes | — |

`alien_data.py` stores the exact 96 graphic bytes. `combat.py` supplies the 16-byte explosion and additional original shot/blow-up images. Nothing is manually redesigned or smoothed. The white pixels in the figure can be traced back to literal ROM bit values.

### Overwriting rather than redrawing the whole screen

The main alien path uses `$15D3 DrawSprite`. It **overwrites two adjacent VRAM bytes** for each of the sprite's 16 slices. Because new zeros also clear old ones in the overwritten footprint, an ordinary 2-pixel step tends to erase the departing fringe naturally. A full frame clear followed by drawing all 55 aliens would both behave differently and require far more work.

But *not every image writer behaves this way*. This is a crucial part of the original game.

---

## 6. OR, erase, collision and overwrite are not interchangeable

![Byte-level drawing operations](figures/vram_bit_operations.svg)

The chart uses real bitwise operations on illustrative bytes (`old=$CC`, shifted sprite mask=`$38`). A **1** is a lit pixel. Consider four original routines:

| ROM routine | VRAM operation | Purpose | Python implementation |
|---|---|---|---|
| `$1400 DrawShiftedSprite` | `old OR sprite` | Add shot sprite pixels | `Combat._sprite_shift(..., 'draw')` |
| `$1452 EraseShifted` | `old AND NOT sprite` | Remove the pixels of a moving shot | `Combat._sprite_shift(..., 'erase')` |
| `$1491 DrawSprCollision` | Test `old AND sprite`; then `old OR sprite` | Detect touching any existing white video pixel while drawing the shot | `Combat._sprite_shift(..., 'collision')` |
| `$15D3 DrawSprite` | `new = sprite` | Replace a full alien or explosion footprint, **including zeros** | `Rack.draw_shifted_sprite()` |
| `$1424 EraseSimpleSprite` | Clear both touched bytes | Clear a completed alien explosion | `Combat.alien_explode_time()` |

For the example, `old=$CC` and `sprite=$38`:

```text
old                11001100   $CC
shifted bitmap     00111000   $38
-----------------------------------
draw  old | bitmap 11111100   $FC
erase old & ~bits  11000100   $C4
replace with bits  00111000   $38
collision overlap  00001000   $08  -> HIT
```

**Why this matters:** ORing the alien explosion onto the dead alien would produce a composite “alien plus splat” for the duration of the explosion. The original does not do this: it calls **`DrawSprite`, the overwriting path**. We corrected precisely that error during the Python translation. Equally, replacing the shot path with an overwrite would erase shields and other objects incorrectly.

### Collision starts with pixels, not rectangles

For a moving player shot, `$040A MovePlyShot` first removes its old bits, updates its coordinate, then invokes `$1491 DrawSprCollision`. When a shifted shot bit and *any already-lit VRAM bit* overlap, RAM flag `$2061` becomes non-zero and the shot/alien interaction proceeds.

The main loop's `$14D8 PlayerShotHit` subsequently interprets the collision: offscreen, barrier/enemy shot, saucer region or a row/column in the alien rack. It uses the old `$1554 Cnt16s`, `$1590 WrapRef`, `$1562 FindRow`, `$156F FindColumn` and `$1581 GetAlienStatPtr` arithmetic. That historical lookup contains a wrap/column quirk which the Python translation **retains**, instead of silently replacing it with clean axis-aligned hitboxes.

---

## 7. The “Rainbow” or dotted fence — an original graphics bug

![Actual video RAM after repeated 2- and 3-pixel writes](figures/rainbow_fence.svg)

This figure was created by **calling our actual `Rack.draw_shifted_sprite()`** with the source bytes from ROM `$1C00`, six times in succession. It overlays the current sprite against leftover lit video RAM bits. Orange is only a visual diagnostic colour — the native pixels remain white.

- With **2-pixel steps**, the blank border of the octopus bitmap causes the successive overwritten footprints to clean up the departing sprite: **0 trailing lit pixels** in this controlled demonstration.
- With **3-pixel steps**, an old 1-bit can fall *outside* the next 16-column overwrite. Several small dots survive: **20 stale pixels after five moves** in this six-draw demonstration.
- The last-survivor rightward +3 adjustment therefore exposes a historical artifact of the program's exact bitmap **and its overwrite width**. Repeated passes and rack descents can leave fence-like rows of dots.

This is known historically as the **Rainbow** or **fence** bug. It does not require a coloured framebuffer and it should **not** be “fixed” with a screen-clear, which would change the arcade behaviour. The effect can be reproduced with `docs/tools/build_technical_figures.py` and the current `Rack.draw_shifted_sprite()` logic. The six-write illustration uses the octopus bitmap rather than a speculative drawing.

---

## 8. Explosions and the shooter state machine

A successful shot is not immediately removed with a particle effect. It passes through several original RAM states, with changes occurring in the correct task/interrupt phases.

### Player shot — `$2025` status byte

| Status | Function in `Combat.player_shot()` |
|---:|---|
| `0` | Inactive; player may request another shot subject to button latch and game state |
| `1` | Requested; `$03FA InitPlyShot` creates the visible missile |
| `2` | Active; `$040A` erases, moves, draws with collision and may set `$2002` |
| `3` | Non-alien impact; countdown/shot-miss explosion drawing path |
| `4` | Completion/reset path; original descriptor bytes copied back |
| `5` | Alien explosion in progress; missile held while the alien's explosion is serviced |

When an alien is genuinely struck:

1. **Pixel overlap** occurs during `DrawSprCollision`. The main loop later confirms it is an alien and clears that alien's alive byte.
2. The source writes the **16-byte explosion image at `$1CC0`** with `$15D3 DrawSprite`, replacing the old alien pattern, not ORing it with it.
3. The explosion countdown RAM `$2003` is set to **`$10` (16)** and serviced by `$1538 AExplodeTime` via the end-screen alien path. This temporarily substitutes for normal invader drawing.
4. When the countdown expires, `$1424 EraseSimpleSprite` clears the two touched video bytes across the 16 slices, unsets the explosion flag and lets the shot task finish its original reset path.

An alien projectile's own impact is a different handler: `$0644` uses a **four-tick** explosion status sequence and its own graphic. The player-death animation is another separate routine. Replacing all these with a generic “explosion = draw for N frames” would erase real differences in the game.

### Timing qualification

The source-level countdown values above are exact to the annotated routines and translated RAM. Their **presentation on the video beam** can differ by a refresh when writes occur between the two interrupt phases. Our project specifically investigates this in `docs/STAGE17N_INTERRUPT_PHASE_TRIAL.md` and `docs/STAGE17O_VIDEO_PHASE_SAMPLING.md`. A timer of `$10` should not be casually presented as a guaranteed number of *whole-screen recordings* at every beam phase.

---

## 9. Shields are stored pixels, not hit points

The four destructible barriers are another clever consequence of **bitwise VRAM drawing**.

The base shield picture at ROM `$1D20` is **44 bytes**: 22 successive slices × 2 framebuffer bytes. The game replicates this pattern four times and maintains separate damaged shield images for each player:

- Player 1 memory: `$2142` onward.
- Player 2 memory: `$2242` onward.
- VRAM starts at `$2806` for the first shield; each next barrier is **45 portrait-screen pixels** further along.
- `$1A69 RestoreShields` uses **OR** to restore saved barrier bits to video RAM.
- `$147C RememberShields` copies actual VRAM contents into the active player's backing buffer.

Neither shots nor the barriers have separate health bars. A projectile's shifted drawing and erasing operations can literally punch a hole in the existing bitmap. When two players alternate, the screen's damaged pattern is copied back to that player's own shield buffer and restored on return. This is why shield destruction has irregular, detailed shapes rather than uniform “damage stages.”

The ground line is similarly direct: `$01CF` writes the bit value `$01` at 224 successive VRAM positions starting at `$2402`, separated by `$20` bytes. It is not a modern vector line renderer.

---

## 10. Alien missiles, sounds and changing difficulty

Space Invaders has three distinct enemy projectile forms: **rolling, plunger and squiggly**. Their game-object structures are at `$2030`, `$2040` and `$2050`; their target-column selection and animation derive from source tables, not random modern projectile emitters.

- `$062F` searches a selected column for a surviving shooter; `$061B` chooses a column relative to the player for the rolling missile.
- `$170E` uses score-related packed BCD values to choose enemy-fire reload timing.
- `$08D8 SpeedShots` increases enemy-shot velocity when **eight or fewer** invaders remain. That is a *separate* explicit difficulty adjustment from the one-alien-per-refresh rack speed-up.

### The marching sound is a different clock

The original ROM contains a **count/tempo lookup table**, not a sound triggered on every actual rack step. At `$1A11` is the surviving-alien threshold list; at `$1A21` is the matching number of interrupt ticks between changes in the four-note march.

Examples from the ROM table:

| Surviving aliens | Fleet-sound interval |
|---:|---:|
| 50 or more | 52 ticks |
| 43–49 | 46 ticks |
| 1 | 5 ticks |

The sound deliberately changes **in steps**, while the visible formation speeds up almost continuously as one alien after another disappears. As a result, **the beat and the visible movement can drift out of synchronization**. The notes are switched using original OUT-port bits; the four fleet sounds occupy port `$05` bits 0–3, while shot, UFO and explosion sounds occupy other sound-port bits.

**Implementation boundary:** `sound_driver.py` currently generates the fleet-step events from actual translated *completed rack moves*, a documented provisional approximation. It preserves the four sound output bits and audio assets, but **does not claim instruction/interrupt-perfect timing for the original `$1740/$1775` sound-table service**. The table above describes the **original ROM**, not an already completed exact implementation of that timer.

---

## 11. Scoring, two players and the demonstration screen

The original score is stored in **packed BCD** rather than as an ordinary integer. For instance, an alien's 10/20/30-point addition uses a row-derived BCD value, and `$0988 AdjustScore` uses decimal-adjust arithmetic. The translation retains the RAM layout and DAA-style carry rather than recalculating a Python integer and drawing it as a generic font.

The attract sequence is not a prerecorded movie. It rebuilds the score header, text, demo playfield and game objects by following original RAM and drawing operations. Some less-obvious details recorded during the project's MAME comparison work:

- Cold-start screen milestones and typewriter glyph cadence were compared to original ROM program counters.
- `$09D6` performs an incremental **5,824-byte** playfield clear during demo setup; the Python translation retains its byte-address order, rather than wiping the frame as a single graphics command.
- Demonstration commands and player-shot movement are sensitive to mid/end interrupt ordering. Specific frame comparisons around **760, 884 and 904** helped establish these ordering details; those larger development logs are not part of the streamlined public release.
- The finished attract logic keeps already-launched alien missiles alive during the attract player's death animation, as the original dispatcher continues running.

Two-player state is similarly original-oriented: each player has a distinct alien-alive bank and separate deteriorating shields; switching players restores their own RAM-backed objects rather than recreating a fresh screen.

---

## 12. Follow the original routines into readable Python

This is **not** one giant `routines.py` block-by-block translation. Each module groups a recognisable arcade function so it can actually be read, studied and modified.

| Original ROM | What to study | Python source |
|---|---|---|
| `$0100`, `$013B`, `$0141` | Pick and draw the next live alien, select animation frame | `rack.py: draw_alien`, `cursor_next_alien` |
| `$017A`, `$01A1`, `$01D9` | 11×5 layout and reference movement | `rack.py: get_alien_coords`, `move_ref_alien` |
| `$1597`, `$15C5`, `$18F1` | Edge pixels, direction reversal, special last-alien step | `rack.py: rack_bump` |
| `$1474`, `$15D3` | Pixel-to-address and bit-shifted *overwriting* draw | `rack.py: pixel_to_address`, `draw_shifted_sprite` |
| `$0008`, `$0010`, `$008C` | Two interrupt halves and handshake | `interrupts.py` |
| `$024B` and `$028E` | Game object dispatcher/player movement | `game_objects.py` |
| `$03BB`, `$040A`, `$1491` | Shot lifecycle, movement, VRAM bit collision | `combat.py` |
| `$14D8`, `$1538` | Actual alien hit and timed explosion clearing | `combat.py` |
| `$0476`, `$04B6`, `$050F`, `$08D8` | Enemy missiles, selectors, acceleration | `enemy_shots.py` |
| `$01EF`, `$021E`, `$1A69`, `$147C` | Shield images, per-player preservation | `shields.py` |
| `$1740`, `$1775`; `$1A11/$1A21` | Original sound timer/table | `sound_driver.py` (*partly approximated*) |
| `$016A–$016D`, `$1971`, `$16E6` | Last invader crosses the invasion boundary; end-of-round latch | `rack.py`, `lives.py`, `two_players.py` |
| `$097C`, `$0988`, `$0A5F` | Original BCD score logic | `combat.py`, `score_display.py` |

### Reproduce rather than trust a picture

From the public repository root (the figure generator uses only Python's standard library and the supplied game modules):

```bat
py -3 check_acceleration.py --output test_results
py -3 main.py --aliens 1 --last-alien-index 0 --debug
py -3 main.py --aliens 1 --last-alien-index 44 --debug
py -3 docs\tools\build_technical_figures.py
```

The two one-alien commands compare an **octopus** (with an original leftover-pixel trail) against a **squid**. `check_acceleration.py` writes `acceleration_summary.csv` and `reference_step_events.csv`. The diagram generator reads the ROM-derived image bytes and uses `Rack` from this release, so the resulting art can be checked directly against the shipped game code. The public release intentionally omits the old development `tests/` folder.

For recorded visual comparisons, the game writes **224 × 256, unsmoothed**, native AVI frames and matching frame metadata. Use the standard launchers and F8 capture; do not compare enlarged screenshots for pixel equality when the operating system or MAME is applying its own window-scale rules.

### Fidelity boundary, deliberately stated

The Python translation is playable and extensively checked, but **it is not an Intel 8080 emulator or proven instruction-cycle-exact port**. Its synthetic interrupt scheduling, some beam presentation/explosion phases and parts of the sound timing are documented approximations. The game is verified against targeted MAME frame and VRAM comparisons, as outlined in the release README, but those checks do not establish equivalence for every interrupt phase or every sound event. This distinction makes the document useful as a historical and educational source, rather than an unsupported “100% cycle accurate” claim.

---

## References and further reading

**Primary source:** the [annotated original Space Invaders 8080 disassembly](https://computerarcheology.com/Arcade/SpaceInvaders/Code.html) and its [game/hardware discussion](https://computerarcheology.com/Arcade/SpaceInvaders/index.html), hosted by Computer Archeology. All `$` addresses and ROM image layouts in this document are cross-referenced against this source and the Python modules listed above.

**Project verification:** The root `README.md` documents the public-release MAME VRAM checks, the 26,408-frame AVI checksum verification and their limitations. The release supplies the read-only MAME tracer `docs/verification/trace_mame_vram.lua` and the Python comparator `docs/verification/compare_vram_crc.py`. Development-only Stage 17 logs and test suites are intentionally not shipped with the public release.

**Additional reading:** [Wireframe's examination of destructible Space Invaders shields](https://www.raspberrypi.com/news/coding-space-invaders-disintegrating-shields-wireframe-9/), and [discussion of framebuffer-driven alien movement](https://retrocomputing.stackexchange.com/questions/31423/how-exactly-did-arcade-space-invaders-get-faster-with-fewer-aliens).

*Prepared as a technical companion for the Space Invaders 1978 ROM-derived Python preservation project; gameplay source and audio are unchanged by this documentation release.*
