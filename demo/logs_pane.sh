#!/bin/bash
# Right-hand pane for the recording: only OpenShell's ALLOWED / DENIED decisions, green / red.
openshell logs "${1:-ng}" --tail --source sandbox 2>&1 \
 | grep --line-buffered -E "DENIED|ALLOWED" | grep --line-buffered -v "SSH\|engine:middleware\|NET:OPEN \[INFO\] ALLOWED" \
 | sed -u -E 's/^\[[0-9.]+\] //; s/\[sandbox\] \[OCSF \] \[ocsf\] //; s/\[http_event_kind[^]]*\]//; s/(DENIED)/\x1b[1;41;97m \1 \x1b[0m/; s/(ALLOWED)/\x1b[1;42;30m \1 \x1b[0m/'
