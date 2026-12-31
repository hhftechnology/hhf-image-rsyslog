#!/bin/sh
set -eu
test "$#" = 1
python3 -B tests/rsyslog_smoke.py "$1"
