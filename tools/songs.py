"""Well-known (public domain) melodies, and how well each works as a canon in the room.

For every song, every delay (beats) and every interval (scale steps, as a wall sets them) it
plays the line against itself moved and later, and measures how much of the time the two voices
clash (seconds, sevenths, tritone; a fourth counts a little). Lower is better.

  python3 tools/songs.py            # table of the best settings per song
"""
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))
import canon  # noqa: E402

NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}

# Melodies in C major, 'name:beats' (beats default 1). 6/8 songs count a dotted quarter as a beat.
SONGS = {
    'Frère Jacques (네 형제/우리 형제)': '''C4 D4 E4 C4  C4 D4 E4 C4  E4 F4 G4:2  E4 F4 G4:2
        G4:.5 A4:.5 G4:.5 F4:.5 E4 C4  G4:.5 A4:.5 G4:.5 F4:.5 E4 C4  C4 G3 C4:2  C4 G3 C4:2''',
    'Row, Row, Row Your Boat': '''C4 C4  C4:2/3 D4:1/3 E4  E4:2/3 D4:1/3 E4:2/3 F4:1/3  G4:2
        C5:1/3 C5:1/3 C5:1/3 G4:1/3 G4:1/3 G4:1/3 E4:1/3 E4:1/3 E4:1/3 C4:1/3 C4:1/3 C4:1/3
        G4:2/3 F4:1/3 E4:2/3 D4:1/3  C4:2''',
    'Twinkle Twinkle (반짝반짝 작은 별)': '''C4 C4 G4 G4 A4 A4 G4:2  F4 F4 E4 E4 D4 D4 C4:2
        G4 G4 F4 F4 E4 E4 D4:2  G4 G4 F4 F4 E4 E4 D4:2
        C4 C4 G4 G4 A4 A4 G4:2  F4 F4 E4 E4 D4 D4 C4:2''',
    'Ode to Joy (환희의 송가)': '''E4 E4 F4 G4 G4 F4 E4 D4 C4 C4 D4 E4 E4:1.5 D4:.5 D4:2
        E4 E4 F4 G4 G4 F4 E4 D4 C4 C4 D4 E4 D4:1.5 C4:.5 C4:2
        D4 D4 E4 C4 D4 E4:.5 F4:.5 E4 C4 D4 E4:.5 F4:.5 E4 D4 C4 D4 G3:2
        E4 E4 F4 G4 G4 F4 E4 D4 C4 C4 D4 E4 D4:1.5 C4:.5 C4:2''',
    'Jingle Bells (후렴)': '''E4 E4 E4:2  E4 E4 E4:2  E4 G4 C4 D4  E4:4  F4 F4 F4 F4  F4 E4 E4 E4:.5 E4:.5
        E4 D4 D4 E4  D4:2 G4:2  E4 E4 E4:2  E4 E4 E4:2  E4 G4 C4 D4  E4:4
        F4 F4 F4 F4  F4 E4 E4 E4:.5 E4:.5  G4 G4 F4 D4  C4:4''',
    'Pachelbel Canon (주선율, 단순화)': '''E5:2 D5:2 C5:2 B4:2 A4:2 G4:2 A4:2 B4:2
        E5:2 D5:2 C5:2 B4:2 A4:2 G4:2 A4:2 B4:2
        C5 B4 A4 G4 F4 E4 F4 D4  C5 B4 A4 G4 F4 E4 F4 D4''',
    'Silent Night (고요한 밤)': '''G4:1.5 A4:.5 G4 E4:3  G4:1.5 A4:.5 G4 E4:3  D5:2 D5 B4:3  C5:2 C5 G4:3
        A4:2 A4 C5:1.5 B4:.5 A4  G4:1.5 A4:.5 G4 E4:3  A4:2 A4 C5:1.5 B4:.5 A4  G4:1.5 A4:.5 G4 E4:3
        D5:2 D5 F5:1.5 D5:.5 B4  C5:3 E5:3  C5 G4 E4 G4:1.5 F4:.5 D4  C4:6''',
    'Mary Had a Little Lamb (떴다 떴다 비행기)': '''E4 D4 C4 D4 E4 E4 E4:2  D4 D4 D4:2 E4 G4 G4:2
        E4 D4 C4 D4 E4 E4 E4 E4  D4 D4 E4 D4 C4:4''',
    'London Bridge': '''G4:1.5 A4:.5 G4 F4  E4 F4 G4:2  D4 E4 F4:2  E4 F4 G4:2
        G4:1.5 A4:.5 G4 F4  E4 F4 G4:2  D4:2 G4:2  E4 C4:3''',
    'Happy Birthday': '''G4:.75 G4:.25 A4 G4 C5 B4:2  G4:.75 G4:.25 A4 G4 D5 C5:2
        G4:.75 G4:.25 G5 E5 C5 B4 A4  F5:.75 F5:.25 E5 C5 D5 C5:3''',
}
DELAYS = [1, 2, 4, 8]
STEPS = {0: '같은 음', -7: '옥타브 아래', 2: '3도 위', -2: '3도 아래', 4: '5도 위', -3: '4도 아래',
         -4: '5도 아래', -5: '6도 아래', 5: '6도 위', -9: '옥타브+3도 아래'}
CLASH = {0: 0, 3: 0, 4: 0, 7: 0, 8: 0, 9: 0, 5: 0.3, 1: 1, 2: 1, 6: 1, 10: 1, 11: 1}


def parse(text):
    notes, t = [], Fraction(0)
    for tok in text.split():
        name, _, beats = tok.partition(':')
        d = Fraction(beats) if beats else Fraction(1)
        m = 12 * (int(name[-1]) + 1) + NAMES[name[0]] + name[1:-1].count('#') - name[1:-1].count('b')
        notes.append((t, d, m))
        t += d
    return notes


def at(notes, t):
    for s, d, m in notes:
        if s <= t < s + d:
            return m
    return None


def score(notes, delay, steps, grid=Fraction(1, 12)):
    """Share of the time both voices sound that they clash, and of the beats (on-beat moments)."""
    end = notes[-1][0] + notes[-1][1]
    t, both, bad, beats, bad_beats = Fraction(delay), 0, 0.0, 0, 0.0
    while t < end:
        a, b = at(notes, t), at(notes, t - delay)
        if a is not None and b is not None:
            b += canon.interval(b, steps, 0, 'major')
            c = CLASH[abs(a - b) % 12]
            both += 1
            bad += c
            if t.denominator == 1:
                beats += 1
                bad_beats += c
        t += grid
    return bad / max(both, 1), bad_beats / max(beats, 1)


def main():
    for song, text in SONGS.items():
        notes = parse(text)
        rows = sorted(((score(notes, d, s), d, s) for d in DELAYS for s in STEPS), key=lambda r: r[0][0])
        print(f'\n{song}  ({float(notes[-1][0] + notes[-1][1]):g} beats)')
        for (clash, on_beat), d, s in rows[:5]:
            print(f'   {d} beats later, {STEPS[s]:<10s}  clash {clash:5.1%}   on beats {on_beat:5.1%}')


if __name__ == '__main__':
    main()
