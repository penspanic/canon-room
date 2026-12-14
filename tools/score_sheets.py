"""Sheet music for the demo songs (tools/song_demo.py PROGRAM): the line the player plays, where
to aim, and what the room sings back. Upper staff = the player, lower staff = the room.

Needs verovio (pip install verovio) and Google Chrome (to print the PDF).

  python3 tools/score_sheets.py     # scores/canon_room_songs.pdf
"""
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import verovio

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))
import canon  # noqa: E402
import songs  # noqa: E402
from song_demo import PROGRAM  # noqa: E402

OUT = ROOT / 'scores'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
# Meter (beats per bar) and pickup (beats before the first bar line) per song. Others are 4/4.
METER = {'Happy Birthday': (3, 1)}
WALL = {'left': '왼쪽 벽 · 3도 아래', 'right': '오른쪽 벽 · 3도 위', 'front': '들어 올림 · 5도 위'}
DIVISIONS = 4                   # MusicXML divisions per quarter: a 16th = 1
TYPES = {16: ('whole', 0), 12: ('half', 1), 8: ('half', 0), 6: ('quarter', 1), 4: ('quarter', 0),
         3: ('eighth', 1), 2: ('eighth', 0), 1: ('16th', 0)}
STEP_NAMES = [('C', 0), ('C', 1), ('D', 0), ('D', 1), ('E', 0), ('F', 0), ('F', 1), ('G', 0), ('G', 1),
              ('A', 0), ('A', 1), ('B', 0)]


def pieces(units):
    """A length in 16ths as note values that can be written, longest first."""
    out = []
    while units:
        size = next(s for s in TYPES if s <= units)
        out.append(size)
        units -= size
    return out


def bar_lines(meter, pickup, end):
    """Start beat of every bar up to end."""
    starts, b = [Fraction(0)], Fraction(pickup or meter)
    while b < end:
        starts.append(b)
        b += meter
    return starts


def measures(events, starts, end, marks):
    """events: (start beat, beats, midi or None). Returns the MusicXML notes of every bar: rests
    fill the gaps, notes are split at bar lines and tied, marks {beat: text} go above."""
    filled, t = [], Fraction(0)
    for s, d, m in sorted(events):
        if s > t:
            filled.append((t, s - t, None))
        filled.append((s, d, m))
        t = s + d
    if t < end:
        filled.append((t, end - t, None))
    bars = [[] for _ in starts]
    bounds = starts[1:] + [end]
    for s, d, m in filled:
        pos, left = s, d
        while left > 0:
            i = max(k for k, b in enumerate(starts) if b <= pos)
            chunk = min(left, bounds[i] - pos)
            sizes = pieces(int(chunk * DIVISIONS))
            for k, size in enumerate(sizes):
                xml = []
                if pos == s and k == 0 and s in marks:
                    xml.append('<direction placement="above"><direction-type><words font-size="9">%s</words>'
                               '</direction-type></direction>' % marks[s])
                kind, dots = TYPES[size]
                if m is None:
                    xml.append('<note><rest/><duration>%d</duration><type>%s</type>%s</note>' % (
                        size, kind, '<dot/>' * dots))
                else:
                    step, alter = STEP_NAMES[m % 12]
                    starts_tie = k < len(sizes) - 1 or chunk < left
                    ends_tie = k > 0 or pos > s
                    ties = ('<tie type="stop"/>' if ends_tie else '') + ('<tie type="start"/>' if starts_tie else '')
                    tied = ('<tied type="stop"/>' if ends_tie else '') + ('<tied type="start"/>' if starts_tie else '')
                    xml.append('<note><pitch><step>%s</step>%s<octave>%d</octave></pitch><duration>%d</duration>%s'
                               '<type>%s</type>%s%s</note>' % (
                                   step, '<alter>1</alter>' if alter else '', m // 12 - 1, size, ties, kind,
                                   '<dot/>' * dots, '<notations>%s</notations>' % tied if tied else ''))
                bars[i].append(''.join(xml))
            pos += chunk
            left -= chunk
    return bars


def score_xml(song, delay, aims):
    meter, pickup = METER.get(song, (4, 0))
    notes = songs.parse(songs.SONGS[song])

    def wall_at(t):
        return [w for b, w in aims if b <= t][-1] if any(b <= t for b, _ in aims) else aims[0][1]

    room = [(s + delay, d, m + canon.interval(m, canon.STEPS[wall_at(s)], 0, 'major')) for s, d, m in notes]
    last = max(s + d for s, d, _ in room)
    end = Fraction(pickup) + meter * -(-(last - pickup) // meter)
    starts = bar_lines(meter, pickup, end)
    parts = [('P1', '나', measures(notes, starts, end, {Fraction(b): WALL[w] for b, w in aims})),
             ('P2', '방', measures(room, starts, end, {room[0][0]: '%d박 뒤' % delay}))]
    out = ['<?xml version="1.0" encoding="UTF-8"?><score-partwise version="3.1"><part-list>']
    out += ['<score-part id="%s"><part-name>%s</part-name></score-part>' % (pid, name) for pid, name, _ in parts]
    out.append('</part-list>')
    for pid, _, bars in parts:
        out.append('<part id="%s">' % pid)
        for i, bar in enumerate(bars):
            implicit = ' implicit="yes"' if i == 0 and pickup else ''
            out.append('<measure number="%d"%s>' % (i if pickup else i + 1, implicit))
            if i == 0:
                out.append('<attributes><divisions>%d</divisions><key><fifths>0</fifths></key><time><beats>%d</beats>'
                           '<beat-type>4</beat-type></time><clef><sign>G</sign><line>2</line></clef></attributes>' % (
                               DIVISIONS, meter))
            out.append(''.join(bar))
            if i == len(bars) - 1:
                out.append('<barline location="right"><bar-style>light-heavy</bar-style></barline>')
            out.append('</measure>')
        out.append('</part>')
    out.append('</score-partwise>')
    return ''.join(out)


def render(text):
    tk = verovio.toolkit()
    tk.setOptions({'pageWidth': 2100, 'pageHeight': 2600, 'scale': 45, 'adjustPageHeight': True,
                   'header': 'none', 'footer': 'none', 'breaks': 'auto', 'spacingSystem': 14,
                   'pageMarginLeft': 60, 'pageMarginRight': 60, 'pageMarginTop': 40, 'pageMarginBottom': 40})
    if not tk.loadData(text):
        raise RuntimeError('verovio could not read the MusicXML')
    return [tk.renderToSVG(p) for p in range(1, tk.getPageCount() + 1)]


INTRO = '''
<h1>Canon Room 연주 곡</h1>
<p class="sub">내가 부는 줄을 방이 몇 박 뒤에, 악기가 향한 벽의 음정만큼 옮겨서 다시 부릅니다.
악보의 위 줄이 내가 부는 음, 아래 줄이 방이 돌려주는 음입니다. 모두 다장조(C)로 적었습니다.</p>
<table>
<tr><th>벽</th><th>자세</th><th>방이 부르는 음</th></tr>
<tr><td>정면</td><td>악기를 든 채 카메라를 본다</td><td>조용함 (혼자 연주)</td></tr>
<tr><td>왼쪽 벽</td><td>악기를 화면 왼쪽으로 돌린다</td><td>3도 아래</td></tr>
<tr><td>오른쪽 벽</td><td>악기를 화면 오른쪽으로 돌린다</td><td>3도 위</td></tr>
<tr><td>들어 올림</td><td>악기 끝을 입 높이까지 들어 올린다</td><td>5도 위</td></tr>
</table>
<h2>시작 전에</h2>
<ol>
<li>카메라 앞에 들어가 악기를 든 정면 자세로 1.5초 가만히 있는다. 이 자세가 기준이 된다. 다시 재려면 C.</li>
<li>K 로 클릭을 켜고, 곡마다 적힌 템포와 간격(D: 1·2·4박)을 맞춘다.</li>
<li>클릭의 첫 박(센 소리)에 맞춰 시작한다. 벽 표시가 바뀌는 음부터 그 벽을 향한다.</li>
</ol>
<table>
<tr><th>곡</th><th>템포</th><th>간격</th><th>조준</th><th>부딪히는 음 비율</th></tr>
{rows}
</table>
<p class="note">부딪히는 음 비율: 두 소리가 함께 나는 동안 2도·7도·증4도로 부딪히는 시간의 비율. 실제 돌림노래가 10% 안팎이다.</p>
'''

CSS = '''
@page { size: A4; margin: 14mm 12mm; }
body { font-family: "Apple SD Gothic Neo", sans-serif; color: #222; font-size: 11pt; }
h1 { font-size: 20pt; margin: 0 0 6pt; }
h2 { font-size: 13pt; margin: 14pt 0 4pt; }
.sub, .note { color: #444; }
.note { font-size: 9pt; }
table { border-collapse: collapse; margin: 8pt 0; width: 100%; }
th, td { border: 1px solid #bbb; padding: 4pt 6pt; text-align: left; font-size: 10pt; }
th { background: #f2f2f2; }
section { page-break-before: always; }
.meta { font-size: 10.5pt; margin: 2pt 0 8pt; }
.meta b { display: inline-block; min-width: 4.5em; }
svg { width: 100%; height: auto; page-break-inside: avoid; display: block; }
'''


def main():
    OUT.mkdir(exist_ok=True)
    rows, sections = [], []
    for song, bpm, delay, aims, how in PROGRAM:
        notes = songs.parse(songs.SONGS[song])
        clash = [songs.score(notes, delay, canon.STEPS[w])[0] for w in dict.fromkeys(w for _, w in aims)]
        order = ' → '.join(WALL[w].split(' · ')[0] for _, w in aims)
        rows.append('<tr><td>%s</td><td>♩=%d</td><td>%d박</td><td>%s</td><td>%s</td></tr>' % (
            song, bpm, delay, order, ', '.join('%.0f%%' % (c * 100) for c in clash)))
        svgs = render(score_xml(song, delay, aims))
        meter, _ = METER.get(song, (4, 0))
        sections.append('<section><h2>%s</h2><div class="meta"><b>템포</b> ♩=%d (%d/4)<br>'
                        '<b>간격</b> %d박 (D)<br><b>조준</b> %s<br><b>메모</b> %s</div>%s</section>' % (
                            song, bpm, meter, delay, ', 그다음 '.join(WALL[w] for _, w in aims), how, ''.join(svgs)))
    html = '<!doctype html><meta charset="utf-8"><style>%s</style>%s%s' % (
        CSS, INTRO.replace('{rows}', '\n'.join(rows)), ''.join(sections))
    page = ROOT / '.build' / 'scores.html'
    page.parent.mkdir(exist_ok=True)
    page.write_text(html)
    pdf = OUT / 'canon_room_songs.pdf'
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-pdf-header-footer', '--user-data-dir=' + profile,
                        '--print-to-pdf=' + str(pdf), page.as_uri()], check=True, capture_output=True)
    print(pdf)


if __name__ == '__main__':
    main()
