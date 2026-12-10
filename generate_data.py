import subprocess
import shutil

SHOWDOWN_REPO = "https://github.com/smogon/pokemon-showdown.git"

subprocess.run(["git", "clone", SHOWDOWN_REPO], check=True)

shutil.copy("pokemon-showdown/data/pokedex.ts", "data/pokedex.ts")
