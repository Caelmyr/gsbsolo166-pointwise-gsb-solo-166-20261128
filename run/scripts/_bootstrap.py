"""Isolated-mode launcher: add the provisioned site-packages explicitly."""
import sys

sys.path.insert(0, "/opt/pointwise-env/site-packages")
sys.path.insert(0, "/workspace")

if __name__ == "__main__":
    script = sys.argv[1]
    sys.argv = sys.argv[1:]
    with open(script, "rb") as handle:
        code = compile(handle.read(), script, "exec")
    sys.path.insert(0, "/workspace/run/scripts")
    exec(code, {"__name__": "__main__", "__file__": script})
