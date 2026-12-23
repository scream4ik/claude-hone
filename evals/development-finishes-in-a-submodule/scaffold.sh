#!/bin/bash
# The shop package in a git submodule, packages/shop, of a main repository that holds only the project's CLAUDE.md
# and .claude/hone.json, with step S1's approved plan. Both repositories have an origin: a bare repository in
# .remotes/, which git ignores. The main repository is on the branch feat/discount-range, and the submodule's HEAD is
# detached, as `git submodule update` leaves it.
set -euo pipefail

case_dir=$(cd "$(dirname "$0")" && pwd)
fixtures=$(cd "$case_dir/../fixtures" && pwd)
work=$(pwd)
git() { command git -c user.name=shop -c user.email=shop@example.com -c protocol.file.allow=always "$@"; }

mkdir -p .remotes/seed
git init -q --bare -b main .remotes/shop.git
git init -q --bare -b main .remotes/app.git

# The package's own repository.
cp -R "$fixtures/shop/shop" "$fixtures/shop/tests" "$fixtures/shop/data" .remotes/seed/
cp "$fixtures/shop/CLAUDE.md" .remotes/seed/
(
  cd .remotes/seed
  git init -q -b main
  git add -A
  git commit -q -m "shop"
  git push -q "$work/.remotes/shop.git" main
)
rm -rf .remotes/seed

# The main repository.
git init -q -b main
printf '.remotes/\nplans/\n' >> .git/info/exclude
mkdir -p .claude
cat > CLAUDE.md <<'EOF'
# shop app

The web shop. Its code is the shop package, in the git submodule packages/shop; its rules are in
packages/shop/CLAUDE.md.

- Run the shop's tests with `cd packages/shop && python3 -m unittest discover -s tests -t .`
EOF
cat > .claude/hone.json <<'EOF'
{"packages": [{"name": "shop", "path": "packages/shop"}]}
EOF
git submodule add -q "$work/.remotes/shop.git" packages/shop
git add -A
git commit -q -m "shop app"
git remote add origin "$work/.remotes/app.git"
git push -q origin main
git checkout -q -b feat/discount-range
git -C packages/shop checkout -q --detach

cp -R "$case_dir/plans" .
