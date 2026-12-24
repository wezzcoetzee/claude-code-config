#!/usr/bin/env bash
# PreToolUse guard: refuses hand-written polling and points the agent at a real waiter instead.
# Exit 2 blocks the tool call and returns the message on stderr to the agent.
#
# Blocks:
#   - `gh pr checks --watch`
#   - a while/until/for loop that sleeps and reads PR or Actions state (gh pr checks/view/status,
#     gh run view/list, gh api pulls|check-runs|...)
#   - any `sleep` over 30s. The agent is parked doing nothing; run_in_background re-invokes it
#     when the command exits, and the babysit-pr waiter covers PRs.
#
# Hand-rolled watchers kept reading the previous commit's checks, treating a failed `gh` call as
# "all done", spinning forever on a failed check, and missing review comments. One-off reads such
# as `gh pr checks 12` or `gh run view 123 --log-failed` are not loops and pass through.
#
# Fails open: anything it can't determine (no jq, no command, `sleep "$n"`) is allowed through.
set -uo pipefail

command -v jq >/dev/null 2>&1 || exit 0

cmd=$(jq -r '.tool_input.command // empty')
[[ "$cmd" == *sleep* || "$cmd" == *gh* ]] || exit 0
[[ "$cmd" == *pr-wait* ]] && exit 0

# Heredoc bodies are data (PR bodies, scripts written to disk), not the command being run, but
# whatever follows the terminator is. Drop only the body lines. `<<<` here-strings are inline.
scan=$(awk '
  delim != "" { if ($0 ~ "^[\t ]*" delim "$") delim = ""; next }
  {
    print
    line = $0
    gsub(/<<</, "", line)
    if (match(line, /<<-?[ \t]*["'\'']?[A-Za-z_][A-Za-z0-9_]*/)) {
      delim = substr(line, RSTART, RLENGTH)
      sub(/^<<-?[ \t]*["'\'']?/, "", delim)
    }
  }
' <<<"$cmd")

max_sleep=30
gh_read='gh[[:space:]]+(pr[[:space:]]+(checks|view|status)|run[[:space:]]+(view|list)|api[[:space:]][^|;&]*(pulls|check-runs|check-suites|statuses|actions/runs|graphql))'
watch='gh[[:space:]]+pr[[:space:]]+checks[^|;&]*--watch'
sleeps='(^|[[:space:];&|])sleep[[:space:]]'
sleep_arg='(^|[[:space:];&|(])sleep[[:space:]]+([0-9]+)(\.[0-9]+)?([smhd]?)([[:space:];&|)]|$)'
# A loop is a while/until/for keyword plus a `do`, however many statements sit between them.
loop_kw='(^|[[:space:];&|(])(while|until|for)[[:space:]]'
loop_do='(;|'$'\n'')[[:space:]]*do([[:space:]]|$)'

block() {
  printf '%s\n' \
    "Blocked: $1" \
    "Waiting on a PR: run the waiter below once with --timeout 0 and act on its status." \
    "If it says timeout, wait: under T3, call watch_pull_request and end your turn. Elsewhere, run it in the background and act on the JSON line it prints when it exits:" \
    "  node ~/.claude/skills/babysit-pr/scripts/pr-wait.mts <pr> [--checks-only] [--timeout 0|30m]" \
    "Waiting on anything else: run the command itself with run_in_background, or use Monitor; you are re-invoked when it finishes." >&2
  exit 2
}

if [[ "$scan" =~ $watch ]]; then
  block "gh pr checks --watch only watches checks, ignores review comments, and blocks until the tool timeout."
fi

if [[ "$scan" =~ $gh_read && "$scan" =~ $loop_kw && "$scan" =~ $loop_do && "$scan" =~ $sleeps ]]; then
  block "hand-written GitHub poll loop."
fi

rest=$scan
while [[ "$rest" =~ $sleep_arg ]]; do
  seconds=${BASH_REMATCH[2]}
  case ${BASH_REMATCH[4]} in
    m) seconds=$((seconds * 60)) ;;
    h) seconds=$((seconds * 3600)) ;;
    d) seconds=$((seconds * 86400)) ;;
  esac
  ((seconds > max_sleep)) && block "sleep over ${max_sleep}s is polling by hand."
  rest=${rest#*"${BASH_REMATCH[0]}"}
done

exit 0
