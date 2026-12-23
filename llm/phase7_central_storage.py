"""Private shared-folder storage preflight; never creates a missing Drive root.

The user must first create and share the actual folder, mount Drive in Colab,
and verify that both accounts see the same marker. No credentials are saved.
"""
import argparse
from pathlib import Path
import secrets

ROOT=Path('/content/drive/MyDrive/BizPilot_AI_Central')
MARKER='.bizpilot-central-v1'
DIRECTORIES=('datasets','models','checkpoints','evaluation_results','training_logs')
PREFIX='bizpilot-central-v1:'


def marker(root):
    if not root.is_dir():
        raise ValueError('Central folder/shortcut missing. Mount the authorized Drive and check the path.')
    value=(root/MARKER).read_text(encoding='utf-8').strip()
    if not value.startswith(PREFIX) or len(value)!=len(PREFIX)+32 or any(c not in '0123456789abcdef' for c in value[len(PREFIX):]):
        raise ValueError('Invalid central folder marker')
    return value


def initialize(root):
    if not root.is_dir():
        raise ValueError('Create the shared folder in Google Drive first; refusing to create a local replacement.')
    with (root/MARKER).open('x',encoding='utf-8') as f:
        f.write(PREFIX+secrets.token_hex(16)+'\n')
    for name in DIRECTORIES:
        (root/name).mkdir(exist_ok=True)
    return check(root)


def check(root, expected=None):
    value=marker(root)
    if expected is not None and value!=expected:
        raise ValueError('Wrong central folder marker; compare with the owner account.')
    for name in DIRECTORIES:
        if not (root/name).is_dir():
            raise ValueError('Missing central subfolder: '+name)
    # A unique write test; never overwrite or delete any pre-existing files.
    probe=root/'training_logs'/('.write-probe-'+secrets.token_hex(16))
    with probe.open('x',encoding='utf-8') as f:
        f.write(value)
    try:
        if probe.read_text(encoding='utf-8')!=value:
            raise ValueError('Central folder write/read verification failed')
    finally:
        probe.unlink()
    return value


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('initialize','check'))
    p.add_argument('--root',type=Path,default=ROOT)
    p.add_argument('--expected-marker')
    a=p.parse_args()
    if a.mode=='initialize':
        print(initialize(a.root))
    else:
        print(check(a.root,a.expected_marker))
