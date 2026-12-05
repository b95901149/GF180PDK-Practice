# Run a project script that does `import klayout.db` inside KLayout's own Python (WSL has no pip
# klayout wheel for Python 3.14). KLayout's built-in module `pya` is the same API.
#   klayout -b -r tools/klayout_run.py -rd script=lvs_lite.py -rd args="lay/rx5g_top.gds"
# The script runs with the working copy as current directory and on sys.path.
import os
import runpy
import sys
import types

import pya

work = os.environ.get("RX5G_WORK", "/root/rx5g_work") + "/projects/rx5g_student"
pkg = types.ModuleType("klayout")
pkg.db = pya
sys.modules["klayout"] = pkg
sys.modules["klayout.db"] = pya
os.chdir(work)
sys.path.insert(0, work)
sys.argv = [script] + (args.split() if "args" in globals() and args else [])
runpy.run_path(os.path.join(work, script), run_name="__main__")
