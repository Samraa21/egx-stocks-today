#!/usr/bin/env bash
# ffmpeg and the Python packages. 23 Dec 2026: Ubuntu's download server hung for minutes, so each try has a time limit;
# if it never answers, the ffmpeg that comes with the imageio-ffmpeg package is used instead (make.ff()).
set -u
if ! command -v ffmpeg >/dev/null; then
  for i in 1 2; do
    timeout 120 sudo apt-get update -qq && timeout 180 sudo apt-get install -y -qq --no-install-recommends ffmpeg && break
    echo "ffmpeg install, try $i: the download server did not answer"
    sleep 5
  done
  command -v ffmpeg >/dev/null || echo "using the ffmpeg from the Python package"
fi
for i in 1 2 3 4; do
  timeout 300 pip install -q -r requirements.txt && exit 0
  sleep 15
done
echo "::error title=EGX error::the Python packages could not be downloaded"
exit 1
