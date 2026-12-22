# GTA VI Garlic Tool

**Whiteshark Gaming · Windows x64**

[Windows release](https://github.com/whiteshark-1975/GTA-VI-GarlicTool/releases) · [Save Library](https://github.com/whiteshark-1975/GTA-VI-Save-Library) · [Editor](https://github.com/whiteshark-1975/GTA-VI-Editor-for-DEVS) · [999% save](https://github.com/whiteshark-1975/GTA-VI-999-Story-Save)

Download a GTA VI PS5 story session, choose which slots to decrypt, then prepare one save and send a verified copy back. Each person signs in with their own GarlicSaves account. Pairing is saved on that computer.

Keep your original console progress. Work from a downloaded copy, check the result in game, and do not send a session unless you mean to replace the current PS5 saves.

## Windows release

Extract the whole ZIP before starting **Whiteshark.exe**. Python is included. No separate Python install is required.

### First launch

Give each person a fresh copy in a writable folder. On first launch the app
creates `config.json` and `shuttle/config.py` with a new installation ID and
local engine token. The settings stay in that folder across restarts. Approve
your own GarlicSaves account and pair your own console when prompted.

The included 999% story save is the only shared save. A downloaded donor
session can contain account details, console metadata and other saves. Keep it
private. The developer's 15-slot preset is absent from public installations.
The multi-slot workflow that expects that preset requires separate setup.

In **My saves**, select a ready file and choose **Copy to…** to keep an
independent copy outside its session. **Add to library** keeps a copy within
the app folder. Back up these files before removing a working installation.

### Profile backups

Open **My saves → Profile backups** to see saved profiles, download dates
and manual slots, even after you remove the original download. The app keeps
one manual save per account. It uses the account ID to distinguish players
with the same display name. It selects the lowest numbered manual slot from
the earliest verified download available. Autosave-only downloads are skipped.
Later downloads leave that copy alone.

To change it, select a manual slot in **My saves**, choose **Replace profile
backup** and review the confirmation. The backup covers one file. It does
not include the full session, other slots or console settings. Keep the
original session if you need those files.

### Moving your installation

Close Shuttle and move the whole folder to a writable location. In a source
checkout, the root is the folder containing `batch15`. In a Windows build, it
is the folder containing `Whiteshark.exe`. The shortcut's working directory
does not determine where Shuttle saves files.

| Folder | Contents |
|---|---|
| `batch15/private/save-archive` | Library copies, labels and favourites |
| `batch15/private/profile-backups` | One independent manual save backup per PS5 profile |
| `batch15/private/saved-lists` | Named sets and their saved files |
| `batch15/private/Save set` | Current numbered export |
| `batch15/private/preferences` | Profile and slot selection preferences |
| `batch15/private/presets` | Local presets, when installed |
| `shuttle/data` | Downloads and console history |
| `saves/999` | Bundled story save |

Keep the private folder and console data out of shared copies. Windows
credentials remain tied to your Windows account. Moving to another computer
may require signing in again.

On startup, Shuttle checks whether it can write to local storage. If the check
fails, the dialog lists affected paths. Fix the access problem and click **Retry**,
or close the app and move the installation. Shuttle uses its own pairing records.
It no longer imports another application's pairing from AppData.

### Rebuilding safely

`build_exe.py` stages each build separately under `release` and replaces
`release/GTA-VI-GarlicTool.zip` only after the archive passes verification.
It leaves existing extracted installations alone. The sole packaged save is
`saves/999/SARC0001`. Check that file before distributing a build. Personal
lists, presets, console history and local configuration belong in the working
installation and should never be added to the ZIP.

### Updating an installation

Close the app and back up the installation folder. Builds from this revision
ship only `config.example.json` and `shuttle/config.example.py`. Extract the
contents into the existing app folder to retain your local configuration.
Older ZIPs may replace `config.json` or `shuttle/config.py`. Extract those
separately. The bundled `saves/999/SARC0001` is replaced during an update,
so keep a personal copy in the library if you changed that file.

1. Open the app and approve this computer on GarlicSaves if sign-in is missing.
2. Pair the PS5 once through **Settings → System → System Software → Data Transfer**.
3. Choose **Download from PS5**. The app reads the current PS5 user list on every download.
4. If more than one user has a GTA VI save, choose **From**.
5. Open **Open save slots…**, tick the slots you want, and decrypt only those.
6. Use **Upload** to place a decrypted save into a chosen manual slot, then send only after you confirm.

The **999%** button uses the included public `SARC0001` file. **Browse…** stays available for your own decrypted save.

## First use

A new computer has no Garlic key and no pairing. The app detects that and asks GarlicSaves for this user's own approval. After sign-in, the Priority line is read from that Garlic account.

The PS5 user list is fetched again on every download, because a console can add a user later.

## Run from source

Use Windows 10 or 11 with Python 3.12 x64. From this repository root:

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 -m pip install pyinstaller requests
```

The transfer engine and bundled CPython runtime are assembled by `build_exe.py` for the Windows release. The Windows runtime is included under `shuttle/runtime/python/`. Keep its license files and dependencies together. The build commands above use a separate development Python installation.

## Modified engine

Based on Save Garage by NotHGM (https://github.com/NotHGM/save-garage)

This is a modified version of Save Garage. It is not the official Save Garage. NotHGM does not make, check or support this tool.

Keep [LICENSE](LICENSE), [NOTICE](NOTICE) and [CREDITS](CREDITS.md) with every copy. The PS5 Data Transfer files come from GarlicTransfer by earthonion under GPL-3.0; see [shuttle/runtime/vendor/README.md](shuttle/runtime/vendor/README.md).

[Support the original Save Garage project](https://savegarage.dev/support)

Official Save Garage releases are published only at https://github.com/NotHGM/save-garage/releases.

## Credits and licensing

This tool is free software under the [GNU GPL v3](LICENSE), together with the additional terms in [NOTICE](NOTICE).

Thanks to **NotHGM** for Save Garage, **earthonion** for GarlicTransfer, and the GarlicSaves service.

Grand Theft Auto, GTA VI and related names are trademarks of Rockstar Games and Take-Two Interactive. This is an unofficial fan tool.

Keep personal saves, Garlic keys, pairing files and console IDs out of issues and public copies.
