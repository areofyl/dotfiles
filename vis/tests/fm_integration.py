#!/usr/bin/env python3
"""Exercise fm styling, live preview lifecycle, rename safety and image output."""
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import termios
import time

CONFIG = Path(__file__).resolve().parents[1]


class Editor:
    def __init__(self, config, result, kitty=False, argv=None, cwd=None):
        self.result = result
        self.master, slave = pty.openpty()
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 30, 100, 1000, 600))
        env = dict(os.environ, VIS_PATH=str(config), TERM='xterm-kitty' if kitty else 'xterm-256color')
        for key in ['KITTY_WINDOW_ID', 'TMUX', 'STY', 'VIS_FM_DIRECTORY']:
            env.pop(key, None)
        if kitty:
            env['KITTY_WINDOW_ID'] = '999999'
            env['COLORTERM'] = 'truecolor'
        self.proc = subprocess.Popen(argv or ['vis'], cwd=cwd, stdin=slave, stdout=slave, stderr=slave, env=env)
        os.close(slave)
        self.output = b''
        self.read(.4)

    def read(self, duration=.15):
        end = time.monotonic() + duration
        data = b''
        while time.monotonic() < end:
            if select.select([self.master], [], [], .02)[0]:
                try:
                    data += os.read(self.master, 65536)
                except OSError:
                    break
        self.output += data
        return data

    def send(self, text):
        os.write(self.master, text.encode() if isinstance(text, str) else text)
        self.read()

    def dump(self):
        self.send(':fm-test-dump\r')
        assert self.result.exists(), repr(self.output[-2000:])
        assert self.proc.poll() is None, ('vis exited', self.proc.returncode, repr(self.output[-500:]))
        return json.loads(self.result.read_text())

    def expect_render(self, keys, text, timeout=5):
        # Inspect terminal output BEFORE issuing any dump command: another
        # input event can hide a preview that is one frame behind selection.
        start = len(self.output)
        self.send(keys)
        end = time.monotonic() + timeout
        while text.encode() not in self.output[start:] and time.monotonic() < end:
            self.read(.1)
        assert text.encode() in self.output[start:], ('preview did not render without another key', keys, text)

    def wait(self, predicate, timeout=8):
        end = time.monotonic() + timeout
        data = None
        while time.monotonic() < end:
            data = self.dump()
            if predicate(data):
                return data
            self.read(.15)
        concise = [{**w, 'text': w.get('text', '')[:160]} for w in (data or {}).get('windows', [])]
        raise AssertionError((concise, repr(self.output[-1200:])))

    def close(self):
        if self.proc.poll() is None:
            self.send(':qa!\r')
        if self.proc.poll() is None:
            self.proc.terminate()
        self.proc.wait(timeout=5)
        os.close(self.master)


def pane(data):
    return next((w for w in data['windows'] if w['preview']), {})


with tempfile.TemporaryDirectory(prefix='vis-fm-test-') as temporary:
    root = Path(temporary)
    files = root / 'files'
    files.mkdir()
    files.joinpath('a.lua').write_text('local answer = 42\nreturn answer\n')
    files.joinpath('b.txt').write_text('SECOND FILE\n')
    files.joinpath('.hidden').write_text('hidden\n')
    files.joinpath('executable').write_text('#!/bin/sh\n')
    files.joinpath('executable').chmod(0o755)
    files.joinpath('directory').mkdir()
    files.joinpath('directory/child.txt').write_text('child contents\n')
    files.joinpath('link').symlink_to('a.lua')
    files.joinpath('broken').symlink_to('missing')
    os.mkfifo(files / 'fifo')
    shutil.copy(CONFIG / 'plugins/colorizer/screenshot.png', files / 'image.png')
    config = root / 'config'
    config.mkdir()
    result = root / 'result.json'
    config.joinpath('visrc.lua').write_text('''
package.path = ''' + json.dumps(str(CONFIG / '?.lua') + ';' + str(CONFIG / '?/init.lua') + ';') + ''' .. package.path
dofile(''' + json.dumps(str(CONFIG / 'visrc.lua')) + ''')
local fm = require('plugins/fm')
local json = require('plugins/lspc/json')
local jobs = require('plugins/fm/jobs')
local start_job = jobs.start
local preview_jobs = 0
jobs.start = function(args, callback)
  if args[1] == 'preview' then preview_jobs = preview_jobs + 1 end
  return start_job(args, callback)
end
vis.events.subscribe(vis.events.START, function() fm.open(''' + json.dumps(str(files)) + ''') end)
vis:command_register('fm-test-select', function(argv)
  for win in vis:windows() do
    if fm.active(win) then
      vis.win = win
      for i = 1, #win.file.lines do
        if win.file.lines[i]:gsub('\\n$', '') == argv[1] then win.selection:to(i, 1); return true end
      end
    end
  end
  return false
end)
vis:command_register('fm-test-dump', function()
  local data = {windows = {}, focused_browser = fm.active(), mode = vis.mode, preview_jobs = preview_jobs}
  for win in vis:windows() do
    data.windows[#data.windows + 1] = {browser = fm.active(win), preview = fm.is_preview(win),
      line = win.selection.line, text = win.file:content(0, win.file.size), syntax = win.syntax, modified = win.file.modified,
      width = win.width, height = win.height}
  end
  local out = assert(io.open(''' + json.dumps(str(result)) + ''', 'w'))
  out:write(json.encode(data)); out:close()
  return true
end)
''')
    editor = Editor(config, result)
    try:
        editor.wait(lambda d: len(d['windows']) == 2 and bool(pane(d)) and d['focused_browser'])
        editor.send(':fm-test-select a.lua\r')
        data = editor.wait(lambda d: 'local answer' in pane(d).get('text', ''))
        assert data['focused_browser'] and len(data['windows']) == 2, data
        assert pane(data).get('syntax') == 'lua' and not pane(data)['modified'], data
        count = data['preview_jobs']
        editor.send('p')
        editor.wait(lambda d: len(d['windows']) == 1)
        editor.send(':fm-test-select directory/\r')
        editor.send('\r')
        editor.wait(lambda d: len(d['windows']) == 1 and any('child.txt' in w['text'] for w in d['windows']))
        editor.send('-')
        editor.wait(lambda d: len(d['windows']) == 1 and any('a.lua' in w['text'] for w in d['windows']))
        editor.send(':fm-test-select a.lua\r')
        editor.send('p')
        data = editor.wait(lambda d: 'local answer' in pane(d).get('text', ''))
        assert data['preview_jobs'] == count, 'toggling/navigation discarded the preview cache'
        files.joinpath('a.lua').write_text('local answer = 43\nreturn answer\n')
        editor.send('gr')
        editor.wait(lambda d: 'answer = 43' in pane(d).get('text', ''))
        files.joinpath('a.lua').write_text('local answer = 42\nreturn answer\n')
        editor.send('gr')
        editor.wait(lambda d: 'answer = 42' in pane(d).get('text', ''))
        editor.expect_render(':fm-test-select directory/\r', 'child.txt')
        editor.expect_render('\r', 'child contents')
        editor.expect_render('-', 'child.txt')
        editor.wait(lambda d: any('b.txt' in w['text'] for w in d['windows'] if w['browser']))
        editor.expect_render(':fm-test-select b.txt\r', 'SECOND FILE')
        editor.wait(lambda d: pane(d).get('text') == 'SECOND FILE\n')
        editor.send('ccrenamed.txt')
        editor.send(b'\x1b')
        editor.send('p')
        editor.send('p')
        data = editor.dump()
        assert any(w['browser'] and w['modified'] and 'renamed.txt' in w['text'] for w in data['windows'])
        assert files.joinpath('b.txt').exists(), 'preview applied unsaved rename'
        editor.send(':w\r')
        editor.wait(lambda d: any(w['browser'] and not w['modified'] and 'renamed.txt' in w['text'] for w in d['windows']))
        assert files.joinpath('renamed.txt').read_text() == 'SECOND FILE\n'
        editor.send(':fm-test-select renamed.txt\r')
        editor.send('ccb.txt')
        editor.send(b'\x1b')
        editor.send(':w\r')
        editor.wait(lambda d: any(w['browser'] and not w['modified'] and 'b.txt' in w['text'] for w in d['windows']))
        assert files.joinpath('b.txt').read_text() == 'SECOND FILE\n'
        editor.send(':fm-test-select fifo\r')
        editor.wait(lambda d: 'bytes' in pane(d).get('text', ''))
        editor.send(':fm-test-select image.png\r')
        editor.wait(lambda d: len(pane(d).get('text', '')) > 40)
        assert b'\x1b_G' not in editor.output, 'non-Kitty terminal received graphics'
        editor.send('p')
        editor.wait(lambda d: len(d['windows']) == 1 and d['focused_browser'])
        editor.send(':fm-test-select b.txt\r')
        editor.send('p')
        editor.wait(lambda d: pane(d).get('text') == 'SECOND FILE\n')
        editor.send('\r')
        editor.wait(lambda d: len(d['windows']) == 1 and not d['focused_browser'])
        editor.send('yyp')
        editor.wait(lambda d: d['windows'][0]['text'].count('SECOND FILE') == 2)
        assert files.joinpath('a.lua').read_text() == 'local answer = 42\nreturn answer\n'
        print('PASS: default preview, persistent toggle, cache reuse, styling/preview integration, directory navigation, bulk rename with previews, FIFO safety, image fallback, focus, cleanup and native paste')
    finally:
        editor.close()

    editor = Editor(config, result, kitty=True)
    try:
        editor.wait(lambda d: len(d['windows']) == 2 and bool(pane(d)))
        editor.send(':fm-test-select image.png\r')
        editor.wait(lambda d: '\U0010eeee' in pane(d).get('text', ''))
        assert b'\x1b_Ga=T' in editor.output, 'missing Kitty image transfer'
        assert '\U0010eeee'.encode() in editor.output, 'vis did not render image placeholder cells'
        assert b'\x1b[38;5;42m' in editor.output, 'wrong image ID color encoding'
        fcntl.ioctl(editor.master, termios.TIOCSWINSZ, struct.pack('HHHH', 25, 80, 800, 500))
        os.kill(editor.proc.pid, signal.SIGWINCH)
        editor.send(b'\x0c')
        editor.wait(lambda d: '\U0010eeee' in pane(d).get('text', '') and pane(d).get('width', 100) <= 40)
        editor.send(':fm-test-select b.txt\r')
        editor.wait(lambda d: pane(d).get('text') == 'SECOND FILE\n')
        assert b'\x1b_Ga=d,d=I' in editor.output, 'missing image cleanup'
        print('PASS: real Kitty image encoding, vis placeholder rendering and image cleanup')
    finally:
        editor.close()

    # Exercise the launcher itself, without the test's automatic fm.open hook.
    rc = config / 'visrc.lua'
    rc.write_text(rc.read_text().replace(
        'vis.events.subscribe(vis.events.START, function() fm.open(' + json.dumps(str(files)) + ') end)', ''))
    unusual = root / "directory with spaces ' and $ signs"
    unusual.mkdir()
    unusual.joinpath('marker.txt').write_text('marker\n')
    launcher = str(CONFIG / 'bin/vis')
    for args, cwd, expected in [
        (['.'], files, 'a.lua'),
        ([str(files)], root, 'a.lua'),
        (['--', str(unusual)], root, 'marker.txt'),
    ]:
        editor = Editor(config, result, argv=[launcher, *args], cwd=cwd)
        try:
            editor.wait(lambda d: d['focused_browser'] and bool(pane(d)) and
                        any(w['browser'] and expected in w['text'] for w in d['windows']))
            editor.send('p')
            editor.wait(lambda d: len(d['windows']) == 1 and d['focused_browser'])
        finally:
            editor.close()
    for args, expected in [([str(files / 'b.txt')], 'SECOND FILE\n'), ([], '')]:
        editor = Editor(config, result, argv=[launcher, *args], cwd=root)
        try:
            editor.wait(lambda d: len(d['windows']) == 1 and not d['focused_browser'] and
                        d['windows'][0]['text'] == expected)
        finally:
            editor.close()
    print('PASS: launcher directory arguments, spaces/quotes, preview toggle, ordinary file and empty startup')
