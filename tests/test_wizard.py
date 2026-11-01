import os
from pathlib import Path
import pty
import re
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'termcap_auto_wizard.sh'
BASH = '/bin/bash'


def function_call(code, *args, env=None):
    return subprocess.run([BASH, '-c', 'source "$1"; shift; ' + code,
                           'test', str(SCRIPT), *args], capture_output=True,
                          text=True, env=env, timeout=10)


class Wizard(unittest.TestCase):
    def run_wizard(self, colors='256', truecolor=False, cancel=False,
                   selection='64;128;255\tcolour\n', partial_failure=False):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / 'tput').write_text('#!/bin/sh\nprintf "%s\\n" ' + repr(colors) + '\n')
            (path / 'selection').write_text(selection)
            (path / 'fzf').write_text(
                '#!/bin/sh\ncat >/dev/null\n' +
                ('exit 130\n' if cancel else 'cat "$SELECTION_FILE"\n') +
                ('exit 2\n' if partial_failure else ''))
            for name in ['tput', 'fzf']:
                (path / name).chmod(0o755)
            env = {**os.environ, 'PATH': directory + os.pathsep + os.environ['PATH'],
                   'TERM': 'xterm', 'COLORTERM': 'truecolor' if truecolor else '',
                   'SELECTION_FILE': str(path / 'selection')}
            master, slave = pty.openpty()
            try:
                process = subprocess.Popen([BASH, str(SCRIPT)], stdin=slave,
                                           stderr=slave, stdout=subprocess.PIPE,
                                           env=env, text=True)
                os.write(master, b'\n')
                output, _ = process.communicate(timeout=10)
                return process.returncode, output
            finally:
                os.close(master)
                os.close(slave)

    def test_non_truecolor_uses_compatible_presets(self):
        for colors, expected in [('256', '38;5;81'), ('16', '1;36m'),
                                 ('8', '1;37m'), ('-1', '1;37m'),
                                 ('nonsense', '1;37m')]:
            with self.subTest(colors=colors):
                code, output = self.run_wizard(colors)
                self.assertEqual(code, 0)
                self.assertIn(expected, output)
                self.assertNotIn('38;2;', output)
                self.assertEqual(len(output.splitlines()), 7)

    def test_truecolor_output_is_valid_shell_and_evaluates_to_escapes(self):
        code, output = self.run_wizard(truecolor=True)
        self.assertEqual(code, 0)
        self.assertEqual(len(output.splitlines()), 7)
        self.assertNotIn('\x1b', output)  # Textual shell escapes, not active terminal codes.
        self.assertIn('38;2;64;128;255m', output)
        checked = subprocess.run([BASH, '-n'], input=output, text=True)
        self.assertEqual(checked.returncode, 0)
        evaluated = subprocess.run([BASH], input=output.encode() +
                                   b'printf "%s" "$LESS_TERMCAP_md"\n', capture_output=True)
        self.assertEqual(evaluated.stdout, b'\x1b[1;38;2;64;128;255m')

    def test_cancel_emits_no_theme(self):
        code, output = self.run_wizard(truecolor=True, cancel=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(output, '')

    def test_partial_output_from_failed_picker_is_not_used(self):
        code, output = self.run_wizard(truecolor=True, partial_failure=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(output, '')

    def test_invalid_picker_output_emits_no_theme(self):
        for value in ['', '999;0;0\tbad\n', '0;0\tbad\n',
                      '0;0;0\tfirst\n255;255;255\tsecond\n', '$(touch example)\n']:
            with self.subTest(value=value):
                code, output = self.run_wizard(truecolor=True, selection=value)
                self.assertNotEqual(code, 0)
                self.assertEqual(output, '')

    def test_all_palette_labels_match_swatches(self):
        result = function_call('generate_rgb_list')
        self.assertEqual(result.returncode, 0)
        rows = result.stdout.splitlines()
        self.assertEqual(len(rows), 125)
        labels = set()
        for row in rows:
            match = re.fullmatch(r'(\d+;\d+;\d+)\t\x1b\[48;2;(\d+;\d+;\d+)m   \x1b\[0m', row)
            self.assertIsNotNone(match)
            self.assertEqual(match[1], match[2])
            labels.add(match[1])
        self.assertEqual(len(labels), 125)

    def test_rgb_range_and_shape(self):
        for rgb, expected in [('0;0;0', 0), ('255;255;255', 0), ('008;064;128', 0),
                              ('256;0;0', 1), ('0;999;0', 1), ('0;0;256', 1),
                              ('1;2', 1), ('-1;0;0', 1), ('1;2;3;4', 1), ('', 1)]:
            with self.subTest(rgb=rgb):
                self.assertEqual(function_call('valid_rgb "$1"', rgb).returncode, expected)

    def test_tput_is_queried_once(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            tput = path / 'tput'
            tput.write_text('#!/bin/sh\nprintf x >> "$CALL_LOG"\nprintf "256\\n"\n')
            tput.chmod(0o755)
            env = {**os.environ, 'COLORTERM': '', 'PATH': directory,
                   'CALL_LOG': str(path / 'calls')}
            result = function_call('detect_color_mode', env=env)
            self.assertEqual(result.stdout, '256color\n')
            self.assertEqual((path / 'calls').read_text(), 'x')

    def test_truecolor_hint_is_case_insensitive(self):
        result = function_call('detect_color_mode', env={**os.environ, 'COLORTERM': 'TrueColor'})
        self.assertEqual(result.stdout, 'truecolor\n')

    def test_export_format_is_independent_of_xpg_echo(self):
        result = function_call('shopt -s xpg_echo; print_theme 256color')
        self.assertEqual(result.returncode, 0)
        self.assertNotIn('\x1b', result.stdout)
        self.assertIn("$'\\e[", result.stdout)

    def test_noninteractive_truecolor_fails_without_exports(self):
        result = subprocess.run([BASH, str(SCRIPT)], capture_output=True,
                                env={**os.environ, 'COLORTERM': 'truecolor'})
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b'')

    def test_help_version_presets_and_invalid_arguments(self):
        for option in ['--help', '--version', '--preset', '--presets']:
            self.assertEqual(subprocess.run([BASH, str(SCRIPT), option], capture_output=True).returncode, 0)
        for args in [['--invalid'], ['--preset', 'extra'], ['--help', '--version']]:
            self.assertEqual(subprocess.run([BASH, str(SCRIPT), *args], capture_output=True).returncode, 2)
