# vendor/poc

PS5 Data Transfer code (discovery, pairing, download and upload) from
[GarlicTransfer](https://github.com/earthonion/GarlicTransfer) v0.3.7 by earthonion, licensed under GPL-3.0.

Changes made for Save Garage:

- `dt_pair.py`: on macOS the pairing listener binds to `0.0.0.0`, because a normal user can bind ports below 1024
  only on the wildcard address there. The pairing source is named "Save Garage Pairing".
- `dt_source.py`: when `DT_CONSOLE_IP` is set (the app sets it on macOS only), the source keeps announcing itself to
  the console instead of waiting for its search broadcast, which a Mac on Wi-Fi often misses. On macOS the discovery
  socket is bound without `SO_REUSEADDR` and the data port opens when the PS5 connects. The default source name is
  "Save Garage".
- `dt_source.py` (1.31.0, GitHub issue #7, pull request #10): a console that sends `01000000` at bytes 52-55 of its
  power request (hardware 3 on 14.23) gets the newer console-info layout (0 at 16, the version at 40 and 52, 1 at 48,
  the data address at 56) with the computer's IPv6 link-local address on the adapter carrying the connection (found
  with psutil), an IPv6 data listener and oracle keys on that data channel. Every other console gets the original
  reply, byte for byte. The data accept loop keeps running after any failed connection.
  When the adapter has no link-local IPv6 address, the source prints a `[network]` line naming the adapter and keeps
  waiting for the PS5 to connect again (1.31.1, pull request #14).
  On Windows, when psutil can't be loaded, the adapter's addresses come from PowerShell's `Get-NetIPAddress` instead
  (1.31.2, pull request #18).
- `dt_source.py` (pull request #32): the `GFP5 file complete` line also names the file's path, so the app can check
  each file the PS5 confirms against the upload's manifest.
- `dt_backend.py` (pull request #33): `download()` takes an optional `reuse_save` hook, which the download worker passes
  only when reusing an earlier download is asked for. For each save entry it may name a verified earlier download of
  it, whose files are used instead of the console's; otherwise the console supplies the files.
- `dt_source.py` (pull request #40, GitHub issue #43): a request the source has no answer for gets a `[compat]` line,
  which the app lists in a send-back's details: its command, `sub` (the PS5's running number for its requests, which
  each answer repeats) and size, without the payload or the PS5 user's ID. That is a control request it doesn't
  support (answered with result 2, after which the source ends the control connection), a request on the data
  connection it doesn't know (the connection ends), and a `0xB5` user registry request for a value it doesn't have
  (it only knows the login ID, key `0x101`), with the key and type as well (answered with zeros). The answers are the
  same as before.
- `dt_download.py`, `dt_backend.py` and `dt_source.py` (1.37.0, GitHub issue #43): a PS5 that takes only accounts from
  Japan (the "PS5 Digital Edition 日本語専用") asks the source for user registry key `0x8c0`, a 3-byte text, and finds
  nothing to transfer (CE-120064-3) when the answer is empty. Once a download's saves have arrived, `dt_backend.py` asks
  the PS5 for that key for each of its users, as a destination PS5 asks (`read_user_registry()` in `dt_download.py`),
  and keeps the values it gives in `Transfer-Metadata/user-registry.json`. The source answers `0x8c0` with that user's
  value from there, or from the file `DT_USER_REGISTRY` names. When the save's own download has no value for the user,
  the app names the newest download from that PS5 that has one, since a save deleted from the PS5 can't be downloaded
  again. Every other key gets the same answer as before, and so does `0x8c0` without a value.
- `dt_backend.py` (from GarlicTransfer PR #51, commit `05f14835`): after Data Transfer approval, `open_data_channel()`
  tries the selected host and then the console's IPv4 address on port 1005, retrying for up to 120 seconds while the
  console finishes preparing instead of failing immediately with `ConnectionRefusedError`.
- `dt_source.py` (1.38.0, GitHub issue #56): the send-back log names the data address the console info advertises
  (`[compat] console info advertises data address ...`), saying whether an IPv6 address is link-local, so a console
  that never opens the data connection can be told what it was pointed at. With `DT_LOG_CONSOLE_INFO=1` the log also
  carries the 72 console-info bytes (which echo the console's own ids; no account or save data). Diagnostic only.
  `DT_ADVERTISE=global` makes the extended (IPv6) console info advertise a global IPv6 address on the peer's prefix
  instead of the PC's link-local one (`local_global_ipv6()`), for a console that won't open the data connection to a
  link-local target; it falls back to the link-local address when no global one is available. Experimental, off by
  default. `global` is accepted as a keyword by `--advertise-address` / `DT_ADVERTISE` (`advertise_setting()`), so it
  no longer fails the literal-IP check at startup. Confirmed to fix send-back on a CFI-7121 PS5 Pro (GitHub issue #56).
  It also happens on its own: when a console re-sends the power request `AUTO_GLOBAL_AFTER` times without ever opening a
  data connection (`DATA_SEEN`), `should_advertise_global()` switches that console to a global IPv6 with no switch set;
  a console that opens its data connection stays on link-local. `DT_NO_AUTO_GLOBAL=1` turns the automatic switch off.
  The app exposes the forced form as the "Send over your main IPv6 address" option (`job_upload`'s `global_ipv6`).
- `dt_ppr_client.py`, `dt_download.py` and `dt_pair.py` (1.57.0, GitHub issue #253): `derive_with_oracle()` waits for the
  oracle's keys `DT_ORACLE_WAIT` seconds in all (30 unless set, which is what it waited before; Save Garage sets 120 for a
  download or a pairing while it waits in GarlicSaves' queue). Given the PS5's connection (`peer`, which `DtChannel`
  passes), it stops at once when the PS5 closes that connection meanwhile (`KeysAbandoned`, a `TimeoutError`). With the
  `keyRetry` option (seconds), a pairing whose PS5 gave up while its keys were slow (`KeysLate`) keeps listening and
  says so (`{"type": "keywait"}`), for up to that long in all; without it, it ends with the same error as before.
- Modules this app doesn't use (`dt_export_zip.py`, `dt_ftp_server.py`, `dt_save_editor.py`) and the `local_worker`
  and `ncdt_oracle` folders for jailbroken consoles are not included.
