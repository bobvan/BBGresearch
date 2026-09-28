#!/usr/bin/env bash
# docs/charter/ is Bob-governed: agents PROPOSE (branch + message), only Bob MERGES.
# Mechanically: every agent commit carries a "Claude-Session:" / "Co-Authored-By: Claude" trailer and Bob's own do not,
# so a commit that touches docs/charter/ AND carries an agent trailer is an agent editing the charter -- refuse to push it.
# Installed as the shared repo's pre-push hook (the common .git dir, so it covers all three worktrees); also runnable by hand:
#     tools/charter_guard.sh <range>      e.g. tools/charter_guard.sh origin/main..HEAD
# Exit 1 = refuse. Bypass only with Bob's word: CHARTER_GUARD_BYPASS=1 git push ...
set -u
check_range() {
  local range="$1" bad=0 c
  for c in $(git rev-list "$range" -- docs/charter 2>/dev/null); do
    if git log -1 --format=%B "$c" | grep -qiE '^(Claude-Session:|Co-Authored-By: Claude)'; then
      echo "charter_guard: REFUSED -- commit ${c:0:9} touches docs/charter/ and carries an agent trailer:" >&2
      git log -1 --format='   %h %s' "$c" >&2; bad=1
    fi
  done
  return $bad
}
if [ "${CHARTER_GUARD_BYPASS:-}" = "1" ]; then exit 0; fi
if [ $# -ge 1 ] && [ "${1#refs/}" = "$1" ] && [ $# -le 1 ]; then check_range "$1"; exit $?; fi
# pre-push: stdin lines "<local ref> <local sha> <remote ref> <remote sha>"
rc=0
while read -r lref lsha rref rsha; do
  [ "$lsha" = "0000000000000000000000000000000000000000" ] && continue
  if [ "$rsha" = "0000000000000000000000000000000000000000" ]; then range="$lsha --not --remotes"; else range="$rsha..$lsha"; fi
  check_range "$range" || rc=1
done
[ $rc -ne 0 ] && echo "charter_guard: only Bob merges docs/charter/ -- propose on a branch and message him. (CHARTER_GUARD_BYPASS=1 only with his word.)" >&2
exit $rc
