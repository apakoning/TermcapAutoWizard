# Termcap Auto Wizard

[![Checks](https://github.com/apakoning/TermcapAutoWizard/actions/workflows/checks.yml/badge.svg)](https://github.com/apakoning/TermcapAutoWizard/actions/workflows/checks.yml)

A Bash tool that makes Linux manual pages easier to read by adding colour to headings and highlighted text. It detects your terminal's colour capabilities and helps you choose a compatible theme, including custom colours on supported terminals.

## Quick start

```bash
git clone https://github.com/apakoning/TermcapAutoWizard.git
cd TermcapAutoWizard
bash termcap_auto_wizard.sh
```

Requires Bash 4+ and `tput` (ncurses). The interactive true-colour picker also needs `fzf`; install it through your distribution's configured repositories. Non-true-colour terminals use presets without requiring `fzf`.

## Commands

```bash
bash termcap_auto_wizard.sh --help
bash termcap_auto_wizard.sh --version
bash termcap_auto_wizard.sh --preset
```

`--preset` prints all four labelled themes: true colour, 256 colour, 16 colour and an 8-colour fallback. Copy only the export lines from the theme you want.

With no option, the wizard uses `COLORTERM` and `tput colors` to select a mode. Unrecognised capabilities fall back to the 8-colour theme. On a Linux virtual console, an ANSI preset is generally the appropriate choice.

## Apply a theme

Review the generated lines and paste them into `~/.bashrc`, then reload:

```bash
source ~/.bashrc
man ls
```

An illustrative generated bold setting is:

```bash
export LESS_TERMCAP_md=$'\e[1;38;2;64;192;255m'
```

The wizard prints settings; it does not modify your shell configuration. Colours depend on your terminal palette, pager and manual-page rendering. These variables apply to `less`-based manual viewing; other pagers may ignore them.

## Checks

```bash
bash -n termcap_auto_wizard.sh
python3 -m unittest discover -s tests -v
```

Regression checks use a pseudo-terminal and a controlled picker to cover all 125 palette colours, label/swatch agreement, colour-mode fallback, RGB ranges, cancellation and picker failures, shell-safe output, and argument validation. They do not modify a real shell profile.

## Script structure

- An ordered key array controls the five prompts; an associative array holds their labels.
- A single step array generates the RGB cube using Bash built-in `printf`.
- Shared export and reset functions format both presets and custom themes.
- Presets are selected directly, without parsing printed text through `awk`.
- No export lines are emitted until every custom selection succeeds.

Redirect stdout to save a generated theme while keeping the terminal attached for prompts:

```bash
bash termcap_auto_wizard.sh > my-man-colors.sh
```

Review that file before sourcing it or copying it into your shell configuration. A cancelled run leaves no theme in the output file.

## License

[MIT](LICENSE). Maintained by [Alain A.P. Koningverdraag](https://github.com/apakoning).
