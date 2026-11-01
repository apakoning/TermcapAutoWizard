#!/usr/bin/env bash
# Generate LESS_TERMCAP settings; never modify the user's shell profile.
set -uo pipefail
VERSION="0.3.0"

show_help() {
  cat <<'HELP'
Termcap Auto Wizard

Usage: ./termcap_auto_wizard.sh [option]

Options:
  -h, --help       Show this help message
  -v, --version    Show version information
  --preset         Print all recommended presets and exit
  --presets        Alias for --preset

With no option, detect terminal colour support and print a compatible theme.
True-colour terminals use an interactive RGB picker (fzf required).
Requires Bash 4+ and tput (ncurses) for automatic detection.

Review the export lines, paste them into ~/.bashrc, then run:
  source ~/.bashrc

Prompts go to stderr; generated export lines go to stdout.
HELP
}

need_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    printf 'Error: required command not found: %s\n' "$1" >&2
    return 1
  fi
}

detect_color_mode() {
  local hint="${COLORTERM:-}" count
  case "${hint,,}" in
    *truecolor*|*24bit*) printf 'truecolor\n'; return 0 ;;
  esac
  # Query once; missing, failed or malformed terminfo falls back safely.
  if ! count="$(tput colors 2>/dev/null)" || [[ ! "$count" =~ ^[0-9]{1,8}$ ]]; then
    printf 'unknown\n'
  elif (( 10#$count >= 256 )); then
    printf '256color\n'
  elif (( 10#$count >= 16 )); then
    printf '16color\n'
  elif (( 10#$count >= 8 )); then
    printf '8color\n'
  else
    printf 'unknown\n'
  fi
}

generate_rgb_list() {
  local steps=(0 64 128 192 255)
  local r g b
  for r in "${steps[@]}"; do
    for g in "${steps[@]}"; do
      for b in "${steps[@]}"; do
        printf '%d;%d;%d\t\e[48;2;%d;%d;%dm   \e[0m\n' \
          "$r" "$g" "$b" "$r" "$g" "$b"
      done
    done
  done
}

valid_rgb() {
  [[ "$1" =~ ^([0-9]{1,3})\;([0-9]{1,3})\;([0-9]{1,3})$ ]] || return 1
  (( 10#${BASH_REMATCH[1]} <= 255 &&
     10#${BASH_REMATCH[2]} <= 255 &&
     10#${BASH_REMATCH[3]} <= 255 ))
}

pick_color() {
  local label="$1" selection rgb
  printf '\n=== Select color for %s ===\n' "$label" >&2
  if ! selection="$(generate_rgb_list | fzf --ansi --no-multi --prompt="$label: ")"; then
    printf 'Color selection cancelled or failed.\n' >&2
    return 1
  fi
  # Strip the swatch without launching cut; reject empty or multiline output.
  if [[ "$selection" == *$'\n'* ]]; then
    printf 'Invalid multiline color selection.\n' >&2
    return 1
  fi
  rgb="${selection%%$'\t'*}"
  if ! valid_rgb "$rgb"; then
    printf 'Invalid RGB selection.\n' >&2
    return 1
  fi
  printf '%s\n' "$rgb"
}

print_export() {
  # Escape the backslash for printf so the shell code contains literal \e.
  printf "export LESS_TERMCAP_%s=\$'\\\\e[%sm'\n" "$1" "$2"
}

print_resets() {
  local key
  for key in me se ue; do print_export "$key" 0; done
}

print_theme() {
  local mode="$1" key
  local -A codes
  case "$mode" in
    truecolor) codes=([mb]='1;38;2;255;64;64' [md]='1;38;2;102;255;255'
      [us]='1;38;2;128;255;128' [so]='1;48;2;0;0;128;38;2;255;255;0') ;;
    256color) codes=([mb]='1;38;5;196' [md]='1;38;5;81'
      [us]='1;38;5;112' [so]='1;48;5;18;38;5;226') ;;
    16color) codes=([mb]='1;31' [md]='1;36' [us]='1;32' [so]='1;44;33') ;;
    8color|unknown) codes=([mb]='1;31' [md]='1;37' [us]='1;32' [so]='7') ;;
    *) printf 'Unknown theme: %s\n' "$mode" >&2; return 1 ;;
  esac
  for key in mb md us so; do print_export "$key" "${codes[$key]}"; done
  print_resets
}

print_presets() {
  local mode
  local -A headings=(
    [truecolor]='24-bit true color' [256color]='256-color terminal'
    [16color]='16-color terminal' [8color]='8-color fallback'
  )
  printf 'Suggested readable LESS_TERMCAP themes\n'
  for mode in truecolor 256color 16color 8color; do
    printf '\n%s:\n' "${headings[$mode]}"
    print_theme "$mode" || return 1
  done
}

run_wizard() {
  local mode key
  local -A colors prompts=(
    [mb]='LESS_TERMCAP_mb blinking' [md]='LESS_TERMCAP_md bold'
    [us]='LESS_TERMCAP_us underline' [so_fg]='LESS_TERMCAP_so foreground'
    [so_bg]='LESS_TERMCAP_so background'
  )
  local target_keys=(mb md us so_fg so_bg)
  need_command tput || return 1
  mode="$(detect_color_mode)"
  printf 'Detected terminal color mode: %s\n' "$mode" >&2
  if [[ "$mode" != truecolor ]]; then
    printf 'Using a compatible preset; the RGB picker requires true color.\n' >&2
    print_theme "$mode"
    return "$?"
  fi
  [[ -t 0 && -t 2 ]] || { printf 'Interactive mode requires a terminal.\n' >&2; return 1; }
  need_command fzf || return 1
  printf '\nLESS_TERMCAP RGB Color Picker\nSelect colors for each man-page text style.\n' >&2
  printf 'Press Enter to start.' >&2
  read -r || return 1
  for key in "${target_keys[@]}"; do
    colors[$key]="$(pick_color "${prompts[$key]}")" || return 1
  done
  # Emit nothing until every selection succeeds, avoiding partial themes.
  printf '\nYour custom LESS_TERMCAP theme\n' >&2
  for key in mb md us; do
    print_export "$key" "1;38;2;${colors[$key]}"
  done
  print_export so "1;48;2;${colors[so_bg]};38;2;${colors[so_fg]}"
  print_resets
  printf 'Review the exports before adding them to ~/.bashrc, then run: source ~/.bashrc\n' >&2
}

main() {
  if (( $# > 1 )); then
    printf 'Expected at most one option. Run --help for usage.\n' >&2
    return 2
  fi
  case "${1:-}" in
    -h|--help) show_help ;;
    -v|--version) printf 'Termcap Auto Wizard %s\n' "$VERSION" ;;
    --preset|--presets) print_presets ;;
    '') run_wizard ;;
    *) printf 'Unknown option: %s\nRun --help for usage.\n' "$1" >&2; return 2 ;;
  esac
}

# Allow tests to load functions without starting an interactive wizard.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then main "$@"; fi
