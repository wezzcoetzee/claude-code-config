#!/usr/bin/env bash
# PreToolUse guard: refuses commits and pushes on the default branch, and force
# pushes that aren't lease-protected. Exit 2 blocks the tool call and returns the
# message on stderr to the agent.
#
# Fails open: anything it can't determine (no jq, not a repo, no default branch,
# a cd or -C dir the shell would have to expand) is allowed through rather than
# wedging legitimate work.
set -fuo pipefail

command -v jq >/dev/null 2>&1 || exit 0

cmd=$(jq -r '.tool_input.command // empty')
[[ "$cmd" == *git* ]] || exit 0

block() {
  printf '%s\n' "$1" >&2
  exit 2
}

# Prints one simple command per line, split on ; & | and newlines outside
# quotes. Quotes are dropped and the blanks and separators inside them are
# encoded (\x01-\x05), so a quoted run stays one word: a PR title or commit
# message that says "git commit" is not a commit, and `-C "a b"` keeps its
# space. Heredoc bodies and # comments are skipped, so an apostrophe in them
# does not open a quote.
segments() {
  # awk, not a bash loop: bash copies the string on every ${s:i:1} and +=, so a
  # 5 KB command took over a second, on every Bash call.
  printf '%s' "$1" | LC_ALL=C awk '
    { s = s (NR > 1 ? "\n" : "") $0 }
    END {
      n = length(s); out = ""; q = ""; here = ""
      for (i = 1; i <= n; i++) {
        c = substr(s, i, 1)
        if (q != "") {
          if (c == q) q = ""
          else if (c == "\\" && q == "\"") { i++; out = out substr(s, i, 1) }
          else if (c == " " || c == "\t") out = out "\001"
          else if (c == ";") out = out "\002"
          else if (c == "&") out = out "\003"
          else if (c == "|") out = out "\004"
          else if (c == "\n") out = out "\005"
          else out = out c
          continue
        }
        if (c == "\047" || c == "\"") q = c
        else if (c == "\\") {
          # A backslash-newline continues the line
          i++; c = substr(s, i, 1); out = out (c == "\n" ? " " : c)
        } else if (c == "#" && (out == "" || substr(out, length(out), 1) ~ /[ \t\n]/)) {
          # A comment starts a word and runs to the end of the line
          j = index(substr(s, i), "\n"); i = j ? i + j - 2 : n
        } else if (c == "<" && substr(s, i, 2) == "<<" && substr(s, i + 2, 1) != "<") {
          # <<EOF, <<-EOF, <<\047EOF\047: remember the delimiter, skip the body after this line
          j = i + 2
          if (substr(s, j, 1) == "-") j++
          while (substr(s, j, 1) ~ /[ \t]/) j++
          d = ""
          while (j <= n && substr(s, j, 1) !~ /[ \t\n;&|<>()]/) { d = d substr(s, j, 1); j++ }
          gsub(/[\047"\\]/, "", d)
          if (d != "") here = d
          out = out " "; i = j - 1
        } else if (c == ";" || c == "&" || c == "|") out = out "\n"
        else if (c == "\n") {
          out = out "\n"
          if (here != "") {
            for (j = i + 1; j <= n; ) {
              rest = substr(s, j); k = index(rest, "\n")
              line = k ? substr(rest, 1, k - 1) : rest
              j += length(line) + 1
              sub(/^\t+/, "", line)
              if (line == here) break
            }
            i = j - 1; here = ""
          }
        } else out = out c
      }
      print out
    }'
}

# A quoted word as the shell would see it, for `sh -c '...'` and `eval "..."`
restore() {
  local s=${1//$'\x01'/ }
  s=${s//$'\x02'/;}
  s=${s//$'\x03'/&}
  s=${s//$'\x04'/|}
  printf '%s' "${s//$'\x05'/$'\n'}"
}

# The directory a `cd` or `-C` names, taken from base. "?" when the shell would
# have to expand it first ($var, `cmd`), or base is already unknown.
resolve() {
  local d=${1//$'\x01'/ } base=${2-}
  if [[ "$base" == "?" || "$d" == *'$'* || "$d" == *'`'* ]]; then
    echo "?"
    return
  fi
  [[ -z "$d" || "$d" == "~" ]] && d=$HOME
  [[ "$d" == "~/"* ]] && d=$HOME/${d#\~/}
  if [[ "$d" == /* || -z "$base" ]]; then echo "$d"; else echo "$base/$d"; fi
}

# Blocks one `git commit` or `git push` that targets the default branch of the
# repository in dir ('' is the hook's own cwd).
guard_git_call() {
  local sub=$1 dir=$2
  shift 2
  local -a args=("$@") git=(git)
  [[ "$dir" == "?" ]] && return
  [[ -n "$dir" ]] && git=(git -C "$dir")
  [[ " ${args[*]-} " == *" --dry-run "* ]] && return
  "${git[@]}" rev-parse --git-dir >/dev/null 2>&1 || return

  # --force-with-lease is deliberately allowed: it fails instead of clobbering.
  # -f can be bundled with other short flags (-fu).
  if [[ "$sub" == push && " ${args[*]-} " =~ [[:space:]](--force|-[[:alnum:]]*f[[:alnum:]]*)[[:space:]] ]]; then
    block "Blocked: unguarded force push. Use --force-with-lease so the push fails instead of overwriting someone else's commits."
  fi

  local branch target
  branch=$("${git[@]}" rev-parse --abbrev-ref HEAD 2>/dev/null) || return
  target=$branch

  # An explicit refspec decides the target, not HEAD: `git push origin feature`
  # while sitting on main is pushing feature. Destination side of `src:dst` wins.
  if [[ "$sub" == push ]]; then
    local -a positional=()
    local k=0 refspec
    while ((k < ${#args[@]})); do
      case "${args[k]}" in
        # Options whose value is the next word, not a remote or refspec
        -o | --push-option | --repo | --receive-pack | --exec) k=$((k + 1)) ;;
        -*) ;;
        *) positional+=("${args[k]}") ;;
      esac
      k=$((k + 1))
    done
    # A leading "+" on a refspec (`+main`, `+HEAD:main`) forces the update just like --force.
    for refspec in ${positional[@]+"${positional[@]:1}"}; do
      [[ "$refspec" == +* ]] && block "Blocked: unguarded force push (+refspec). Use --force-with-lease so the push fails instead of overwriting someone else's commits."
    done
    refspec="${positional[1]-}"
    if [[ -n "$refspec" ]]; then
      target="${refspec##*:}"
      target="${target#refs/heads/}"
      [[ "$target" == HEAD ]] && target=$branch
    fi
  fi

  local default candidate
  default=$("${git[@]}" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')
  if [[ -z "$default" ]]; then
    for candidate in main master; do
      if "${git[@]}" show-ref --verify --quiet "refs/heads/$candidate"; then
        default="$candidate"
        break
      fi
    done
  fi
  [[ -n "$default" && "$target" == "$default" ]] || return

  if [[ "$sub" == commit ]]; then
    block "Blocked: commit on the default branch ($default). Branch first: git switch -c <name>"
  fi
  block "Blocked: push to the default branch ($default). Push a feature branch and open a PR."
}

# Each git call runs where the last `cd` before it left the shell, or in its
# own `-C <dir>`. The subcommand is the first word after git's global options.
# `sh -c '...'` and `eval "..."` bodies are scanned as commands of their own.
scan() {
  local dir=$2 line first word sub call_dir i k
  local -a words
  while IFS= read -r line; do
    # Unquoted on purpose: split on blanks, with globbing off (set -f). Faster
    # than read <<<, which bash 3.2 runs through a temp file.
    words=($line)
    ((${#words[@]})) || continue
    k=0
    while ((k < ${#words[@]})) && [[ "${words[k]}" == "(" || "${words[k]}" == "{" ]]; do k=$((k + 1)); done
    first=${words[k]-}
    first=${first#[\(\{]}
    case "${first##*/}" in
      cd | pushd)
        dir=$(resolve "${words[k + 1]-}" "$dir")
        continue
        ;;
      eval)
        scan "$(restore "${words[*]:k+1}")" "$dir"
        continue
        ;;
      sh | bash | zsh)
        for ((i = k + 1; i < ${#words[@]}; i++)); do
          if [[ "${words[i]}" == -c ]]; then
            scan "$(restore "${words[i + 1]-}")" "$dir"
            break
          fi
        done
        continue
        ;;
    esac
    for ((i = k; i < ${#words[@]}; i++)); do
      word=${words[i]##*\$\(}
      word=${word#\(}
      word=${word#\`}
      [[ "$word" == git || "$word" == */git ]] && break
    done
    ((i < ${#words[@]})) || continue
    call_dir=$dir
    i=$((i + 1))
    while ((i < ${#words[@]})) && [[ "${words[i]}" == -* ]]; do
      case "${words[i]}" in
        -C)
          call_dir=$(resolve "${words[i + 1]-}" "$call_dir")
          i=$((i + 1))
          ;;
        -c | --git-dir | --work-tree | --namespace | --config-env) i=$((i + 1)) ;;
      esac
      i=$((i + 1))
    done
    # `git push` and (git commit) leave the closing ` or ) on the subcommand
    sub=${words[i]-}
    sub=${sub%%[\)\`]*}
    [[ "$sub" == commit || "$sub" == push ]] || continue
    guard_git_call "$sub" "$call_dir" ${words[@]+"${words[@]:i+1}"}
  done < <(segments "$1")
}

scan "$cmd" ""
exit 0
