#!/bin/zsh
# Open the working TOE in TouchDesigner and wait until the dev bridge answers.
cd "${0:A:h}/.."
pgrep -x TouchDesigner >/dev/null && { echo "TouchDesigner already running"; exit 1; }
open -a TouchDesigner "${1:-Canon_Room.toe}"
for i in {1..90}; do
  code=$(curl -s -m 2 -o /dev/null -w "%{http_code}" "http://127.0.0.1:9980/" 2>/dev/null)
  [[ $code == 403 ]] && { echo "bridge ready (${i}s)"; exit 0; }
  sleep 1
done
echo "bridge not ready"; exit 1
