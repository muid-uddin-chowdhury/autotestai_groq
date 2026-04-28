"""
main.py - AutoTestAI CLI Entry Point (Groq Edition)

Usage:
  python src/main.py <project_path> [options]

Options:
  --spec <path>            Path to spec file (Context.json or README.md)
  --out  <path>            Output directory
  --no-block               Skip block coverage (bonus)
  --no-path                Skip path coverage (bonus)
  --no-mutation            Skip mutation testing (bonus)
  --verbose                Print detailed progress
  --python-version <ver>   Python version for CI files (default: 3.11)
  --coverage-threshold <n> Minimum coverage % for CI (default: 70)
"""

import argparse
import os
import sys
import time

_SRC = os.path.dirname(os.path.abspath(__file__))
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import parser as project_parser
import spec_reader
import spec_associator
import whitebox_generator
import blackbox_generator
import test_writer
import automation_generator


BANNER = """
 ___        _       _____         _      _    ___
/ _ \\ _   _| |_ __|_   _|__  ___| |_   / \\  |_ _|
| | | | | | | __/ _ \\| |/ _ \\/ __| __| / _ \\  | |
| |_| | |_| | || (_) | |  __/\\__ \\ |_ / ___ \\ | |
\\___/ \\__,_|\\__\\___/|_|\\___||___/\\__/_/   \\_\\___|

LLM-Powered Software Testing Tool
Powered by Groq (Free - 14,400 requests/day)
"""


def build_parser():
    p = argparse.ArgumentParser(
        prog="autotestai",
        description="AutoTestAI - Generate test suites using Groq LLM (free)",
    )
    p.add_argument("project_path", help="Path to the Python project to test")
    p.add_argument("--spec", "-s", default=None,
                   help="Spec file (Context.json or README.md)")
    p.add_argument("--out", "-o", default=None,
                   help="Output directory (default: <project>/autotestai_output)")
    p.add_argument("--no-block",    action="store_true", help="Skip block coverage")
    p.add_argument("--no-path",     action="store_true", help="Skip path coverage")
    p.add_argument("--no-mutation", action="store_true", help="Skip mutation testing")
    p.add_argument("--verbose", "-v", action="store_true", help="Detailed output")
    p.add_argument("--python-version", default="3.11")
    p.add_argument("--coverage-threshold", type=int, default=70)
    return p


def run_pipeline(args) -> int:
    print(BANNER)
    t_start = time.time()

    project_path = os.path.abspath(args.project_path)
    if not os.path.isdir(project_path):
        print(f"ERROR: Project path not found: {project_path}")
        return 1

    output_dir = args.out or os.path.join(project_path, "autotestai_output")
    os.makedirs(output_dir, exist_ok=True)

    # ── Step 1: Parse project ─────────────────────────────────────────────────
    print("-" * 60)
    print("STEP 1  Parse Python project")
    print("-" * 60)
    functions = project_parser.parse_project(project_path)
    print(f"  OK Found {len(functions)} function(s)\n")
    if not functions:
        print("  WARNING: No functions found. Check the project path.")
        return 1
    if args.verbose:
        for fn in functions:
            print(f"    - {fn.qualified_name}  (line {fn.lineno})")
        print()

    # ── Step 2: Load spec ─────────────────────────────────────────────────────
    print("-" * 60)
    print("STEP 2  Load specification")
    print("-" * 60)
    spec_path = args.spec or spec_reader.find_spec_file(project_path)
    if spec_path:
        spec = spec_reader.load_spec(spec_path)
        print(f"  OK Loaded spec: {spec_path}")
        print(f"     Project  : {spec.project_name}")
        print(f"     Functions: {len(spec.functions)}\n")
    else:
        print("  WARNING: No spec file found - inferring from source code\n")
        spec = spec_reader.Spec(project_name=os.path.basename(project_path))

    # ── Step 3: Associate functions with specs ────────────────────────────────
    print("-" * 60)
    print("STEP 3  Associate functions with specifications (LLM)")
    print("-" * 60)
    associated = spec_associator.associate_specs(
        functions, spec, infer_missing=True, verbose=args.verbose
    )
    matched = sum(1 for a in associated if a.spec_confidence > 0.5)
    print(f"  OK {matched}/{len(associated)} functions matched\n")

    # ── Step 4: Whitebox tests ────────────────────────────────────────────────
    print("-" * 60)
    print("STEP 4  Generate Whitebox Tests (LLM)")
    print(f"        Statement:YES  Condition:YES  "
          f"Block:{'YES' if not args.no_block else 'NO'}  "
          f"Path:{'YES' if not args.no_path else 'NO'}")
    print("-" * 60)
    wb_tests = whitebox_generator.generate_whitebox_tests(
        associated,
        include_block=not args.no_block,
        include_path=not args.no_path,
        verbose=args.verbose,
    )
    print(f"  OK Generated {len(wb_tests)} whitebox test(s)\n")

    # ── Step 5: Blackbox tests ────────────────────────────────────────────────
    print("-" * 60)
    print("STEP 5  Generate Blackbox Tests (LLM)")
    print(f"        BVA:YES  ECP:YES  Mutation:{'YES' if not args.no_mutation else 'NO'}")
    print("-" * 60)
    bb_tests = blackbox_generator.generate_blackbox_tests(
        associated,
        include_mutation=not args.no_mutation,
        verbose=args.verbose,
    )
    print(f"  OK Generated {len(bb_tests)} blackbox test(s)\n")

    all_tests = wb_tests + bb_tests
    print(f"  Total: {len(all_tests)} test cases\n")

    # ── Step 6: Write test files ──────────────────────────────────────────────
    print("-" * 60)
    print("STEP 6  Write test files")
    print("-" * 60)
    written = test_writer.write_test_folder(all_tests, output_dir, project_path)
    py_files = len([f for f in written if f.endswith(".py")])
    print(f"  OK Wrote {len(written)} file(s)\n")

    # ── Step 7: Automation files ──────────────────────────────────────────────
    print("-" * 60)
    print("STEP 7  Generate automation files")
    print("-" * 60)
    cfg = automation_generator.AutomationConfig(
        project_name=spec.project_name or os.path.basename(project_path),
        python_version=args.python_version,
        test_dir=os.path.join(output_dir, "tests"),
        coverage_threshold=args.coverage_threshold,
    )
    automation_generator.gen_automation_file(output_dir, cfg)

    # ── Summary ───────────────────────────────────────────────────────────────
    elapsed = time.time() - t_start
    print()
    print("=" * 60)
    print(f"  AutoTestAI complete in {elapsed:.1f}s")
    print(f"  Output : {output_dir}")
    print(f"  Tests  : {len(all_tests)} cases in {py_files} files")
    print("=" * 60)
    print()
    print("Next steps:")
    print(f"  1. Review : {output_dir}\\tests\\")
    print(f"  2. Run    : pytest {output_dir}\\tests\\ -v")
    print(f"  3. Push to GitHub - CI runs via .github/workflows/autotestai.yml")
    print()
    return 0


def main():
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(run_pipeline(args))


if __name__ == "__main__":
    main()
