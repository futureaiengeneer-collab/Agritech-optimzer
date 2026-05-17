import os
import subprocess
import sys

if __name__ == "__main__":
    root = os.path.dirname(os.path.abspath(__file__))
    entry = os.getenv("AGRI_STREAMLIT_ENTRY", "streamlit_app/main.py").replace("\\", "/")
    if entry.startswith("app/"):
        os.chdir(root)
        run_target = entry
    else:
        os.chdir(os.path.join(root, "streamlit_app"))
        run_target = "main.py" if entry.endswith("main.py") else os.path.basename(entry)

    subprocess.run([sys.executable, "-m", "streamlit", "run", run_target, "--server.port=8501"])
