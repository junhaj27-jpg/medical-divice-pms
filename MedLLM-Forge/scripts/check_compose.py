"""Offline structural check, explicitly not a Docker/Compose engine validation."""

from pathlib import Path
import json
import shutil
import yaml


def check():
    doc = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))
    services = doc["services"]
    for name, service in services.items():
        dependencies = service.get("depends_on", [])
        if not set(dependencies) <= set(services):
            raise ValueError("Undefined dependency: " + name)
        for port in service.get("ports", []):
            if not str(port).startswith("127.0.0.1:"):
                raise ValueError("Nonlocal publication: " + name)
        if "build" in service:
            build = service["build"]
            context = Path(build["context"])
            dockerfile = build.get("dockerfile", "Dockerfile")
            if not (context / dockerfile).is_file():
                raise ValueError("Missing Dockerfile: " + name)
    return {
        "status": "VERIFIED",
        "mode": "offline_structure_only",
        "services": sorted(services),
        "docker_engine_config_validation": "BLOCKED"
        if not shutil.which("docker")
        else "not_run_by_this_script",
        "limitations": "Does not validate Docker build, image availability, NVIDIA runtime or Compose interpolation",
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
