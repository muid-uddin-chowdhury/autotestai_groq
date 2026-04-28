# AutoTestAI – Groq Edition

LLM-Powered Software Testing Tool | Powered by Groq (Free)

---

## Quick Start (3 steps)

### Step 1 – Get a FREE Groq API key
1. Go to **console.groq.com**
2. Sign in with Google or GitHub
3. Click **API Keys** → **Create API Key**
4. Copy the key

### Step 2 – Install and configure
```powershell
pip install groq pytest pytest-cov
$env:GROQ_API_KEY = "your-key-here"
python test_groq.py
```

### Step 3 – Run AutoTestAI
```powershell
python src/main.py ./sample_project --no-block --no-path --no-mutation --verbose
```

---

## All Commands

```powershell
# Set API key permanently (only needed once)
[System.Environment]::SetEnvironmentVariable("GROQ_API_KEY", "your-key-here", "User")

# Reopen PowerShell, then:
cd C:\Users\Muid\Documents\AutoTestAI

# Install dependencies
pip install groq pytest pytest-cov

# Test connection
python test_groq.py

# Generate tests (fast mode - required generators only)
python src/main.py ./sample_project --no-block --no-path --no-mutation --verbose

# Generate tests (full mode - all generators including bonus)
python src/main.py ./sample_project --verbose

# Run generated tests
pytest sample_project/autotestai_output/tests/ -v
```

---

## Project Structure

```
AutoTestAI/
├── src/
│   ├── main.py                  <- Entry point, run this
│   ├── llm_client.py            <- Groq API wrapper
│   ├── parser.py                <- Parse Python project with AST
│   ├── spec_reader.py           <- Load Context.json or README.md
│   ├── spec_associator.py       <- Match functions to specs (LLM)
│   ├── whitebox_generator.py    <- Statement/Condition/Block/Path tests
│   ├── blackbox_generator.py    <- BVA/ECP/Mutation tests
│   ├── test_writer.py           <- Write pytest files
│   └── automation_generator.py  <- GitHub Actions / Shell / Docker
├── sample_project/
│   ├── math_utils.py            <- Sample project to test
│   └── Context.json             <- Specification file
├── test_groq.py                 <- Test Groq connection
└── requirements.txt
```

---

## Options

| Option | Description |
|---|---|
| `--no-block` | Skip block/branch coverage (saves ~30% of API calls) |
| `--no-path` | Skip path coverage (saves ~30% of API calls) |
| `--no-mutation` | Skip mutation testing (saves ~30% of API calls) |
| `--verbose` | Show detailed progress |
| `--spec <file>` | Manually specify spec file path |
| `--out <dir>` | Manually specify output directory |

---

## Groq Free Tier Limits

- **14,400 requests per day** (very generous)
- **30 requests per minute**
- No credit card needed
- Resets every 24 hours
