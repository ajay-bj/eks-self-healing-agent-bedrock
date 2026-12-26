#!/bin/sh
# Print a template with its ${VARIABLE} placeholders filled in from your shell.
#
#   sh scripts/fill.sh iam/agent-trust-policy.json
#   sh scripts/fill.sh k8s/30-agent.yaml | kubectl apply -f -
#
# Works in Git Bash, WSL, macOS and Linux (only needs sh, grep and sed).
# Unlike envsubst, it stops with an error if a variable is not set,
# instead of silently leaving a blank.
set -eu

if [ $# -ne 1 ] || [ ! -f "$1" ]; then
  echo "usage: sh scripts/fill.sh <template-file>" >&2
  exit 2
fi
file=$1
script=""

for name in ACCOUNT_ID AWS_REGION OIDC_PROVIDER GITHUB_REPO GITHUB_BRANCH GITHUB_OIDC_SUB AGENT_ROLE_ARN AGENT_IMAGE; do
  if grep -q "\${$name}" "$file"; then
    eval "value=\${$name:-}"
    if [ -z "$value" ]; then
      echo "fill.sh: \$$name is not set. Run: source ~/self-healing-lab.env" >&2
      exit 1
    fi
    script="${script}s|\\\${$name}|$value|g;"
  fi
done

if [ -z "$script" ]; then
  cat "$file"
else
  sed "$script" "$file"
fi

if grep -q '\${[A-Z_]*}' "$file" && sed "$script" "$file" | grep -q '\${[A-Z_]*}'; then
  echo "fill.sh: $file still has placeholders this script does not know about" >&2
  exit 1
fi
