#!/usr/bin/env bash
# Brings one blog PR branch (post/<id>) up to date with origin/main.
# Every post PR regenerates the same shared pages (blog index, RSS, sitemap, llms.txt),
# so after one PR is merged the others conflict only in generated files. This merges
# origin/main, takes main's copy of any conflicting generated file, rebuilds the site from
# the merged sources and validates it. A conflict in a source file (content/, scripts/,
# js/, css/, src/, templates) is left for a person: the merge is aborted and the script exits 2.
# Usage: sync_post_branch.sh post/<id>   (run from the site repository root)
set -euo pipefail

branch="$1"
case "$branch" in post/*) ;; *) echo "not a post/ branch: $branch" >&2; exit 1 ;; esac

# The rebuild commits everything it changes, so start from a clean tree.
if [ -n "$(git status --porcelain | grep -v '^?? \.claude/' || true)" ]; then
  echo "working tree is not clean; commit or stash first" >&2
  exit 1
fi

git fetch --quiet origin main "$branch"
git switch --quiet -C "$branch" "origin/$branch"

if git merge-base --is-ancestor origin/main HEAD; then
  echo "$branch: already up to date"
  exit 0
fi

if ! git merge --no-edit --quiet origin/main >/dev/null 2>&1; then
  while IFS= read -r file; do
    case "$file" in
      content/*|scripts/*|js/*|css/*|src/*|.github/*|tests/*)
        echo "$branch: source conflict in $file, needs a person" >&2
        git merge --abort
        exit 2 ;;
      *) git checkout --theirs -- "$file" ;;
    esac
  done < <(git diff --name-only --diff-filter=U)
fi

python3 -c "import json; json.load(open('content/articles/articles.json'))"
python3 scripts/build_site.py >/dev/null
python3 scripts/validate_site.py
git add -A -- . ':!.claude'
if git rev-parse -q --verify MERGE_HEAD >/dev/null; then
  git commit --quiet --no-edit
elif ! git diff --cached --quiet; then
  git commit --quiet -m "Rebuild generated pages after merging main"
fi
git push --quiet origin "HEAD:$branch"
echo "$branch: updated"
