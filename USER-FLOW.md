# Shuttle user flow

Design notes for the Windows app. Proposed features may differ from the current release.

## Phase 1 — Sign-in and pairing

Show service availability, Garlic account authorization and PS5 pairing separately.
Display the signed-in account and its priority status. An outage alone should never
clear authorization or pairing.

## Phase 2 — Download and slot selection

### Choose the source

**Download from PS5** reads the current list of profiles with a GTA VI save.
The Garlic account and the PS5 save owner are separate.

- On first use, **Switch user** starts checked. A single eligible profile proceeds
  automatically. With several profiles, choose one under **From** and click **Continue**.
- The confirmed profile becomes the default for this console and game. Check
  **Switch user** before downloading to choose a different default.
- If the preferred profile disappears, require confirmation even when only one
  other profile remains. Display names alone never identify the owner.
- Distinguish an empty list from a failed lookup. Keep the previous preference
  until the new selection is accepted.

### Review the download

Keep the original download intact. The owner shown beside a downloaded session
belongs to that session, even when the next download will use a different profile.
Show the slot identifier, title and save time when available, and whether each
slot is ready. Keep scrolling inside the list. Remember checkbox choices separately
for each owner, console and game.

### My saves

Browse local downloads newest first. Selecting a session for inspection leaves
the current inbox and preferred profile unchanged. Each slot is compared with
the previous download for the same console, game and account.

| Comparison | Meaning |
|---|---|
| New | The previous session did not contain this slot. |
| Identical | The two local save files match byte for byte. |
| Changed | The local files differ. This alone cannot establish gameplay progress. |
| Unknown | There is no reliable comparison, for example on the first download or when a local file is unavailable. |

### Save library

In **My saves**, select a download and a ready slot, then choose **Add to library**.
The library keeps a local copy so the checkpoint remains available if you move
the original download. Adding identical content again does not create another
copy. Different saves with the same mission title remain separate.

In **Save Set Builder**, open the library and search for the mission.
Check the saved time, original slot and owner to distinguish checkpoints.
Selecting a save fills the form. Review the destination slot before adding
the row. Removing a row from the preview leaves the library copy available.

### Save and recall a list

The builder remembers rows after **Add save** or **Save changes**. On the next
launch it restores them for editing. A draft depends on the source files or
matching library copies. **New set** clears the draft and leaves named lists
and the prepared folder alone.

In **Save Set Builder**, use **Save list…** to name the rows you want to
reuse. Named lists keep private copies of their files outside the export
folder, so preparing a different set leaves them available.

Use **Load list…** to reopen a named list. Choose **Open current save set**
to read the numbered folders on disk, including older exports. For older
sets, Shuttle looks up labels by matching the files against the library.
Review the rows before preparing a replacement.

### Prepare a local save set

Finish adding or editing rows in **Save Set Builder**. Check the slot numbers,
then click **Prepare save set**. Each slot must occur only once. The same source
filename can appear in different slots because each copy has its own folder.

Open **Save set** to find one numbered folder per selected slot. Slots 1 and
5 produce only `01` and `05`, each with one unchanged file. Rebuilding replaces
the current set after verification. No manifest or history copy is added.

### Reading the builder status

| What you see | What it means |
|---|---|
| Loaded list | The rows are available for editing. Loading does not start a job. |
| Unsaved changes | Save the list to keep these edits under its name. |
| Copied | The local file was copied and verified. This says nothing about console progress. |
| Transfer completed | Shuttle reported completion. Check the console to confirm the resulting slots. |

Review the destination and slot numbers before confirming. The builder uses
the owner of the last download. If that conflicts with the selected profile,
stop and check the download. After an uncertain attempt, check transfer history
and the console before starting another job.

## Phase 3 — Upload

### 3.1 Choose the destination

Default to the original session owner. Keep the console, profile and source
session date visible. A Garlic account and a PS5 profile are separate identities.
Never silently substitute another profile. Use the owner recorded in the download,
even if the preferred profile for the next download changes.

The **To** dropdown starts locked to the source owner. **Switch user** lets
the user select another destination from the downloaded session without changing
the download preference. The source owner stays visible. Changing the destination
invalidates the prepared selection. The confirmation title and destination line
use the same selected name. Listing a profile does not verify transfer eligibility
or confirm that the console received the save.

### 3.2 Choose the save

- **999% Save** selects the bundled `SARC0001`. Replacing the bundled file updates
  the selection without changing the app.
- **Browse…** selects a local SARC file.

Show the selected file and its title when available. Neither action starts an upload.

### 3.3 Choose the slot

Keep the slot identifier visible even when the title is known.

| Available information | Example display |
| --- | --- |
| Filename only | Manual save 14 · SARC0013 |
| Readable subtitle | The End of the Road · Manual save 14 · SARC0013 |

Refresh the label when the subtitle becomes available without changing the selection.
Show progress and in-game time only when verified. File extraction time is not play time.
An unopened slot is occupied. A failed lookup does not mean a slot is empty.

### 3.4 Review before sending

Show the current and replacement saves side by side. Identify the destination
profile and slot, and keep a dated original backup. Warn that restoring a full
session can also replace newer progress in other slots and settings. Require
explicit confirmation. Distinguish a reported transfer from an in-game check.

### 3.5 Add new slot — proposed, unverified

Offer **Add new slot** separately from **Replace existing save** only once supported.
Show occupied and available manual slots when capacity is known. At capacity,
explain why adding is unavailable. Never fall back to replacing a save.

The proposed design would use an existing manual save as a template while
leaving it intact. The donor set contained 15 distinct manual saves numbered
`SARC0000` through `SARC0014`, all titled *The End of the Road*. This establishes
that titles can repeat. It does not establish that a copied slot will be recognized.

Before calling this supported, verify that the manual save count increases by
one, the original and new saves load independently, the new slot survives a
restart and a subsequent save, and unrelated slots and settings remain intact.
The full donor set alone cannot demonstrate adding a slot to a partial session.

### 3.6 My saves — backup and restore (planned last)

Keep these actions in the existing two-panel **My saves** view. Select a
download on the left and inspect its slots on the right.

- **Restore session** brings back the entire selected backup, including settings.
- **Restore individual save** selects one historical slot and previews its destination.
- **Compare** lets the user choose any two downloads to review differences.
- **Protect backup** prevents accidental deletion until protection is removed.
- **Rename backup** changes the display label while preserving the original date and files.
- **Open folder** opens the selected local backup in File Explorer.
- **★ Favourite** marks important checkpoints for quick access.

Both restore actions use the review and confirmation in section 3.4. Selecting
or inspecting a backup never starts a restore.

## Later refinements

Automatic refresh, remembered choices per profile, and detection of unchanged
saves. Reuse a cached title only when it belongs to the same unchanged save.
