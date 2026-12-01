#!/bin/sh
# Runs hone's eval suite with `claude plugin eval`: each case gives a hone agent or skill a prepared repository and
# grades what it does. Arguments are passed on, and a flag given here again overrides this script's value:
#
#   evals/run.sh                                  every case, 3 runs each
#   evals/run.sh --tag reviewer --runs 1          one group, one run each
#
# The suite runs without the no-plugin baseline (--ablation none): most cases hand their task to a hone agent, which a
# session without hone does not have, so the baseline would measure nothing.
#
# Every run calls the model and is billed to your Claude credential; --max-cost-usd stops the suite at its ceiling.
# Results go to evals/results/.
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)

# In a session Claude Code puts a plugin's bin/ on the Bash tool's PATH; inside an eval it does not.
PATH="$root/bin:$PATH"
# On macOS, /usr/bin/python3 is a stub that asks xcrun for the real one, which the eval's sandbox gets in the way of.
if [ "$(uname -s)" = Darwin ] && developer=$(xcode-select -p 2>/dev/null); then
  PATH="$developer/usr/bin:$PATH"
fi
export PATH

# The judge is Sonnet, not the default Haiku: it costs cents per suite and judges a long plan more steadily.
exec claude plugin eval "$root" --trust-plugin --scaffold --ablation none --no-publish --max-cost-usd 10 \
  --judge-model sonnet \
  --allow-tools Write "Bash(git:*)" "Bash(hone:*)" "Bash(grep:*)" "Bash(ls:*)" "Bash(find:*)" "Bash(cat:*)" \
  "$@"
