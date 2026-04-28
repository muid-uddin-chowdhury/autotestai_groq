"""
automation_generator.py - Generate CI/CD automation files.
All files written with encoding="utf-8". No emojis (Windows-safe).
"""

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class AutomationConfig:
    project_name: str = "my_project"
    python_version: str = "3.11"
    test_dir: str = "tests"
    requirements_file: str = "requirements.txt"
    run_on_push_branches: List[str] = field(default_factory=lambda: ["main", "master", "develop"])
    run_on_pr_branches: List[str] = field(default_factory=lambda: ["main", "master"])
    os_matrix: List[str] = field(default_factory=lambda: ["ubuntu-latest"])
    enable_coverage: bool = True
    coverage_threshold: int = 70
    lint: bool = True


def gen_github_actions_yaml(cfg: AutomationConfig) -> str:
    push_branches = "\n".join(f'        - "{b}"' for b in cfg.run_on_push_branches)
    pr_branches   = "\n".join(f'        - "{b}"' for b in cfg.run_on_pr_branches)

    lint_step = ""
    if cfg.lint:
        lint_step = """
          - name: Lint with flake8
            run: |
              pip install flake8
              flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
              flake8 . --count --exit-zero --max-line-length=127 --statistics
"""

    test_step = f"""
          - name: Run tests with coverage
            run: |
              pytest {cfg.test_dir}/ --tb=short -v --cov=. --cov-report=term-missing --cov-fail-under={cfg.coverage_threshold}
""" if cfg.enable_coverage else f"""
          - name: Run tests
            run: pytest {cfg.test_dir}/ --tb=short -v
"""

    return f"""# AutoTestAI - Generated GitHub Actions Workflow
# Project: {cfg.project_name}

name: AutoTestAI CI - {cfg.project_name}

on:
  push:
    branches:
{push_branches}
  pull_request:
    branches:
{pr_branches}
  workflow_dispatch:

jobs:
  test:
    name: Test on ${{{{ matrix.os }}}} / Python ${{{{ matrix.python-version }}}}
    runs-on: ${{{{ matrix.os }}}}

    strategy:
      fail-fast: false
      matrix:
        os: {cfg.os_matrix}
        python-version: ["{cfg.python_version}"]

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python ${{{{ matrix.python-version }}}}
        uses: actions/setup-python@v5
        with:
          python-version: ${{{{ matrix.python-version }}}}
          cache: pip

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          if [ -f {cfg.requirements_file} ]; then pip install -r {cfg.requirements_file}; fi
          pip install pytest pytest-cov groq
{lint_step}{test_step}
      - name: Upload test results
        uses: actions/upload-artifact@v4
        if: always()
        with:
          name: test-results
          path: {cfg.test_dir}/
"""


def gen_shell_runner(cfg: AutomationConfig) -> str:
    """Generate shell script - no emojis, Windows-safe encoding."""
    coverage_flag = (
        f"--cov=. --cov-report=term-missing --cov-fail-under={cfg.coverage_threshold}"
        if cfg.enable_coverage else ""
    )
    lines = [
        "#!/usr/bin/env bash",
        f"# AutoTestAI - Local Test Runner | Project: {cfg.project_name}",
        "set -euo pipefail",
        "",
        f'echo "AutoTestAI - Running tests for {cfg.project_name}"',
        'echo "============================================"',
        "",
        'echo "Installing dependencies..."',
        "python -m pip install --upgrade pip -q",
        f"if [ -f {cfg.requirements_file} ]; then pip install -r {cfg.requirements_file} -q; fi",
        "pip install pytest pytest-cov groq -q",
        "",
        'echo "Running test suite..."',
        f"pytest {cfg.test_dir}/ --tb=short -v {coverage_flag}",
        "",
        'echo "All tests completed."',
    ]
    return "\n".join(lines) + "\n"


def gen_dockerfile(cfg: AutomationConfig) -> str:
    return f"""# AutoTestAI - Test Runner Dockerfile
# Project: {cfg.project_name}

FROM python:{cfg.python_version}-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends gcc && rm -rf /var/lib/apt/lists/*

COPY {cfg.requirements_file}* ./
RUN pip install --no-cache-dir --upgrade pip && \\
    if [ -f {cfg.requirements_file} ]; then pip install --no-cache-dir -r {cfg.requirements_file}; fi && \\
    pip install --no-cache-dir pytest pytest-cov groq

COPY . .

CMD ["pytest", "{cfg.test_dir}/", "--tb=short", "-v", "--cov=.", "--cov-report=term-missing"]
"""


def gen_automation_file(output_dir: str,
                        cfg: Optional[AutomationConfig] = None) -> Dict[str, str]:
    """Generate all automation files with utf-8 encoding on every write."""
    if cfg is None:
        cfg = AutomationConfig(project_name=os.path.basename(output_dir))

    written = {}

    # 1. GitHub Actions YAML
    gha_dir = os.path.join(output_dir, ".github", "workflows")
    os.makedirs(gha_dir, exist_ok=True)
    gha_path = os.path.join(gha_dir, "autotestai.yml")
    with open(gha_path, "w", encoding="utf-8") as fh:
        fh.write(gen_github_actions_yaml(cfg))
    written[".github/workflows/autotestai.yml"] = gha_path
    print(f"  [automation] Wrote .github/workflows/autotestai.yml")

    # 2. Shell runner
    sh_path = os.path.join(output_dir, "run_tests.sh")
    with open(sh_path, "w", encoding="utf-8") as fh:
        fh.write(gen_shell_runner(cfg))
    try:
        os.chmod(sh_path, 0o755)
    except Exception:
        pass
    written["run_tests.sh"] = sh_path
    print(f"  [automation] Wrote run_tests.sh")

    # 3. Dockerfile
    docker_path = os.path.join(output_dir, "Dockerfile.test")
    with open(docker_path, "w", encoding="utf-8") as fh:
        fh.write(gen_dockerfile(cfg))
    written["Dockerfile.test"] = docker_path
    print(f"  [automation] Wrote Dockerfile.test")

    return written
