from setuptools import setup, find_namespace_packages

setup(
    name="medllm-forge",
    version="4.0.0",
    packages=find_namespace_packages(
        include=["backend*", "llm*", "agents*", "rag*", "scheduler*", "kernels*", "multimodal*", "benchmark*"]
    ),
    entry_points={"console_scripts": ["medllm=llm.cli:app"]},
    python_requires=">=3.11",
    install_requires=["typer==0.15.3", "click==8.1.8", "httpx==0.28.1", "pydantic==2.11.4"],
)
