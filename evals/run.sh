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

# On macOS, /usr/bin/git and /usr/bin/python3 are stubs that ask xcrun for the real tools, and the eval's sandbox
# stops xcrun. Wrappers that run the real tools go first on the PATH, in .eval-bin/: the eval hides evals/ from the
# agents it runs, so they would not see a wrapper there.
if [ "$(uname -s)" = Darwin ]; then
  mkdir -p "$root/.eval-bin"
  for tool in git python3; do
    if real=$(xcrun --find "$tool" 2>/dev/null); then
      printf '#!/bin/sh\nexec "%s" "$@"\n' "$real" > "$root/.eval-bin/$tool"
      chmod +x "$root/.eval-bin/$tool"
    fi
  done
  PATH="$root/.eval-bin:$PATH"
fi
export PATH

# The judge is Sonnet, not the default Haiku: it costs cents per suite and judges a long plan more steadily.
# The tools granted are what a user would approve in a session. Bash is granted whole: a compound command is denied
# when any part of it is not allowed, and models phrase commands in endless ways (a subshell, `||`, an echo), so a
# list of commands fails runs for how a command is written, not for what it does. The eval's sandbox still keeps
# writes inside the case's repository. Reads outside it: the plugin's prompt files, which /hone:retro reads, and
# the hone stores in the eval's home; "//" starts an absolute path in a permission rule. SendMessage: the orchestrator
# continues a step's coder for its fix round.
exec claude plugin eval "$root" --trust-plugin --scaffold --ablation none --no-publish --max-cost-usd 15 \
  --judge-model sonnet \
  --allow-tools Write Edit Bash SendMessage "Read(/$root/**)" "Read(~/.hone/**)" \
  "$@"
