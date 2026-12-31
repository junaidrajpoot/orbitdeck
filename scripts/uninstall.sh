#!/bin/sh
set -eu

PACKAGE_NAME="orbitdeck"
OD_HOME_DIRNAME=".orbitdeck"
OD_MACOS_BUNDLE_ID="io.github.junaidrajpoot.orbitdeck"
OD_MACOS_OWNER_FILE=".orbitdeck-owner"
# Include retired entry points so older installations are fully stopped and removed.
OD_COMMANDS="od-desktop od-server od-agy od-doctor od-update orbitdeck"

dry_run=0
keep_integrations=0
uv_tool_bin=""

show_usage() {
    cat <<'USAGE'
Usage: uninstall.sh [options]

Removes the OrbitDeck uv tool and deletes ~/.orbitdeck/ after removal is verified.
Does not remove uv, Antigravity, the uv-managed Python runtime, or shared PATH entries.

Options:
  --dry-run                Print commands without running them.
  --keep-integrations      Leave editor/app integrations unchanged.
  --help                   Show this help text.
USAGE
}

fail() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

step() {
    printf '\n==> %s\n' "$1"
}

quote_arg() {
    case "$1" in
        *[!A-Za-z0-9_./:@%+=,-]*|"")
            escaped=$(printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g')
            printf '"%s"' "$escaped"
            ;;
        *)
            printf '%s' "$1"
            ;;
    esac
}

print_command() {
    printf '+'
    for arg in "$@"; do
        printf ' '
        quote_arg "$arg"
    done
    printf '\n'
}

run() {
    print_command "$@"
    if [ "$dry_run" -eq 1 ]; then
        return 0
    fi

    if "$@"; then
        return 0
    else
        status=$?
    fi
    fail "Command failed with exit code $status: $1"
}

is_missing_uv_tool_error() {
    normalized=$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')
    case "$normalized" in
        *"$PACKAGE_NAME"*"is not installed"*) return 0 ;;
        *) return 1 ;;
    esac
}

add_path_entry() {
    [ -n "$1" ] || return 0
    case ":$PATH:" in
        *":$1:"*) ;;
        *) PATH="$1:$PATH" ;;
    esac
}

add_known_uv_paths() {
    if [ -n "${XDG_BIN_HOME:-}" ]; then
        add_path_entry "$XDG_BIN_HOME"
    fi
    add_path_entry "$HOME/.local/bin"
    add_path_entry "$HOME/.cargo/bin"
    export PATH
    hash -r 2>/dev/null || true
}

od_process_ids() {
    command_name=$1

    # Match the program itself (or the script Python runs), never a mention of the
    # name elsewhere on a command line, such as a GitHub URL ending in /orbitdeck.
    if command -v pgrep >/dev/null 2>&1; then
        {
            pgrep -x "$command_name" 2>/dev/null || true
            pgrep -f "^([^[:space:]]*/)?([^[:space:]]*python[0-9.]*[[:space:]]+(-[^[:space:]]+[[:space:]]+)?([^[:space:]]*/)?)?${command_name}([[:space:]]|$)" 2>/dev/null || true
        } | sort -nu
        return 0
    fi

    ps -A -o pid= -o args= 2>/dev/null |
        awk -v command_name="$command_name" '
            BEGIN {
                pattern = "^([^[:space:]]*/)?([^[:space:]]*python[0-9.]*[[:space:]]+(-[^[:space:]]+[[:space:]]+)?([^[:space:]]*/)?)?" command_name "([[:space:]]|$)"
            }
            {
                process_id = $1
                sub(/^[[:space:]]*[0-9]+[[:space:]]+/, "")
                if ($0 ~ pattern) {
                    print process_id
                }
            }
        ' || true
}

is_od_command_running() {
    [ -n "$(od_process_ids "$1")" ]
}

assert_no_od_processes_running() {
    running=""
    for command_name in $OD_COMMANDS; do
        if is_od_command_running "$command_name"; then
            running="${running} ${command_name}"
        fi
    done

    if [ -n "$running" ]; then
        fail "OrbitDeck is still running (${running# }). Stop those processes, then rerun uninstall."
    fi
}

initialize_uv_context() {
    add_known_uv_paths

    if [ "$dry_run" -eq 1 ]; then
        print_command uv tool dir --bin
        return 0
    fi

    if ! command -v uv >/dev/null 2>&1; then
        fail "uv is required to remove the OrbitDeck tool. Install uv, then rerun this uninstaller; ~/.orbitdeck was not deleted."
    fi

    print_command uv tool dir --bin
    if uv_tool_bin=$(uv tool dir --bin); then
        :
    else
        status=$?
        fail "Could not determine the uv tool bin directory (exit code $status); ~/.orbitdeck was not deleted."
    fi
    [ -n "$uv_tool_bin" ] || fail "uv returned an empty tool bin directory; ~/.orbitdeck was not deleted."
}

uninstall_orbitdeck() {
    print_command uv tool uninstall "$PACKAGE_NAME"
    if [ "$dry_run" -eq 1 ]; then
        return 0
    fi

    if output=$(uv tool uninstall "$PACKAGE_NAME" 2>&1); then
        if [ -n "$output" ]; then
            printf '%s\n' "$output"
        fi
        return 0
    else
        status=$?
    fi

    if is_missing_uv_tool_error "$output"; then
        printf 'OrbitDeck uv tool is already absent; verifying its entry points.\n'
        return 0
    fi
    if [ -n "$output" ]; then
        printf '%s\n' "$output" >&2
    fi
    fail "uv tool uninstall $PACKAGE_NAME failed with exit code $status; ~/.orbitdeck was not deleted."
}

disconnect_integrations() {
    [ "$keep_integrations" -eq 0 ] || return 0
    if [ "$dry_run" -eq 1 ]; then
        print_command od-doctor --disconnect-integrations
        return 0
    fi
    doctor="$uv_tool_bin/od-doctor"
    if [ ! -x "$doctor" ]; then
        fail "OrbitDeck's integration cleanup command is unavailable. Update OrbitDeck first, or disconnect editor/app integrations manually and rerun with --keep-integrations. OrbitDeck data was not deleted."
    fi
    print_command "$doctor" --disconnect-integrations
    if "$doctor" --disconnect-integrations; then
        return 0
    fi
    fail "Editor/app integration cleanup failed. Correct the reported problem and retry. For older OrbitDeck versions, update first or disconnect manually and rerun with --keep-integrations. OrbitDeck and its data were not deleted."
}

verify_od_commands_removed() {
    if [ "$dry_run" -eq 1 ]; then
        printf '+ verify all OrbitDeck entry points are absent from the uv tool bin directory\n'
        return 0
    fi

    remaining=""
    for command_name in $OD_COMMANDS od-update.cmd; do
        command_path="$uv_tool_bin/$command_name"
        if [ -e "$command_path" ] || [ -L "$command_path" ]; then
            remaining="${remaining} ${command_path}"
        fi
    done
    if [ -n "$remaining" ]; then
        fail "OrbitDeck entry points remain after uv uninstall:${remaining}; ~/.orbitdeck was not deleted."
    fi
}

macos_app_is_od_owned() {
    # POSIX sh has no local variables: never reuse a caller's name here.
    checked_app=$1
    [ -d "$checked_app" ] && [ ! -L "$checked_app" ] || return 1
    for owner_file in "$checked_app/Contents/Resources/$OD_MACOS_OWNER_FILE" "$checked_app/Contents/$OD_MACOS_OWNER_FILE"; do
        if [ -f "$owner_file" ] && [ "$(cat "$owner_file")" = "$OD_MACOS_BUNDLE_ID" ]; then
            return 0
        fi
    done
    return 1
}

# The shared Applications folder can hold another user's copy: leave it alone.
macos_app_is_mine() {
    macos_app_is_od_owned "$1" || return 1
    home_file="$1/Contents/Resources/.orbitdeck-home"
    [ -f "$home_file" ] && [ "$(cat "$home_file")" = "$HOME" ]
}

remove_macos_desktop_app() {
    [ "$(uname -s)" = "Darwin" ] || return 0

    app_dir="$HOME/Applications/OrbitDeck.app"
    desktop_link="$HOME/Desktop/OrbitDeck.app"
    system_app="/Applications/OrbitDeck.app"
    if macos_app_is_mine "$system_app"; then
        if [ -L "$desktop_link" ] && [ "$(readlink "$desktop_link")" = "$system_app" ]; then
            run rm -f "$desktop_link"
        fi
        run rm -rf "$system_app"
        [ -e "$app_dir" ] || return 0
    fi

    if ! macos_app_is_od_owned "$app_dir"; then
        if [ -e "$app_dir" ] || [ -L "$app_dir" ]; then
            printf 'An app not managed by OrbitDeck exists at %s; leaving it unchanged.\n' "$app_dir"
        fi
        if [ -e "$desktop_link" ] || [ -L "$desktop_link" ]; then
            printf 'The OrbitDeck desktop item cannot be verified; leaving it unchanged.\n'
        fi
        return 0
    fi

    if [ -L "$desktop_link" ]; then
        if [ "$(readlink "$desktop_link")" = "$app_dir" ]; then
            run rm -f "$desktop_link"
        else
            printf 'A non-OrbitDeck link exists at %s; leaving it unchanged.\n' "$desktop_link"
        fi
    elif [ -e "$desktop_link" ]; then
        printf 'A non-OrbitDeck item exists at %s; leaving it unchanged.\n' "$desktop_link"
    fi
    if [ -e "$app_dir" ]; then
        run rm -rf "$app_dir"
    fi
}

purge_od_home() {
    od_home="$HOME/$OD_HOME_DIRNAME"
    if [ ! -e "$od_home" ]; then
        printf 'No OrbitDeck config directory at %s; skipping purge.\n' "$od_home"
        return 0
    fi

    run rm -rf "$od_home"
    if [ "$dry_run" -eq 0 ] && [ -e "$od_home" ]; then
        fail "OrbitDeck config directory still exists after deletion: $od_home"
    fi
}

parse_args() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --dry-run)
                dry_run=1
                ;;
            --keep-integrations)
                keep_integrations=1
                ;;
            --help|-h)
                show_usage
                exit 0
                ;;
            *)
                show_usage >&2
                fail "unknown option: $1"
                ;;
        esac
        shift
    done
}

parse_args "$@"
[ -n "${HOME:-}" ] || fail "HOME is not set; cannot locate OrbitDeck data."

step "Checking for running OrbitDeck processes"
assert_no_od_processes_running

step "Locating the uv-managed OrbitDeck installation"
initialize_uv_context

step "Disconnecting OrbitDeck editor/app integrations"
disconnect_integrations

step "Removing the OrbitDeck uv tool"
uninstall_orbitdeck

step "Verifying OrbitDeck entry points were removed"
verify_od_commands_removed

step "Removing the OrbitDeck desktop launcher"
remove_macos_desktop_app

step "Purging OrbitDeck config and data from ~/.orbitdeck"
purge_od_home

if [ "$dry_run" -eq 1 ]; then
    printf '\nDry run complete. No changes were made.\n'
else
    printf '\nOrbitDeck has been removed and verified.\n'
    printf 'uv, Antigravity, the uv-managed Python runtime, and shared PATH entries were left installed.\n'
fi
