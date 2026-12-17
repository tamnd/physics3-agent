"""Refresh the generated blocks of the plan files.
A block is the text between '<!-- gen:CMD -->' and '<!-- /gen -->'; it is replaced by the output of
'python3 tools/catalogue.py CMD'. Run: python3 tools/regen.py  (or: python3 tools/regen.py --check)
volumes.md is written whole by 'catalogue.py volumes'."""
import glob, os, re, subprocess, sys
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
cat = os.path.join(root, "tools", "catalogue.py")
run = lambda cmd: subprocess.run([sys.executable, cat] + cmd.split(), capture_output=True, text=True, check=True).stdout
check = "--check" in sys.argv; bad = []
files = {os.path.join(root, "volumes.md"): run("volumes")}
for f in sorted(glob.glob(os.path.join(root, "*.md"))):
    s = open(f).read()
    t = re.sub(r"(<!-- gen:([\w -]+) -->\n)(.*?)(<!-- /gen -->)", lambda m: m.group(1) + run(m.group(2)) + m.group(4), s, flags=re.S)
    if t != s: files[f] = t
for f, t in files.items():
    if open(f).read() != t:
        bad.append(os.path.basename(f))
        if not check: open(f, "w").write(t)
print(("stale: " if check else "updated: ") + (", ".join(bad) or "none"))
sys.exit(1 if check and bad else 0)
