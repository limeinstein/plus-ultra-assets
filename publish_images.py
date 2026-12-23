"""최초 분리 전용. 공개 게임에서 쓰는 정적 그림을 새 이력에 기록한다."""
from pathlib import Path
import re
import subprocess


def git(*args, data=None):
    return subprocess.check_output(['git', *args], input=data).strip().decode()


images = []
for entry in Path('../files.bin').read_bytes().split(b'\0'):
    if not entry:
        continue
    info, path = entry.split(b'\t', 1)
    mode, kind, oid, size = info.split()
    parts = path.split(b'/')
    if (mode != b'100644' or kind != b'blob' or parts[0] != b'images'
            or any(p.startswith((b'.', b'_')) or p == b'npc-walk' for p in parts[1:-1])
            or not re.search(rb'\.(png|jpe?g|gif|webp|avif)$', path, re.I)):
        continue
    assert int(size) < 100 * 1024 * 1024
    images.append((int(size), b'100644 ' + oid + b'\t' + path + b'\0'))

assert len(images) > 20000
print('배포용 그림 수와 바이트', len(images), sum(size for size, _ in images), flush=True)
git('read-tree', '--empty')
old = git('ls-remote','origin','refs/heads/media').split()
previous = old[0] if old else ''
if previous:
    git('fetch','-q','--no-tags','origin','refs/heads/media')
    if git('rev-parse','FETCH_HEAD') != previous:
        raise RuntimeError('기존 그림 이력이 달라 게시 중단')
    git('read-tree',previous)
git('config','gc.auto','0')
chunk = bytearray()
total = 0
for n, (size, row) in enumerate(images, 1):
    chunk.extend(row)
    total += size
    if total < 1100 * 1024 * 1024 and n != len(images):
        continue
    git('update-index', '-z', '--index-info', data=bytes(chunk))
    tree = git('write-tree')
    if previous and git('rev-parse',previous + '^{tree}') == tree:
        chunk.clear()
        total = 0
        continue
    parents = ['-p', previous] if previous else []
    current = git('commit-tree', tree, *parents, '-m', '공개 게임 그림 분리 · %d장' % n)
    git('push','origin',current + ':refs/heads/media')
    previous = current
    print('진행', n, '장', current, flush=True)
    total = 0
    chunk.clear()
assert git('ls-remote', 'origin', 'refs/heads/media').split()[0] == previous
print('그림 게시 완료', previous)
