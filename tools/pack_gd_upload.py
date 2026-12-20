#!/usr/bin/env python3
"""Ember Bell (Game 33) - GameDistribution pack.

Writes listing copy into dist/gd-upload/ and zips the HTML5
bundle as dist/gd-upload/EmberBell-gd-upload.zip
(index.html at zip root, verified with testzip). Thumbnails
come from tools/make_thumbnails.py. Zero em dashes and zero en
dashes in all listing copy: asserted by scanning every file.
Usage: python3 tools/pack_gd_upload.py
"""
import os
import zipfile

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(PROJ, "dist", "gd-upload")
ZIP_OUT = os.path.join(OUT_DIR, "EmberBell-gd-upload.zip")

# Portal-verified predefined tags only.
TAGS = ["logic", "thinking", "relaxing", "arcade", "point-and-click"]

DESCRIPTION = (
    "You are the bell keeper of a lagoon town, and the fishing "
    "boats are still out there. Carry one ember across the tidal "
    "flats to the bell islet, the one place the signal fire can "
    "burn. Build bamboo plank bridges over the gaps, refill at "
    "braziers, gather resin, and wait for the tide bell when the "
    "low sands flood. 12 crossings plus endless nights."
)

DESCRIPTION_LONG = """Ember Bell is a calm adventure puzzle about one small fire and a whole town waiting for it. At dusk the fishing boats are still out on the lagoon, and they find their way home by the signal fire on the bell islet. The catch: that fire is the only one that can burn out there, and someone has to carry the ember across the tidal flats to light it. That someone is you.

Step from sand to sand with a tap. Deep channels block the way until you build a bamboo plank bridge over a marked gap, and your planks are limited, so choose where the bridge matters. Every step, build and wait burns one ember from your lantern. Braziers refill it to full, and amber resin pots add a welcome bonus, but both usually sit off the direct route. The shortest path is rarely the one that keeps the fire alive.

Then there is the tide. Low sands marked A and B flood in turn, and the tide bell flips which set is open every few turns. Sometimes the smartest move is to wait, sometimes to take the long way round while the water is low. Undo rewinds one action, so a wrong turn is a lesson, not a dead end. Reach the bell before dusk, earn up to three stars, and chase the mission on every crossing: gather every resin pot, finish with ember to spare, or never undo.

Endless mode serves lagoon nights that mirror the crossings and tighten the dusk deadline. Three dark nights and the town stops waiting.

Features:
- 12 hand-designed crossings, from the first ember to the whole town
- Build bamboo plank bridges where the channel needs them
- Ember management: braziers, resin pots and a dusk deadline
- A tide rule that flips which low sands are open
- A mission, star rating and saved progress on every crossing
- Endless nights with shrinking slack; three fails end the run
- Original art drawn in code and synthesized music and sound
- Mouse, touch and keyboard controls

One ember. One bell. One town."""

INSTRUCTIONS = (
    "Tap a glowing neighbour cell to step. Tap a gap to build a "
    "bamboo plank bridge, then step onto it. Every action burns "
    "1 ember: braziers refill it and resin pots add 6. Low sands "
    "marked A and B flood in turn, so WAIT for the tide bell or "
    "take the other route. UNDO rewinds one action. Light the "
    "bell before dusk. Keys: arrows step, Space wait, Z undo, "
    "P pause, M mute, R restart."
)

ACTIVATION = """GameDistribution activation checklist for Ember Bell
Title: Ember Bell
Category: Adventure
Genre: Adventure
Sub Type: Javascript
Language: English
Age Group: all five (select every age group)
Intended Target Audience: Male and Female
HTTPS Ready: checked
game_id: PLACEHOLDER in game.project [gamedistribution] - replace
  with the HEX Game ID from the portal Upload tab before upload,
  rebuild, and re-verify. Do NOT use the numeric entry number.
Description: see description.txt (200-500 chars)
Instructions: see instructions.txt (200-500 chars)
Tags (predefined only, verify each in the portal picker):
  logic, thinking, relaxing, arcade, point-and-click
Thumbnails: thumb-512x384.jpg, thumb-512x512.jpg, thumb-200x120.jpg
  (plus 1280x720 and 1280x550 in the same folder)
Upload: EmberBell-gd-upload.zip (index.html at zip root)
Before Request Activation:
  1. SAVE on the Edit page before navigating to Assets.
  2. Check HTTPS Ready, open the iframe preview, play a crossing.
  3. Watch a complete ad in the portal iframe player.
  4. Re-read Age Group and Intended Target Audience from the
     saved edit page (the portal silently drops them) and re-set
     Language English, all five Age Groups, Male and Female.
  5. Request Activation with Automatic publication. If the weekly
     limit of 2 submissions is reached, record the game as ready,
     activation pending reset, and retry next window.
Change Log (v1.0.0): First release. 12 tidal lagoon crossings plus
  endless nights. Carry one ember to the bell islet, build bamboo
  plank bridges, and mind the tide bell before dusk.
"""


def check_copy(name, text, lo=None, hi=None):
    assert "\u2014" not in text, name + " contains an em dash"
    assert "\u2013" not in text, name + " contains an en dash"
    if lo is not None:
        assert lo <= len(text) <= hi, \
            "%s is %d chars, need %d-%d" % (name, len(text), lo, hi)
    print(name, len(text), "chars, dash scan clean")


def find_bundle():
    base = os.path.join(PROJ, "dist", "html5")
    candidates = [os.path.join(base, "Ember Bell"), base]
    if os.path.isdir(base):
        for d in sorted(os.listdir(base)):
            candidates.append(os.path.join(base, d))
    for c in candidates:
        if os.path.exists(os.path.join(c, "index.html")):
            return c
    return None


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    check_copy("description.txt", DESCRIPTION, 200, 500)
    check_copy("description-long.txt", DESCRIPTION_LONG)
    check_copy("instructions.txt", INSTRUCTIONS, 200, 500)
    check_copy("activation.txt", ACTIVATION)
    check_copy("tags.txt", "\n".join(TAGS))
    files = {
        "description.txt": DESCRIPTION + "\n",
        "description-long.txt": DESCRIPTION_LONG + "\n",
        "instructions.txt": INSTRUCTIONS + "\n",
        "tags.txt": "\n".join(TAGS) + "\n",
        "activation.txt": ACTIVATION,
    }
    for name, text in files.items():
        with open(os.path.join(OUT_DIR, name), "w") as f:
            f.write(text)
        print("wrote", name)
    bundle = find_bundle()
    if not bundle:
        print("no HTML5 bundle found; zip skipped (build first)")
        return
    count = 0
    with zipfile.ZipFile(ZIP_OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, names in os.walk(bundle):
            dirs.sort()
            for name in sorted(names):
                if name == ".gitattributes":
                    continue
                full = os.path.join(root, name)
                arc = os.path.relpath(full, bundle)
                z.write(full, arc)
                count += 1
    with zipfile.ZipFile(ZIP_OUT) as z:
        bad = z.testzip()
        names = z.namelist()
    assert bad is None, "testzip failed on " + str(bad)
    assert "index.html" in names, "index.html not at zip root"
    print("zip", ZIP_OUT, os.path.getsize(ZIP_OUT), "bytes,",
          count, "files, testzip clean, index.html at root")


if __name__ == "__main__":
    main()
