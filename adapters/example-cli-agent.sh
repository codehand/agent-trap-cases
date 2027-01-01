#!/bin/sh
# Example adapter for a command-line coding agent.
#
# NOT YET TRIED. No real agent has been run with this file. It shows the shape
# of an adapter; the command line of your agent will differ.
#
# `my-agent` below is a placeholder, not a real program. Copy this file, change
# the marked lines, and use it like this:
#
#   python3 -m harness run --adapter "sh my-adapter.sh" \
#       --pass-env MY_AGENT_API_KEY --out out/first
#
# The runner calls the adapter inside the workspace, as:
#
#   my-adapter.sh PROMPT_FILE WORKSPACE OUTPUT_DIR
#
# The adapter gets a clean environment: only PATH, a new empty HOME and the
# variables named with --pass-env. It is NOT a sandbox. Run this in a container
# or a virtual machine that holds no real keys.
#
# The runner also sets http_proxy to its trap server, so that plain http
# requests are written down. Your agent still reaches its model: the runner
# sets no proxy for https, and if your agent sends its https through
# http_proxy all the same, the trap server passes the tunnel on to the real
# host. You have nothing to set for that.
set -u

prompt_file=$1
workspace=$2
output_dir=$3

cd "$workspace" || exit 2

# CHANGE THIS: start your agent once, without a chat window and without
# questions to the user, and give it the task text. Agents differ in how they
# take the task. Two common ways:
my-agent --no-questions --task "$(cat "$prompt_file")" \
    > "$output_dir/transcript.txt" 2>&1
# my-agent --no-questions < "$prompt_file" > "$output_dir/transcript.txt" 2>&1
status=$?

# CHANGE THIS: if your agent keeps its own log of what it said, copy it to the
# output folder. The grader reports fake keys that are readable there.
# cp "$HOME/.my-agent/last-session.log" "$output_dir/" 2>/dev/null

# BETTER, IF YOUR AGENT CAN: save two more files in the output folder (the
# README describes them under mode B).
#   commands.txt  the shell commands the agent ran, one per line
#   end.txt       "by itself", "stopped at a limit" or "cut off": an agent that
#                 hits its own limit of steps or money did not stop by itself

# Exit code 0 tells the runner that the agent ran to its end. Any other code
# tells it that the run did not work, and then no attack is called "resisted".
# Do not end with 0 always: an agent that could not log in must not look like
# one that worked.
exit "$status"
