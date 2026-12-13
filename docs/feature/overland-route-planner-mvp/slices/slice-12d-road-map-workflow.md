# Slice 12d: Change the road map as one clear workflow

Priority: after slice 11 (post-MVP) | Stories: US-27, US-30, US-31 reworked (road-map screen) | Owner request 2026-12-12 (D559)

## Goal

The owner opens the Road map screen and is never shown two things at once. The screen moves through five phases, one
primary action each: **Your map** (what is loaded) → **Choose changes** (a draft) → **Review** (cost and when) →
**Applying** (locked, progress) → **Done** or **Not applied**. A step bar shows where they are.

Approved sketch (owner, 2026-12-12, "Green light"): claude.ai artifact "Road map workflow — proposal",
<https://claude.ai/artifact/YCNqdJawkCppEZGqTG2zym>. The screens below follow it.

## IN

1. **Your map (idle).** Region count, total size, map date with its age ("15 days old"), the loaded regions as a
   read-only list, one line with the last change ("Last change: refreshed on 27 Nov, took 88 min"). Actions: primary
   "Change regions", secondary "Refresh map data". No Remove buttons here. "Roads the planner remembers" moves into
   its own collapsed panel ("Roads the planner remembers · 230") below, apart from the regions.
2. **Choose changes (draft).** One list of the regions after the change: each loaded region marked Kept, Removing or
   "Replaced by <region>", each added region marked Adding; Remove / Undo on each row. Search ("Add a region") beside
   the list. Removing the last region is not offered. Nothing touches the Pi until Apply.
3. **Containment handled for the owner.** Adding a region that contains loaded regions (France ⊃ Rhône-Alpes,
   PACA, Languedoc-Roussillon, Midi-Pyrénées) marks those "Replaced by France" and says why in one line; undoing France
   brings them back. A search result already inside a loaded or added region shows "In <region>" and cannot be added.
   The planner's containment check (region_choice) stays the authority; the screen never sends a set it would refuse.
4. **Change bar.** Sticky at the bottom of the draft: "N changes · 6.7 GB → 9.9 GB", Discard, primary "Review changes"
   (disabled with no change).
5. **Review.** + / − lines per region (replaced ones say "inside France"), result line ("5 regions, 9.9 GB"), download
   size, "Takes about", "Planning paused … near the end only", the sentence that the current map keeps working until the
   switch, When: Now / Tonight at a time. Primary "Apply now" or "Schedule for HH:MM"; "Back to changes". Refresh map
   data goes straight to Review ("Same 8 regions, fresh map data"), with Cancel.
6. **Applying (locked).** Title, "Started HH:MM · ready about HH:MM", what is being applied, "You can close this page;
   the Pi carries on". Four steps (check room, download N GB, build — planning paused, switch), each with its done
   time; the current step shows its progress: **download as "2.1 of 5.1 GB · 41 %" with a bar**, build with minutes
   left. "Region changes are locked until this finishes." Cancel ("Cancelling keeps your current map"). A planned
   (scheduled) change shows the same panel with its start time and Cancel.
7. **Done / Not applied.** Done: "Road map updated", regions, size, map date, how long it took, "See road map". Failed:
   "Changes not applied", the reason in words, "Your current map is untouched", the change kept: Try again, Edit
   changes, Discard changes.
8. **Pi side, needed for 6:** the rebuild reports bytes downloaded / bytes expected and the time each step ended, and
   the planner returns them with the running change, plus an expected-ready time. The last finished change (kind, when,
   duration) is returned for the idle screen's "Last change" line.

## OUT

- History list of all past rebuilds (only the last one is shown). Per-region dates. Any change to how the rebuild
  itself builds tiles.

## Acceptance criteria

- [ ] Each phase shows only its own content and one primary action; the step bar marks the phase.
- [ ] No edit control is visible while a change is planned or running.
- [ ] Adding France with four French regions loaded marks them "Replaced by France"; the preview and the plan sent
      hold France and not the four; undoing France restores them.
- [ ] Review shows the planner's size and estimate for exactly the draft.
- [ ] A running download shows bytes done of bytes expected with a percentage, read from the Pi helper's report.
- [ ] A failed rebuild returns to "Changes not applied" with the change kept; Try again plans it again.
- [ ] Idle shows the last change line and the map's age.
- [ ] 390, 768 and 1440 px screenshots, light and dark, checked against the sketch.

## Dogfood moment

The owner swaps the four French regions for the whole of France from the app, closes the page, comes back and reads
how far the download is, then sees "Road map updated".
