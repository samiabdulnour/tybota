# Lessons and decisions

A running log of what real sessions taught us, so the rules and the tools can keep
improving. Newest first. No font data, names of unreleased typefaces, or local paths.

## 2026-12-12: kerning first pass on a serif text face (Glyphs 3.5, Glyphs MCP 1.11)

### Decisions by the designer

- Record decisions and lessons from every session in this repository, so the tools can
  be built up continuously.
- Kerning work happens on the working copy only, one typeface at a time. Other fonts
  that happen to be open are not touched.
- An italic is built as a new master in the same file, after the upright kerning is done.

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
