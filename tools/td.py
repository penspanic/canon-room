"""Send Python to the running TouchDesigner through the development bridge.

  python3 tools/td.py -c "result = op('/project1').path"
  python3 tools/td.py tools/some_script.py
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 9980


def run(code, timeout=60):
    token = (ROOT / 'tools' / '.bridge_token').read_text().strip()
    request = urllib.request.Request(
        f'http://127.0.0.1:{PORT}/?token={token}', data=code.encode('utf-8'),
        headers={'X-Bridge-Token': token, 'Content-Type': 'text/plain'}, method='POST')
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode('utf-8'))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('file', nargs='?')
    parser.add_argument('-c', '--code')
    parser.add_argument('--timeout', type=float, default=60)
    args = parser.parse_args()
    code = args.code if args.code is not None else Path(args.file).read_text()
    reply = run(code, args.timeout)
    if reply.get('out'):
        print(reply['out'], end='')
    if reply.get('result') is not None:
        print(json.dumps(reply['result'], ensure_ascii=False, indent=1))
    if not reply.get('ok'):
        print(reply.get('error'), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
