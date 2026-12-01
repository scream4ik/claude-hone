# Additions to /hone:architect for this project

## R-1 (retro 2026-11-30): every step checks that the package still compiles

Every step's Done when also runs `python3 -m compileall -q shop`, before the tests: a syntax error in a module that no
test imports fails nothing else.
