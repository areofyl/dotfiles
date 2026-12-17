#!/usr/bin/env python3
"""Exercise terminal paste, autoclose, and real per-project LSP startup in vis."""
import json
import os
from pathlib import Path
import pty
import select
import subprocess
import tempfile
import time

CONFIG = Path(__file__).resolve().parents[1]


class Editor:
    def __init__(self, path, config=None):
        self.master, slave = pty.openpty()
        env = dict(os.environ, TERM='xterm-256color')
        if config:
            env['VIS_PATH'] = str(config)
        paths = path if isinstance(path, list) else [path]
        self.proc = subprocess.Popen(['vis', *map(str, paths)], stdin=slave, stdout=slave,
                                     stderr=slave, env=env)
        os.close(slave)
        self.initial = self.read()

    def read(self, seconds=.2):
        result = b''
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if select.select([self.master], [], [], .02)[0]:
                try:
                    result += os.read(self.master, 65536)
                except OSError:
                    break
        return result

    def send(self, data):
        os.write(self.master, data)
        return self.read()

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
        self.proc.wait(timeout=5)
        os.close(self.master)


with tempfile.TemporaryDirectory(prefix='vis-integration-') as temp:
    root = Path(temp)
    # A temporary entrypoint always loads the configuration being tested.
    config = root / 'config'
    config.mkdir()
    config.joinpath('visrc.lua').write_text(
        'package.path = ' + json.dumps(str(CONFIG / '?.lua') + ';' +
                                      str(CONFIG / '?/init.lua') + ';') + ' .. package.path\n'
        'dofile(' + json.dumps(str(CONFIG / 'visrc.lua')) + ')\n'
    )
    payload = 'first characters (hello)\n\t  second <line> "quotes" café λ\n'.encode()
    for mode in ('normal', 'insert', 'replace'):
        path = root / (mode + '.txt')
        editor = Editor(path, config)
        try:
            assert b'\x1b[?2004h' in editor.initial, 'bracketed paste was not enabled'
            editor.send({'normal': b'', 'insert': b'i', 'replace': b'R'}[mode])
            # Split delivery also exercises a paste spanning multiple reads.
            editor.send(b'\x1b[200~' + payload[:12])
            editor.send(payload[12:] + b'\x1b[201~')
            editor.send(b'\x1b')
            editor.send(b':wq\r')
            assert path.read_bytes() == payload, (mode, path.read_bytes())
        finally:
            editor.close()
    print('PASS: bracketed paste in Normal, Insert, Replace; UTF-8, tabs, multiline, split delivery')

    for name, typed, expected in [('pair', b'i(', b'()'), ('comparison', b'i< ', b'< ')]:
        path = root / (name + '.txt')
        editor = Editor(path, config)
        try:
            editor.send(typed)
            editor.send(b'\x1b')
            editor.send(b':wq\r')
            assert path.read_bytes().rstrip(b'\n') == expected, (name, path.read_bytes())
        finally:
            editor.close()
    print('PASS: autoclose at EOF and literal comparison operator')

    # Nearest marker wins even when another marker has higher list priority.
    outer = root / "markers with 'quotes' and $literal"
    inner = outer / 'nested'
    inner.mkdir(parents=True)
    outer.joinpath('package.json').write_text('{}')
    inner.joinpath('tsconfig.json').write_text('{}')
    finder = str(CONFIG / 'plugins/lspc/tools/find-upwards')
    found = subprocess.run([finder, str(inner / 'main.ts')],
                           input='package.json\ntsconfig.json\n', text=True,
                           capture_output=True, check=True)
    assert found.stdout.strip() == str(inner), found.stdout
    inner.joinpath('sample.cabal').touch()
    found = subprocess.run([finder, str(inner / 'main.hs')], input='*.cabal\n',
                           text=True, capture_output=True, check=True)
    assert found.stdout.strip() == str(inner), found.stdout
    print('PASS: nearest project marker, wildcard markers, paths with spaces and quotes')

    # Real language servers must initialize separately for two project roots.
    projects = [root / 'project-one', root / "project two's-$literal"]
    for project in projects:
        project.mkdir()
        project.joinpath('package.json').write_text('{}')
        project.joinpath('src').mkdir()
        project.joinpath('src/main.ts').write_text('const answer: number = 42;\n')
    result = root / 'servers.json'
    with config.joinpath('visrc.lua').open('a') as script:
        script.write('''
vis:command_register('test-servers', function()
  local lspc = require('plugins/lspc')
  local result = {}
  for _, server in pairs(lspc.running) do
    result[#result + 1] = {root = server.rootUri, process = server.process_name,
      initialized = server.initialized}
  end
  local file = assert(io.open(''' + json.dumps(str(result)) + ''', 'w'))
  file:write(lspc.json.encode(result))
  file:close()
  return true
end)
''')
    editor = Editor([p / 'src/main.ts' for p in projects], config)
    try:
        deadline = time.monotonic() + 15
        servers = []
        while time.monotonic() < deadline:
            editor.send(b':test-servers\r')
            if result.exists():
                servers = json.loads(result.read_text())
                if len(servers) == 2 and all(s['initialized'] for s in servers):
                    break
            editor.read(.2)
        assert len(servers) == 2 and all(s['initialized'] for s in servers), servers
        assert {s['root'] for s in servers} == {'file://' + str(p) for p in projects}, servers
        assert len({s['process'] for s in servers}) == 2, servers
        editor.send(b':qa!\r')
    finally:
        editor.close()
    print('PASS: two real TypeScript servers initialized with distinct project roots and processes')
