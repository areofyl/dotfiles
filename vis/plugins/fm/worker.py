#!/usr/bin/env python3
"""Bounded filesystem and image previews; stdout is a single JSON result."""
import fcntl
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import sys
import termios


def clean(text):
    return ''.join(c if c in '\n\t' or ord(c) >= 32 and ord(c) != 127 else '�'
                   for c in text).encode('utf-8', 'replace').decode('utf-8')


def describe(path):
    info = os.lstat(path)
    mode = info.st_mode
    kind = 'file'
    target = None
    if stat.S_ISLNK(mode):
        target = os.readlink(path)
        kind = 'link' if os.path.exists(path) else 'broken'
    elif stat.S_ISDIR(mode):
        kind = 'directory'
    elif stat.S_ISREG(mode) and mode & 0o111:
        kind = 'executable'
    elif not stat.S_ISREG(mode):
        kind = 'special'
    return dict(kind=kind, size=info.st_size, permissions=stat.filemode(mode),
                target=target, mtime=info.st_mtime_ns)


def inspect(directory):
    entries = {}
    with os.scandir(directory) as scan:
        for i, entry in enumerate(scan):
            if i >= 10000:
                break
            try:
                if entry.is_symlink():
                    kind = 'link' if os.path.exists(entry.path) else 'broken'
                elif entry.is_dir(follow_symlinks=False):
                    kind = 'directory'
                elif entry.name.startswith('.'):
                    kind = 'file'  # hidden styling takes priority over executability
                else:
                    mode = entry.stat(follow_symlinks=False).st_mode
                    kind = 'executable' if stat.S_ISREG(mode) and mode & 0o111 else 'file'
                entries[entry.name] = dict(kind=kind)
            except OSError:
                entries[entry.name] = dict(kind='broken')
    return dict(entries=entries)


def run(argv, timeout=4):
    result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=timeout, check=True)
    if len(result.stdout) > 4 * 1024 * 1024:
        raise ValueError('Preview output is too large')
    return result.stdout


def cell_size():
    # ioctl reads terminal geometry without consuming keyboard input.
    try:
        fd = os.open('/dev/tty', os.O_RDONLY | os.O_NONBLOCK)
        try:
            rows, cols, xpixels, ypixels = struct.unpack('HHHH', fcntl.ioctl(
                fd, termios.TIOCGWINSZ, b'\0' * 8))
            if rows and cols and xpixels and ypixels:
                return max(1, xpixels // cols), max(1, ypixels // rows)
        finally:
            os.close(fd)
    except OSError:
        pass
    return 10, 20


def image(path, width, height, image_id, backend):
    if backend == 'kitty' and shutil.which('kitten'):
        cw, ch = cell_size()
        data = run(['kitten', 'icat', '--unicode-placeholder',
                    '--image-id=' + str(image_id), '--transfer-mode=stream',
                    '--stdin=no', '--passthrough=none', '--loop=0', '--align=left',
                    f'--use-window-size={width},{height},{width*cw},{height*ch}',
                    f'--place={width}x{height}@0x0', '--', path])
        frames = re.findall(rb'\x1b_G.*?\x1b\\', data, re.S)
        text = re.sub(rb'\x1b_G.*?\x1b\\', b'', data, flags=re.S)
        text = re.sub(rb'\x1b\[[0-?]*[ -/]*[@-~]|\x1b[78]', b'', text)
        text = text.replace(b'\r', b'').decode('utf-8').strip('\n')
        if not frames or '\U0010eeee' not in text:
            raise ValueError('Kitty returned no image placement')
        return dict(kind='image', text=text + '\n', graphics_hex=b''.join(frames).hex(),
                    image_id=image_id, label='Image · Kitty')
    if shutil.which('chafa'):
        text = run(['chafa', '--format=symbols', '--colors=none', '--animate=off',
                    '--size=' + str(width) + 'x' + str(height), '--', path]).decode('utf-8')
        return dict(kind='art', text=clean(text), label='Image · text preview')
    return dict(kind='metadata', text='Image preview needs kitten (Kitty) or chafa.\n',
                label='Image')


def preview(path, width, height, image_id, backend):
    info = describe(path)
    header = clean(os.path.basename(path)) + '\n'
    metadata = info['permissions'] + '  ' + str(info['size']) + ' bytes\n'
    if info['target'] is not None:
        metadata += '→ ' + clean(info['target']) + '\n'
    if os.path.isdir(path):
        rows = []
        with os.scandir(path) as scan:
            for i, entry in enumerate(scan):
                if i >= 2000:
                    break
                try:
                    directory = entry.is_dir()
                except OSError:
                    directory = False
                rows.append((not directory, entry.name, '/' if directory else ''))
        rows.sort(key=lambda row: (row[0], row[1].casefold()))
        names = [clean(name).replace('\n', '↵').replace('\t', '⇥') + suffix
                 for _, name, suffix in rows[:200]]
        text = '\n'.join(names) + '\n' if names else '(empty directory)\n'
        if len(rows) > 200:
            text += '\n[First 200 entries shown]\n'
        return dict(kind='directory', text=text, label=header.strip(), metadata=metadata)
    # Do not read FIFOs, devices, sockets, or dangling symlinks.
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            return dict(kind='metadata', text=header + metadata, label='Special file')
        sample = source.read(65537)
    text_suffixes = {'.lua', '.py', '.txt', '.md', '.js', '.ts', '.tsx', '.jsx',
                     '.json', '.toml', '.yaml', '.yml', '.c', '.h', '.cpp', '.hpp',
                     '.rs', '.go', '.sh', '.css', '.html', '.xml', '.csv', '.log',
                     '.conf', '.ini', '.sql', '.tex'}
    text_hint = os.path.splitext(path)[1].lower() in text_suffixes
    if text_hint and not re.search(rb'[\x00-\x08\x0b\x0e-\x1f]', sample):
        try:
            sample.decode('utf-8')
            mime = 'text/plain'
        except UnicodeDecodeError:
            text_hint = False
    else:
        text_hint = False
    if not text_hint:
        mime = run(['file', '-Lb', '--mime-type', '--', path], timeout=2).decode().strip()
    if mime.startswith('image/'):
        if os.stat(path).st_size > 32 * 1024 * 1024:
            return dict(kind='metadata', text=header + metadata + 'Image exceeds 32 MiB preview limit.\n',
                        label='Large image')
        try:
            return image(path, width, height, image_id, backend)
        except (OSError, ValueError, subprocess.SubprocessError):
            if backend == 'kitty':
                try:
                    return image(path, width, height, image_id, 'symbols')
                except (OSError, ValueError, subprocess.SubprocessError):
                    pass
            return dict(kind='metadata', text=header + metadata + 'Image could not be decoded.\n',
                        label='Image')
    if b'\0' in sample:
        return dict(kind='metadata', text=header + metadata + mime + '\n', label='Binary file')
    text = sample[:65536].decode('utf-8', 'replace')
    lines = text.splitlines(keepends=True)
    truncated = len(sample) > 65536 or len(lines) > 300
    text = clean(''.join(lines[:300]))
    if truncated:
        text += '\n[Preview truncated: 300 lines / 64 KiB limit]\n'
    return dict(kind='text', text=text or '(empty file)\n', label=header.strip(), metadata=metadata)


if __name__ == '__main__':
    try:
        if sys.argv[1] == 'inspect':
            result = inspect(sys.argv[2])
        else:
            result = preview(sys.argv[2], min(160, max(1, int(sys.argv[3]))),
                             min(80, max(1, int(sys.argv[4]))), int(sys.argv[5]), sys.argv[6])
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        result = dict(kind='error', text='Cannot preview: ' + clean(str(error)) + '\n', label='Unavailable')
    print(json.dumps(result, ensure_ascii=False).encode('utf-8', 'replace').decode('utf-8'))
