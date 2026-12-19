# Local vis configuration

`~/.config/vis` points to this directory. Restart vis after changing the Lua
configuration. The theme intentionally inherits the terminal background.

## Local plugins and patches

Keep these changes when updating bundled plugins; replacing plugin directories
with upstream copies will lose them.

- `plugins/paste`: enables bracketed paste on startup and disables it on exit.
  Buffers pasted text, bypassing editing mappings, autoclose and indentation,
  then inserts it and restores the previous mode. Temporary window mappings
  capture newline/tab/control keys during the paste. Terminals must support
  bracketed paste (Kitty does). This is text paste, not a binary input channel.
- `plugins/autoclose`: accepts end-of-file as a pairing boundary; does not pair
  angle brackets. Its enabled callback disables pairing in fm and during paste.
- `plugins/lspc/init.lua`: supports `resolve_server(syntax, win)`, selects running
  servers by server name plus project root, and assigns each process a unique
  response identifier. Roots come from `ls.conf.roots`; files without a marker
  fall back to their containing directory. Initialization opens matching visible
  windows, including windows that are no longer focused. Missing executables
  do not remove the language mapping.
- `plugins/lspc/bindings.lua`: honors `key_filter` so fm can handle overlapping
  mappings. `config/plugins.lua` guards the empty result returned by vis-lspc
  when vis lacks the communicate patch.
- `plugins/lspc/util.lua` and `tools/find-upwards`: shell-quote paths and search
  all markers at each directory level before ascending. Marker globs work.
  The helper must retain its executable bit.
- `config/javascript.lua`: nearest Deno or JS/TS marker selects the server;
  Deno wins when both kinds occur in one directory.
- `plugins/fm`: local editable-listing browser with staged bulk renames and trash.
- `plugins/complete-filename`: loaded explicitly from `config/plugins.lua`.

## Installed language tooling

The current machine has Node v26.15.0 in `~/.local/opt/node-v26.15.0-linux-arm64`
with `node`, `npm`, and `npx` symlinks in `~/.local/bin`. The downloaded archive
was checked against Node's published SHA-256 checksum.

TypeScript language server 6.1.0 and TypeScript 6.0.3 are installed under
`~/.local`. To reproduce the npm installation with Node available:

```sh
npm install --global --prefix "$HOME/.local" typescript-language-server@6.1.0 typescript@6.0.3
```

Ensure `~/.local/bin` is on PATH in the environment that launches vis. Python
uses `pylsp`; Deno projects use `deno lsp`. Those executables are installed on
this machine too. This configuration does not install dependencies at startup.

## Useful existing commands

- `Space e`: file browser; `g?` inside it lists browser keys.
- Visual `Space y`: copy to system clipboard.
- Insert `Ctrl-x Ctrl-f`: filename completion.
- `gd`, `gr`, `gi`, `K`: definition, references, implementation, hover.
- `Ctrl-Space`: completion; `Space o`: document symbols.
- `Space d`, `Space n`, `Space N`: diagnostics and next/previous diagnostic.
- `:lspc-format`: format the current document.
- `:lspc-rename new_name`: rename the symbol at the cursor.

## Verification

From this directory, run `python3 tests/integration.py`. It launches isolated vis
processes in pseudo-terminals and uses temporary files. It checks exact pasted
text in multiple modes, autoclose behavior, root discovery, and two real
TypeScript servers initialized with different project roots. It requires vis
with the communicate patch and the TypeScript tooling above. No graphical
Kitty window is needed; actual GUI clipboard interaction is not exercised.

## File browser styling and previews

Open the browser with `Space e`; the right-hand preview opens automatically.
`vis .` and `vis /path/to/directory` also open fm with previews. The launcher
at `~/.local/bin/vis` links to `vis/bin/vis` and hands a single directory argument
to the Lua startup hook through `VIS_FM_DIRECTORY`; all other arguments pass
unchanged to `/usr/bin/vis`. `vis -- /path/to/directory` is supported too.
Press `p` to toggle it off or on. Turning it off stays in effect while navigating
that browser; opening a new browser starts with previews enabled again.
Move through the listing normally: the preview follows the selected entry while
focus stays in the listing. `gr` refreshes the listing and invalidates preview
caches. `g?` shows the browser keys. In the preview pane, Enter returns focus to
the listing; `p` or `q` closes the preview.

Directories are bold blue, symlinks italic cyan, executables green, hidden
entries muted gray, and broken links red. Symlink/error styling takes precedence
over hidden-entry styling. These are display-only styles; buffer text remains
plain filenames for bulk rename. Browser keybindings are window-local, so they
do not replace normal editing commands after opening a file.

Preview behavior:

- Directories show up to 200 entries, with directories first (scan capped at
  2,000 entries). Text previews use the matching filename lexer when available
  and show up to 300 lines / 64 KiB.
- Binary and special files show metadata. FIFOs and devices are not read.
- Direct Kitty sessions use `kitten icat` and Unicode image placeholders.
  The third placeholder diacritic carries the high image-ID byte and indexed
  foreground 42 carries the low byte, accommodating this vis build's curses
  renderer. No terminal input queries are performed by the image decoder.
  Only fm's own image is deleted when changing selection or closing the pane.
- Other terminals, including tmux/screen sessions, use monochrome `chafa`
  previews. Missing/failed image decoders fall back to metadata. Image files
  larger than 32 MiB are not decoded; animations show only their first frame.
- Previews use separate scratch buffers, reject writes, and pause while the
  listing has unsaved rename edits. Eight recent previews are cached across pane toggles and directory navigation
  within the browser. Cached selections display immediately even while another
  preview is being generated. Use `gr`
  to see external file changes; this is selection-driven, not a file watcher.

`plugins/fm/style.lua`, `preview.lua`, `jobs.lua`, and `worker.py` implement this.
They use installed `python3`, `file`, `kitten`, and `chafa`. With vis's communicate
patch, helper work runs asynchronously and obsolete results are ignored. On
older builds without it, bounded previews run synchronously. Completed results
are read from temporary files because older vis process notifications can
truncate large stdout responses; callbacks are applied on the next UI draw.

Run `python3 tests/fm_integration.py` from this directory for preview tests.
They exercise actual vis through pseudo-terminals: syntax highlighting, folder
navigation, renaming with an open preview, source preservation, native editing
keys, image fallback, Kitty graphics encoding and placeholder output, resizing,
and image cleanup. They do not visually inspect a graphical Kitty window.

Kitty integration references:
[icat backend options](https://sw.kovidgoyal.net/kitty/kittens/icat/) and
[Unicode image placeholders](https://sw.kovidgoyal.net/kitty/graphics-protocol/#unicode-placeholders).

## Preview performance changes

- The fallback JSON string reader collects contiguous spans and joins them once,
  avoiding repeated copying of the entire string. This also benefits LSP JSON.
- Styling metadata contains only entry kinds; directory/hidden-file checks avoid
  unnecessary stat calls. Common valid UTF-8 text files skip the `file` subprocess.
- Preview caches survive toggling and navigation. Refreshes, creates, deletes,
  and renames invalidate the affected directory's previews. Image payloads are
  converted from hex once per cached image. Changed preview content explicitly
  redraws the terminal: a window-only draw inside UI_DRAW leaves the visible
  contents and status one selection behind. Pending previews show a loading
  message instead of the previous entry. Tests check terminal output without
  sending another key that could hide this regression.

Local measurements: 66,500-byte JSON string decoding, 30 runs, dropped from
57.5 ms to 0.765 ms per decode. Metadata for 2,000 files dropped from 242,904 to
70,904 bytes, with median helper time decreasing from 47.0 to 32.6 ms over five
runs. These measure individual operations, not total editor startup time.
