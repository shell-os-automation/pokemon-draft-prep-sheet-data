import subprocess

SHOWDOWN_REPO = "https://github.com/smogon/pokemon-showdown.git"

subprocess.run(["git", "clone", SHOWDOWN_REPO], check=True)

