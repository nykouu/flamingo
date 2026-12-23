# Keeping up with pleamar and KDE Plasma prereleases

Flamingo runs on two things it does not own: **pleamar** (the language, the
renderer and pleamar-wm, pinned in `pleamar.pin`) and **KDE Plasma** (KWin 6,
for Flamingo Plasma: `kwin/`, `lite.plm`, `tools/lite-windows.py`,
`tools/plasma-*.py`). This is the workflow an agent follows to find what their
next releases break or offer, while those are still prereleases, and to fix
Flamingo before the final release reaches users.

Read CLAUDE.md first: every rule there still holds (check after every edit,
fidelity, docs, no pushing unless asked, the lock screen's safety rules).

## When to run it

- A new pleamar release or prerelease, or new commits on pleamar's,
  pleamar-wm's or Marea's default branch past the commits `pleamar.pin` names.
- A Plasma beta (version `X.Y.90`, then `.91`, `.92`, the RCs) or a KWin
  feature release. KDE's dates are on
  `https://community.kde.org/Schedules/Plasma_6`.
- Before a Flamingo release, to know the state of the next upstream versions.

It can run as a scheduled task (weekly is enough). With nothing new upstream it
writes one line in the report (step 6) and stops.

## Safety rules for this workflow

- **The owner's desktop is not a test bench.** Never install a prerelease
  over the pleamar in `~/.local/bin` or the system's KWin, never restart the
  running shell or KWin, and never move `pleamar.pin`. Prereleases are built
  and run beside the real ones, in `.status/upstream/` (never committed).
- No `sudo`, `pkexec` or package installs. A step that needs one (a Plasma
  beta from a distribution's testing repository) is written in the report for
  the owner to do, in a virtual machine or a spare user, as `docs/plasma.md`
  says of any first run on Plasma.
- Fixes must keep working on the **current** pinned pleamar and the KWin
  that is installed. A change that only works on the prerelease waits on a
  branch (`upstream/<what>-<version>`) until the pin or the minimum version
  moves; say so in the report.
- Shell commands on the owner's machine run through look scripts (the
  devloop's `look.request`), as everywhere else in this project.

## Step 1: find what is new

### pleamar

```sh
# its releases, prereleases included (gh works on this machine)
gh api 'repos/k4ditano/pleamar/releases?per_page=10' \
   --jq '.[] | [.tag_name, .prerelease, .published_at] | @tsv'
# the newest commits of the three repos, against the pin
for r in pleamar pleamar-wm marea-plm; do
    echo "$r pinned: $(sed -n "s/^$r=//p" pleamar.pin)"
    gh api "repos/k4ditano/$r/commits?per_page=1" --jq '.[0].sha'
done
```

The target is the newest release or prerelease past `version=` in
`pleamar.pin`. If there is none, it is the default branch's head of each
repository, but only if those heads are past the pin.

Read, and keep notes for the report:

- the release notes between the pinned version and the target
  (`gh release view TAG -R k4ditano/pleamar`);
- `git log --oneline PIN..TARGET` in each of the three repositories,
  especially commits that touch the grammar, the reference
  (`docs/reference.md` or wherever `--docs reference` is generated from), the
  services, the logic API, `pleamar-wm`'s `nest.rs`, `route.rs` and
  `render.rs`, and `session.conf`/`keys.conf` parsing;
- issues and pull requests that Flamingo's workarounds wait on
  (`docs/pleamar-workarounds.md` names them, e.g. pleamar#153).

### KDE Plasma

```sh
kwin_wayland --version                  # what is installed (6.8.3 on 2026-12-15)
# KWin's tags, newest first: a beta is X.Y.90 and up
gh api 'repos/KDE/kwin/tags?per_page=30' --jq '.[].name' | sort -V | tail
```

The target is the newest tag past the installed version: the beta or RC of the
next feature release, else the next bugfix release. Read:

- the announcement (`https://kde.org/announcements/plasma/6/X.Y.90/`) and the
  changes page it links to;
- `git log --oneline vINSTALLED..vTARGET` in KWin (GitHub mirror `KDE/kwin`,
  or `invent.kde.org/plasma/kwin`), limited to what Flamingo uses:
  `src/scripting/`, `src/effect/`, `src/plugins/overview`, `scale`,
  `squash`, `blur`, `src/tabbox/`, `src/decorations/`, the D-Bus interfaces
  (`src/dbusinterface.*`, `org.kde.KWin*.xml`), kwinrc's keys
  (`src/kwin.kcfg`, `src/options.cpp`) and the plugin interface version in
  `src/effect/effect.h` (`KWIN_EFFECT_API_VERSION`);
- the same for the other Plasma pieces Flamingo touches: `kdecoration`
  (title bars), `kscreenlocker` (`kwin/lockscreen`), `plasma-workspace`
  (the session, Plasma's own shell that Flamingo replaces, the OSD service),
  `kglobalacceld` (`tools/plasma-shortcuts.py`), and Qt's version, which a
  Plasma release can raise (`https://community.kde.org/Schedules/Plasma_6`
  lists it).

GNOME's sources can be read from this machine
(`raw.githubusercontent.com`). KDE's GitHub mirror can be read the same way
(`https://raw.githubusercontent.com/KDE/kwin/vX.Y.Z/src/...`). If a source
cannot be reached, say so in the report. Never fill a gap from memory.

## Step 2: build the prereleases beside the real ones

### pleamar

`tools/pleamar-pinned.sh` builds whatever a pin file names, into whatever
folders it is told:

```sh
U=.status/upstream
mkdir -p "$U"
{ echo "version=TARGET_VERSION"
  echo "pleamar=SHA"; echo "pleamar-wm=SHA"; echo "marea-plm=SHA"; } > "$U/next.pin"
FLAMINGO_PLEAMAR_PIN="$U/next.pin" \
FLAMINGO_PLEAMAR_SRC="$PWD/$U/src" \
PLEAMAR_BIN="$PWD/$U/bin" \
    sh tools/pleamar-pinned.sh --all
```

From here on, **every command of the prerelease names its binary by path**
(`$U/bin/pleamar`, `$U/bin/pleamar-wm`), so neither the owner's session
nor the devloop ever runs it. Check with `$U/bin/pleamar --version` that it is
the target. A build that fails is a finding: write its error into the
report and stop the pleamar half.

### KWin

A KWin beta cannot be built beside the installed Plasma without its own
Frameworks and often a newer Qt. In order of preference:

1. **The owner provides one**: a virtual machine or a spare user with the
   distribution's testing packages (Arch's `kde-unstable`, openSUSE
   Krypton, KDE neon Testing/Unstable). Then `kwin/tests/virtual.sh` and
   `tools/check.sh` are run there. Write the request in the report; don't
   wait for it.
2. **Source only** (always possible): check the KWin tag's source for every
   name Flamingo uses (step 3). This finds renamed or removed API. It does
   not find a change in behaviour.

## Step 3: check Flamingo against them

### Against pleamar

1. **The grammar and the reference:** save `pleamar --grammar` and
   `pleamar --docs reference` of both versions in `$U/`, and `diff` them.
   Every removed or renamed word that Flamingo uses is a breakage
   (`grep -rn` it in `*.plm`, `*.luau`, `*.wgsl`). Every added word is a
   possible feature or a possible end to a workaround.
2. **Every scene:** `$U/bin/pleamar --check` on every `.plm`, as the devloop
   lists them (all but `docs/` and `.status/`). Compare with
   `.status/check.txt`: new failures, new notes, the property count against
   the ceiling (`session.plm` was near 65536), and compile times.
3. **Headless looks with the prerelease WM:** run the devloop's headless look
   with `$U/bin/pleamar-wm headless`, with the same autostart and input as
   the parts' usual looks (the top bar, Quick Settings open, the date menu,
   the overview, the app grid, Alt+Tab, Settings' panels; the lock screen only
   in `.status/exp` as CLAUDE.md says). Put each picture next to the current
   pleamar's picture of the same look and say what differs.
4. **The workarounds, and which hacks can be done more cleanly:** go
   through `docs/pleamar-workarounds.md` entry by entry (and the "pleamar
   gotchas" in CLAUDE.md). Each entry says what pleamar is missing, what
   Flamingo does instead, where that lives, and a *Fix:* line naming what
   pleamar would need. For each one:
   - look for that *Fix:* in the target: in the release notes, the grammar
     and reference diff (step 3.1), the commits, and the issue it names, if
     any. Look for any new feature that would do the same job, even if it
     isn't the one the entry names;
   - when something matches, prove it with a small test scene in `$U/`, run
     with the prerelease's `pleamar` (or `pleamar-wm headless`);
   - sort the entry into one of four groups:
     - **can be redone cleanly:** the new feature replaces the hack. Name
       the feature, say what the clean version looks like, and list what it
       removes: the extra tool, the poll, the udev rule, the per-key rules,
       the copied lets, the timer, and their lines in `docs/deploy.md` and
       the installer;
     - **can be simplified:** part of the hack can go;
     - **still needed:** nothing in the target helps;
     - **changed:** the target changes what the hack relies on, which can
       break it (that also goes under "Breaks Flamingo").

   Do the same for the hacks that are not in that file but are marked in
   the code (comments saying "pleamar can't", "workaround", "until pleamar",
   "instead of"). `grep -rn` the scenes, logic and tools for them, and add
   any that are missing to `docs/pleamar-workarounds.md`.
5. **The logic:** the logic API's diff (`--docs logic`), services and their
   fields (the network `strength` scale was one), and the sandbox's limits.
   Grep the `.luau` files for each changed name.

### Against KWin

1. **Inventory what Flamingo calls.** Collect, with grep, into
   `$U/kwin-names.txt`:
   - `kwin/scripts/**/*.js` and `kwin/effects/**/*.js`: `workspace.*`,
     `effects.*`, `KWin.*`, `registerShortcut`, `callDBus`, signal names;
   - `kwin/effects/**/*.qml` and `kwin/tabbox`, `kwin/previews`,
     `kwin/lockscreen`: the `import org.kde.kwin`/`KWin.*` QML types and the
     properties used on them;
   - `kwin/native/*/*.cpp, *.h`: KWin and KDecoration headers, classes,
     virtuals and the `metadata.json` API version;
   - `tools/lite-windows.py`, `tools/plasma-*.py`, `installer/*.go`: D-Bus
     names and methods (`org.kde.KWin`, `/Scripting`, `/Effects`,
     `org.kde.kglobalaccel`, `org.kde.osdService`) and kwinrc / kglobalshortcutsrc
     keys.
2. **Look each one up in the target's source** (raw files at the target tag).
   A name that is missing or has a new signature is a breakage. A name marked
   deprecated is a warning.
3. **Diff the API between the two tags:** `src/scripting/*.h`,
   `src/effect/effect*.h`, the QML-exposed classes (`Q_PROPERTY`,
   `Q_INVOKABLE`, signals), the D-Bus XML files and `kwin.kcfg`. Note
   anything new that would let Flamingo drop a workaround (`docs/plasma.md`
   lists them: `windowTileChanged` after 6.8, the `[ModifierOnlyShortcuts]`
   change in 6.8, …).
4. **Update the stand-ins:** if a KWin type Flamingo uses changed, change its
   stand-in in `kwin/tests/stubs` to match the target, then run
   `sh kwin/tests/run.sh` and `run.sh switcher`. That is how the effect's QML
   is tested here.
5. **The native plugins:** check `kwin/native/*/build.sh` against the
   target's headers (class names, virtuals, `KWIN_EFFECT_API_VERSION`), and
   `tools/kwin-effects-rebuild.sh`: KWin refuses a plugin built for another
   KWin, so a new KWin always needs them rebuilt, and a changed API needs
   their code changed.
6. **If a beta KWin is available** (step 2): `sh kwin/tests/virtual.sh`, and
   read every picture in `.status/kt/` before saying anything works there.

## Step 4: report before fixing

Write `docs/upstream/YYYY-MM-DD.md` (one file a run; the most recent one is
the state). Use the same plain style as `docs/pleamar-0.8.md`:

```markdown
# Upstream check, YYYY-MM-DD

pleamar: pinned 0.8.11 → target 0.9.0-rc1 (prerelease, published …)
KWin: installed 6.8.3 → target 6.8.90 (6.9 Beta 1, …)
What was run, and where: …   What could not be: …

## Breaks Flamingo        (must be fixed before Flamingo moves to it)
## Changes behaviour      (seen in a look, or read in a commit)
## New, and worth using   (features not tied to a workaround)
## Hacks that can be redone cleanly   (entry, the new feature, the test scene, what it removes)
## Hacks that can be simplified / still needed / changed
## Fixed in this run      (file, what, how it was checked)
## Left for the owner     (a beta session to install, a decision)
```

Each finding names its evidence: the commit, the release note, the diff
line, the check's output or the picture. Write "not checked" where something
was not.

## Step 5: fix

Work through "Breaks Flamingo" first, then "Changes behaviour". Each fix
follows the project's own rules:

- Use the smallest change that works on both versions. In a scene, use a
  name both versions know. In KWin's JavaScript, test for the new API before
  using it (`typeof workspace.x === "function"`), keeping the old path. In a
  `.py` tool, handle both D-Bus answers. If both versions can't be served,
  the fix goes on the `upstream/…` branch (see the safety rules).
- `pleamar --check` with **both** pleamars on every touched scene, and the
  usual headless look with the pinned one. `sh tools/check.sh` (and
  `tools/check.sh scenes`) after a change to `kwin/`, the tools or the
  installer. For the installer, the `go vet` / `go test` commands CLAUDE.md
  gives.
- Update the docs as the change requires: `docs/pleamar-workarounds.md` (a
  workaround that goes or changes), `docs/plasma.md` (what was and was not
  run on which KWin), `docs/fidelity.md`, `docs/deploy.md` and the
  installer's package lists (a new dependency), `CREDITS.md`.
- **Redoing a hack cleanly:** write the clean version for every entry in
  "can be redone cleanly" and "can be simplified", and remove what it
  replaces in the same change: the tool, the rule, the deploy step, the
  installer's step and packages, and the workaround's entry (or the part of
  it that is gone). It needs the new pleamar, so it goes on the
  `upstream/pleamar-<version>` branch, one commit per workaround, each
  checked with the prerelease (`--check`, and a headless look of the part
  it touches against the old version's look: it must behave the same or
  better). `main` keeps the old hack until the pin moves; the branch is
  merged with the pin move. For KWin, the same: a `typeof` check can serve
  both versions now, and the old path goes once Flamingo's minimum KWin is
  past the fix.
- "New, and worth using" features are **not** built by this workflow. They
  go to the owner as suggestions (GNOME-fidelity work is decided in CLAUDE.md
  §1, not here).

## Step 6: hand off

- Fill in "Fixed in this run" and "Left for the owner" in the report.
- Tell the owner in a few lines: the targets, what breaks, what was fixed,
  what still needs a real session. Link the report.
- **Moving the pin** is the owner's decision, once the target is a final
  release and has run in the real session: `tools/pleamar-pin.sh` from the
  pleamar in use, then a Flamingo release (CLAUDE.md: pushing means
  releasing).
- **kwin.tested** names the Plasma feature releases Flamingo is checked with
  (`tested=6.8`, any 6.8.x; a 6.8.90 beta belongs to 6.9). Before pacman
  installs a KWin outside them it warns, and the shell says so after
  (tools/kwin-tested.sh, `tools/kwin-tested.sh check 6.9.0` to ask). Say in
  the report whether the target's feature release is in kwin.tested, so the
  owner knows whether it is safe to install. Add it (`tested=6.8,6.9`) only
  when this check found nothing broken on it, or what broke is fixed and
  committed, and the owner agrees; the next Flamingo release carries it to
  their installs. Drop a release from it only when Flamingo stops working
  on it.
- Never commit `.status/upstream/`. Commit or push only when asked.
