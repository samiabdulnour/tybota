# Lessons and decisions

A running log of what real sessions taught us, so the rules and the tools can keep
improving. Newest first. No font data, names of unreleased typefaces, or local paths.

## 2026-12-17: putting every width on a unit grid (Unitizer)

### Decision by the designer

- Unit of 10 (in 1000 units per em), set as `unitizerUnit` on every master so the
  Unitizer reporter shows the guides. Every exported width is a multiple of it.
- Rounding goes to the nearest multiple, and the change is split between both sidebearings.

### What went wrong first, and the order that worked

- Metrics keys can be stale. Syncing them in a script moved some glyphs by up to 90
  units, because the designer had spaced by hand after the keys were set. Measure how far
  the keys are out of step before syncing anything; here the keys were left alone.
- Glyphs does not update the width of automatically aligned composites from a script.
  `layer.alignComponents()` fixes the plain ones. Composites whose component order or
  mixing with paths is unusual still do not follow: switch automatic alignment off for
  those components, keeping their transform, and set the width yourself.
- When a base glyph moves, every component that is not auto-aligned moves with it. Shift
  the component back by the base's shift run through the component's matrix.
- Restoring layers from a snapshot opened with `GSFont(path)` is a reliable undo inside
  a session.

### Check that held up

- Per layer, compare every shape with the snapshot: all shapes must have moved by the same
  horizontal amount and not at all vertically. Every width must be a multiple of the unit.
  Kerning must be unchanged.
- Scaled or rotated components can be left out of line by up to 1 unit; say so.

## 2026-12-15: nodes on extremes in a slanted master

### Decision by the designer

- Every glyph needs its nodes on the extremes (horizontal and vertical tangents). The
  designer showed it on the italic c by moving the existing nodes onto the extremes, not
  by adding new ones.
- Extremes under 3 units on slanted serif brackets stay without nodes.
- The upright gets the same treatment: the designer's own drawing also had bowls and
  arches drawn with fewer nodes than the extremes need (here 61 glyphs).

### Why slanting breaks it

- A shear keeps nodes where they were, but the extremes of a slanted curve move away from
  them. The handle rotation of the corrected oblique makes it a little better, not right.
- Short vertical flats in the upright (a straight piece between two curves at the side of
  o, D, Q) become slanted lines with the extreme just next to them.
- Arches that met a vertical stem at an extreme (n, m, h) now reach their extreme before
  the slanted stem.

### Recipe that worked (`tybota extremes`, `tools/tybota/extremes.py`)

1. Smooth node between two curves, near the extreme, and not itself on another extreme:
   move it onto the extreme. Split the far curve exactly, refit the near one with fixed
   tangents (least squares). Accept if the outline moves at most 1.5 units.
2. Slanted flat (short line between two smooth curve nodes): replace the two nodes with
   one on the extreme, refit, accept up to 3 units.
3. Otherwise add a node at the extreme (exact split), but not for extremes under 3 units:
   those are mostly slanted serif brackets, where a node would only clutter a tiny curve.
4. Round, keeping the handles of extreme nodes exactly horizontal or vertical, and run
   again until nothing is left (some fixes only appear after rounding).
5. Check: re-run the audit, and measure the largest distance between old and new outlines.

### Notes

- Run it on the italic after the slant, before any spacing or kerning work.
- Adding or merging nodes makes the italic incompatible with the upright. Fine for a
  static italic; a variable slant axis would need the same nodes in both masters.
- When the designer does not need upright and italic to interpolate, turn off the font
  custom parameter "Enforce Compatibility Check" (Font Info > Font). That removes the red
  incompatibility triangles in the font view. Only valid while every exported instance
  sits exactly on a master.
- `tybota extremes` reports and previews only. Applying is a script step with old values
  checked first, like every other write.

## 2026-12-15: a redrawn letter into an existing italic master

### Decisions by the designer

- The italic gets a single-storey a. The designer drew it upright, and it was slanted
  with the same 11 degree corrected-oblique maths as the rest of the italic, so it
  matches. The alternate a and a redrawn v were slanted the same way.
- The italic a takes the width of the new drawing; the upright a keeps its own.

### What held up

- Re-running the stored recipe (shear about half the x-height, handle rotation on smooth
  nodes between curves) on one new drawing gives a letter that sits with the rest. Keep
  the recipe as code next to the font, not only as prose.
- Anchors: check whether the designer's layer already has italic anchor positions before
  shearing them. Here they did, so only the outlines were sheared.
- Accented letters built from components followed the new base letter with no extra work.
- Verify the result against the maths (largest point deviation, here under half a unit),
  then compare the saved file with the snapshot from before. Only the intended glyphs and
  the designer's own unsaved drawings should differ.

### Coordination

- Two threads were briefly asked to do the same edit. One had already changed the open
  document before its stop arrived. Before any write, read what changed since the last
  save (glyph `lastChange`, the autosave file) and find out who made each change.
- Saving writes the designer's own unsaved drawings too. Ask before saving, and say so.
- Glyphs may recompute stem hints in other glyphs on its own; that shows up in a strict
  diff and is harmless.

## 2026-12-12: italic as a second master on a slab serif (Glyphs 3.5, Glyphs MCP 1.11)

### Decisions by the designer

- Slant angle 11 degrees. 8 read as too close to the upright, 14 made the slabs fall over.
- First italic is a corrected oblique (slanted, then curves rebalanced), not a redrawn
  cursive. Cursive letters can follow later as their own draft.

### How the pass went (order that worked)

1. Render one line at several angles from the saved file and let the designer pick.
2. Build the whole construction offline first (override layers in memory, proof image),
   so the pilot needs no write to the font at all.
3. Add the axis, then append the master, then set its axis values. Setting axis values
   on a master that is not in the font yet raises an error.
4. Copy every upright layer into the new master, then transform.
5. Check every glyph by comparing the bounds of the italic layer with the bounds of the
   upright outline run through the same shear. This caught every component problem.
6. Copy kerning pair by pair, save a copy with `makeCopy=True`, verify the copy, and only
   then save the working file.

### Recipe: corrected oblique

- Shear about half the x-height, so sidebearings stay balanced and widths can stay.
- On smooth nodes that sit between two curves, rotate both handles clockwise by about
  0.75 * angle / 2, with the shear reduced by the same amount so vertical handles still
  lean by the full angle. Rounds lose the stretched look of a raw slant. 1.5 was too
  much: the tops grow a bump.
- Nodes next to a straight segment get the plain shear, so stems and serifs stay straight.
- Shear anchors too; accents built with anchors then land correctly by themselves.

### Components in a slanted master

- A component with plain offset needs x += y_offset * tan(angle).
- A mirrored, flipped or rotated component needs S * A * S^-1. Glyphs stores that as
  scale plus slant and holds it well for mirrors, flips and 180 degree turns.
- Glyphs cannot hold it for non-uniform scale or for turns near 90 degrees (the values
  read back wrong). Decompose those glyphs in the italic master and shear the outline.
- `automaticAlignment` reads True on components that are not really anchor-aligned
  (colon, periodcentered, mirrored letters). Do not use it to decide what to skip; use
  the bounds check.

### Tool changes and gaps

- `tybota` now reads component `slant` and can open any master (`Font(path, master=1)`).
- `tybota diff` reports every glyph as changed when a master is added. It should compare
  per master and say "new layer" separately.
- An `italic` preview command (angles row, raw against corrected) would replace the local
  script.
- The plug-in's own italic preview refused to run without horizontal and vertical stem
  metrics in the master, and gave no detail. Measure and set stems early.

### Quirks

- When two sessions drive the same open document, a `font.save()` from one writes the
  other's half-finished work. One writer at a time, and say when you are done.
- A missing kerning pair reads as None on a freshly added master, and as a huge number
  on the old one. Test for both.
- Saving a copy into another folder rewrites the relative path of a background image;
  it shows up as one changed glyph in a strict comparison.

## 2026-12-12: kerning first pass on a serif text face (Glyphs 3.5, Glyphs MCP 1.11)

### Decisions by the designer

- Record decisions and lessons from every session in this repository, so the tools can
  be built up continuously.
- Kerning work happens on the working copy only, one typeface at a time. Other fonts
  that happen to be open are not touched.
- An italic is built as a new master in the same file, after the upright kerning is done.
- P before the r group (r, n, u, m, i and their accented forms) was tightened to -50
  after the designer saw it in a proof. V before e with caron at -70 was confirmed.

### How the kerning pass went (order that worked)

1. **Groups first.** Give every composite the groups of its base letter. Base letters
   without groups (E, I, Z, K, M, Q and friends) need their groups before their accented
   forms can inherit them. Letters with a vertical caron keep their own group on the
   right. This step alone changes no rendering except where a shape was in the wrong
   group.
2. **Then dead pairs.** A dead pair usually records an intention. Read it before
   deleting it:
   - If the designer's dead pairs consistently treat a letter differently from the group
     it now sits in (here: `a` had milder values than the `i` group it shared), give the
     letter its own group, make those pairs live, and carry over the old group's values
     for everything the designer did not specify, so nothing else moves.
   - If a dead pair repeats a live pair, or is zero, remove it.
   - If the intention is unclear, leave it and ask.
3. **Then the gaps.** Measure, propose, look at a proof, apply.

### Rules of thumb that held up

- Do not mix shapes in one group because one pair happened to look right: U does not
  belong with R on the right, L does not belong with H, and Y wants its own right-side
  group apart from V and W (lowercase tucks much further under Y).
- A glyph-to-glyph pair that duplicates a group pair is noise. A glyph pair on a letter
  that has accented forms (V + z) should become a group pair, or the accented forms miss
  out.
- A group value has to be safe for the worst member. After choosing a value, check the
  smallest gap for every member combination. Wide accents (tilde, circumflex, dieresis on
  i, a, s) collide with T, V, W, Y long before the base letter does: give them exception
  pairs instead of weakening the group value.
- Take target values from the designer's own kerned pairs (how much white they left in
  P+o, F+o, A+V), not from a generic table.
- Keep each step as data (old value, new value) and check every old value before the
  first write. The same data then verifies the saved file: apply it to the snapshot in
  memory and compare with what Glyphs wrote.

### Tool gaps found (ideas for `tybota`)

- `tybota proof` ignores kerning. A kerning session needs a kerned proof with
  before/after rows. A small local script did this; it belongs in the tool.
- `tybota audit` could list: dead pairs, glyph pairs shadowed by group pairs, composites
  whose groups differ from their base, and the smallest gap per kerned group pair.
- A "simulate a plan on a saved file" helper would make verify-after-save a one-liner.

### Glyphs 3 and Glyphs MCP 1.11 quirks

- The MCP font index does not match `Glyphs.fonts` inside a script. Pick the font by
  file path, and assert the path before writing.
- Iterating `font.kerning` from a script failed; read pairs from the saved file, and use
  `kerningForPair` / `setKerningForPair` / `removeKerningForPair` for single pairs. A
  missing pair reads as a huge number, not as None.
- In Glyphs 3, `leftKerningGroup` is the group for the glyph's left side (`@MMK_R_` in
  pair keys, `kernLeft` in the file), `rightKerningGroup` is `@MMK_L_` / `kernRight`.
- Saving can silently drop an empty path from a glyph. It shows up in the diff as one
  extra changed glyph; check it and move on.
- Sidebearing reads and writes are not available through this MCP version on Glyphs 3.

### Working with more than one writer

- One writer per font file at a time. Before `font.save()`, check that the document has
  no changes you did not make: compare masters, axes and glyph count with your last
  read. A save also writes the other writer's unsaved work to disk.
- A hold message can arrive after the write. A hand-over between writers needs an
  explicit "done" and "go" in both directions before either one saves.
