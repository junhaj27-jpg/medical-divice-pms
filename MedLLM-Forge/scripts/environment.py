import json
import platform
import shutil
import subprocess

result = {"os": platform.platform(), "python": platform.python_version()}
for name in ["docker", "nvidia-smi", "wsl", "node", "npm"]:
    path = shutil.which(name)
    result[name] = {"path": path, "status": "available" if path else "BLOCKED"}
    if path and name == "nvidia-smi":
        result[name]["output"] = subprocess.run([path], capture_output=True, text=True).stdout
print(json.dumps(result, indent=2, ensure_ascii=False))
