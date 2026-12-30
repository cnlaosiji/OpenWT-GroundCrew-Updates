# SPDX-License-Identifier: GPL-3.0-only
"""Offline, deterministic build of the ZIP. This does not issue a signature."""
from pathlib import Path
import hashlib
import io
import json
import re
import zipfile

HERE = Path(__file__).resolve().parent
SRC = HERE / 'src'
PACKAGE = 'groundcrew.fixes.v1_0_2.zip'


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + '\n').encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def payload():
    details = json.loads((SRC / 'fixes.json').read_bytes())
    delta = json.loads((SRC / 'edits.json').read_bytes())
    for path, row in delta['changes'].items():
        for edit in row['edits']:
            key = edit[2]
            if not re.fullmatch(r'[a-z_]+-[0-9]{2}\.inc', key):
                raise ValueError('Invalid edit name')
            edit[2] = (SRC / key).read_bytes().decode('utf-8')
    if sorted(delta['changes']) != details['targets']:
        raise ValueError('Inconsistent target list')
    if [row['id'] for row in details['items']] != details['includes']:
        raise ValueError('Inconsistent fixes list')
    notes = '# OpenWT '+details['openwtVersion']+' 综合补丁 '+details['version']+'\n\n'
    notes += details['notes']+'\n\n'+details['installation']+'\n'
    for row in details['items']:
        notes += '\n## '+row['id']+' '+row['title']+'\n\n'
        notes += row['scope']+'\n\n'+row['limitations']+'\n\n'+row['verification']+'\n'
    return {'delta.json':encode(delta),'fixes.json':encode(details),'FIXES.md':notes.encode('utf-8')}


def archive(members):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as output:
        for name, body in sorted(members.items()):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            output.writestr(entry, body, compress_type=zipfile.ZIP_STORED)
    return data.getvalue()


def main():
    data = archive(payload())
    file = HERE / PACKAGE
    if file.exists():
        if file.read_bytes() != data:
            raise FileExistsError('A different build is already present')
    else:
        with file.open('xb') as output:
            output.write(data)
    print(digest(data), PACKAGE, len(data))


if __name__ == '__main__':
    main()
