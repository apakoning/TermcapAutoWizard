import os
from pathlib import Path
import pty
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1]/"termcap_auto_wizard.sh"


class Wizard(unittest.TestCase):
    def run_wizard(self, colors="256", truecolor=False, cancel=False):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            (path/"tput").write_text("#!/bin/sh\necho "+colors+"\n")
            (path/"fzf").write_text("#!/bin/sh\ncat >/dev/null\n"+("exit 130\n" if cancel else "printf '64;128;255\\tcolour\\n'\n"))
            for p in path.iterdir(): p.chmod(0o755)
            env={**os.environ,"PATH":d+os.pathsep+os.environ["PATH"],"TERM":"xterm","COLORTERM":"truecolor" if truecolor else ""}
            master,slave=pty.openpty()
            try:
                process=subprocess.Popen(["bash",str(SCRIPT)],stdin=slave,stderr=slave,stdout=subprocess.PIPE,env=env,text=True)
                os.write(master,b"\n")
                output,_=process.communicate(timeout=10)
                return process.returncode,output
            finally:
                os.close(master);os.close(slave)

    def test_non_truecolor_uses_compatible_presets(self):
        for colors,expected in [("256","38;5;81"),("16","1;36m"),("8","1;37m"),("-1","1;37m")]:
            code,output=self.run_wizard(colors)
            self.assertEqual(code,0)
            self.assertIn(expected,output)
            self.assertNotIn("38;2;",output)

    def test_truecolor_exports_have_valid_rgb(self):
        code,output=self.run_wizard(truecolor=True)
        self.assertEqual(code,0)
        self.assertIn("38;2;64;128;255m",output)
        self.assertNotIn("64,128,255",output)
        self.assertEqual(subprocess.run(["bash","-n"],input=output,text=True).returncode,0)

    def test_cancel_emits_no_theme(self):
        code,output=self.run_wizard(truecolor=True,cancel=True)
        self.assertNotEqual(code,0)
        self.assertNotIn("export LESS_TERMCAP",output)

    def test_help_and_invalid_option(self):
        self.assertEqual(subprocess.run(["bash",str(SCRIPT),"--help"],capture_output=True).returncode,0)
        self.assertEqual(subprocess.run(["bash",str(SCRIPT),"--invalid"],capture_output=True).returncode,2)
