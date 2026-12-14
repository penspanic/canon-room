"""Make a runnable folder and zip of the project: the TOE without the development bridge,
MediaPipe.tox, src/, the backing set, the test line, empty Background/ and Recordings/, README
and 구조.md. Save the TOE in TouchDesigner first. The background photo stays out (it only fits
one room).

  python3 tools/package.py <학번_이름>    course submission: .submission/<학번_이름>.zip, one folder inside
  python3 tools/package.py --release     GitHub release: .submission/Canon_Room.zip, without the
                                         backing audio (export your own from iReal Pro, see README)
"""
import shutil
import sys
import subprocess
import tempfile
import unicodedata
import zipfile
from pathlib import Path

TD = Path('/Applications/TouchDesigner.app/Contents/MacOS')
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.submission'
RELEASE = '--release' in sys.argv
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
if not RELEASE and not ARGS:
    raise SystemExit(__doc__)
NAME = 'Canon_Room' if RELEASE else unicodedata.normalize('NFC', ARGS[0])
FOLDER = OUT / NAME
MEDIAPIPE = 'https://github.com/torinmb/mediapipe-touchdesigner'
TOE = 'Canon_Room.toe'
SET = 'Backings/ii-v-i-vi'
SET_FILES = ('set.json', 'intro.wav', 'loop.wav', 'ireal-chart.txt')
TEST_LINE = 'takes/test_chords_120.wav'


def toe_without_bridge(src, dst):
    work = Path(tempfile.mkdtemp(dir=OUT))
    toe = work / 'strip.toe'
    shutil.copy2(src, toe)
    subprocess.run([str(TD / 'toeexpand'), str(toe)], capture_output=True)   # returns 1 even on success
    toc = work / 'strip.toe.toc'
    if not toc.exists():
        raise SystemExit('toeexpand failed')
    lines = [l for l in toc.read_text().splitlines() if not l.startswith('project1/dev_bridge')]
    toc.write_text('\n'.join(lines) + '\n')
    for f in (work / 'strip.toe.dir' / 'project1').glob('dev_bridge*'):
        if f.is_dir():
            shutil.rmtree(f)
        else:
            f.unlink()
    toe.unlink()
    out = subprocess.run([str(TD / 'toecollapse'), str(work / 'strip.toe.dir')], capture_output=True, text=True)
    if not toe.exists():
        raise SystemExit('toecollapse failed: ' + out.stdout + out.stderr)
    shutil.move(str(toe), dst)
    shutil.rmtree(work)


def main():
    OUT.mkdir(exist_ok=True)
    if FOLDER.exists():
        shutil.rmtree(FOLDER)
    FOLDER.mkdir(parents=True)
    toe_without_bridge(ROOT / TOE, FOLDER / TOE)
    (FOLDER / 'toxes').mkdir()
    shutil.copy2(ROOT / 'toxes' / 'MediaPipe.tox', FOLDER / 'toxes')
    licence = subprocess.run(['gh', 'api', 'repos/torinmb/mediapipe-touchdesigner/license', '--jq', '.content'],
                             capture_output=True, text=True)
    if licence.returncode == 0:
        import base64
        (FOLDER / 'toxes' / 'MediaPipe-LICENSE.txt').write_text(
            'MediaPipe.tox: ' + MEDIAPIPE + '\n\n' + base64.b64decode(licence.stdout).decode())
    shutil.copytree(ROOT / 'src', FOLDER / 'src', ignore=shutil.ignore_patterns('.DS_Store', '__pycache__'))
    (FOLDER / SET).mkdir(parents=True)
    for name in SET_FILES:
        if RELEASE and name.endswith('.wav'):
            continue
        shutil.copy2(ROOT / SET / name, FOLDER / SET / name)
    (FOLDER / 'takes').mkdir()
    shutil.copy2(ROOT / TEST_LINE, FOLDER / TEST_LINE)
    (FOLDER / 'Background').mkdir()
    (FOLDER / 'Recordings').mkdir()
    readme = (ROOT / 'docs' / 'README-제출.md').read_text().split('\n', 1)
    if RELEASE:
        head = ('https://github.com/penspanic/canon-room\n\n반주 음원(intro.wav, loop.wav)은 들어 있지 않다. '
                'iReal Pro 에서 내보내 `tools/make_set.py` 로 세트를 만든다(저장소 README). 음원 없이도 S 키 시험 선율로 '
                '방의 소리를 들을 수 있다.')
    else:
        head = NAME.replace('_', ' ') + ' · 공간조형 기말 프로젝트'
    (FOLDER / 'README.md').write_text(readme[0] + '\n\n' + head + '\n' + readme[1])
    shutil.copy2(ROOT / 'docs' / '구조.md', FOLDER / unicodedata.normalize('NFC', '구조.md'))
    shutil.copytree(ROOT / 'docs' / 'images', FOLDER / 'images')

    zip_path = OUT / f'{NAME}.zip'
    zip_path.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(FOLDER, NAME + '/')
        for f in sorted(FOLDER.rglob('*')):
            arc = unicodedata.normalize('NFC', f'{NAME}/{f.relative_to(FOLDER).as_posix()}')
            if f.name == '.DS_Store':
                continue
            if f.is_dir():
                z.write(f, arc + '/')
            else:
                # The tox barely compresses; store it as is.
                kind = zipfile.ZIP_STORED if f.suffix == '.tox' else zipfile.ZIP_DEFLATED
                z.write(f, arc, compress_type=kind)
    with zipfile.ZipFile(zip_path) as z:
        assert z.testzip() is None
        names = z.namelist()
    print(zip_path, '%.1f MB' % (zip_path.stat().st_size / 1e6))
    print('\n'.join(names))


if __name__ == '__main__':
    main()
