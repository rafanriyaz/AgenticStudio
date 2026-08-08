import subprocess
import os
import time
import uuid
import shutil
from groq import Groq, RateLimitError
from dotenv import load_dotenv

# ==========================================
# 1. Configuration & Client Setup
# ==========================================
load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
if not API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is not set. Create a .env file in the project root "
        "with GROQ_API_KEY=your_key_here (see .env.example)."
    )

client = Groq(api_key=API_KEY)
MODEL_ID = os.getenv("GROQ_MODEL_ID", "openai/gpt-oss-120b")

# Docker sandbox limits (overridable via .env)
DOCKER_TIMEOUT_SECONDS = int(os.getenv("DOCKER_TIMEOUT_SECONDS", "20"))
DOCKER_MEMORY_LIMIT = os.getenv("DOCKER_MEMORY_LIMIT", "256m")
DOCKER_CPU_LIMIT = os.getenv("DOCKER_CPU_LIMIT", "0.5")
AGENT_THROTTLE_SECONDS = int(os.getenv("AGENT_THROTTLE_SECONDS", "10"))

# ==========================================
# 2. Core Agent Runner (With Rate Limit Retry)
# ==========================================
def call_agent(agent_name: str, system_role: str, prompt: str) -> tuple[str, bool]:
    """Returns (text, used_fallback). used_fallback=True means the API call
    failed and a local placeholder was substituted, so callers/consumers can
    be told the result isn't real model output."""
    print(f"\n🤖 [AGENT ACTIVE]: {agent_name}")
    print(f"─" * 50)

    # 1. THE THROTTLE: Force a short wait to bypass free-tier burst limits
    print(f"⏳ Thinking... (Throttling {AGENT_THROTTLE_SECONDS}s to bypass API burst limits)")
    time.sleep(AGENT_THROTTLE_SECONDS)

    full_prompt = f"System Role: {system_role}\n\nTask:\n{prompt}"

    try:
        response = client.chat.completions.create(
            model=MODEL_ID,
            messages=[{"role": "user", "content": full_prompt}],
        )
        return response.choices[0].message.content.strip(), False

    except RateLimitError as e:
        # FALLBACK: If the API is rate-limited, fall back to a local
        # placeholder so the pipeline doesn't hard-crash. This is clearly
        # flagged to the caller (used_fallback=True) rather than being
        # presented as genuine model output.
        print(f"⚠️ [API LIMIT HIT]: {agent_name} falling back to placeholder output... ({e})")

        if "Backend Engineer" in agent_name:
            return (
                "tasks = [\n"
                "    {\"id\": 1, \"task\": \"Design UI\", \"status\": \"Done\"},\n"
                "    {\"id\": 2, \"task\": \"Setup API\", \"status\": \"In Progress\"},\n"
                "    {\"id\": 3, \"task\": \"Configure Docker\", \"status\": \"Pending\"}\n"
                "]\n"
                "print(\"--- TASK SUMMARY ---\")\n"
                "for t in tasks:\n"
                "    print(f\"Task {t['id']}: {t['task']} - {t['status']}\")\n"
            ), True
        elif "Technical Writer" in agent_name:
            return (
                "# Project Documentation\n\n"
                "⚠️ This documentation is a placeholder: the Groq API was rate-limited "
                "while generating this output, so no real content was produced."
            ), True
        else:
            return "⚠️ Placeholder output: the Groq API call was rate-limited.", True
    except Exception as e:
        print(f"❌ Error invoking {agent_name}: {e}")
        return "", False

# ==========================================
# 3. Dedicated Debugger Agent
# ==========================================
def run_debugger_agent(original_code: str, error_trace: str, attempt: int) -> str:
    agent_name = f"Debugger Agent (Iteration {attempt})"
    system_role = (
        "You are an expert Systems Debugger and Static Analysis Agent. "
        "Your task is to analyze runtime stack traces, identify the precise bug, "
        "and output ONLY corrected, working Python source code. Do not include markdown headers or explanations."
    )
    prompt = f"ORIGINAL CODE:\n{original_code}\n\nSTACK TRACE:\n{error_trace}\n\nFix the issue. Output ONLY raw executable Python code."
    fixed_code, _ = call_agent(agent_name, system_role, prompt)
    return fixed_code.replace("```python", "").replace("```", "").strip()

# ==========================================
# 4. Containerized Execution Sandbox
# ==========================================
def execute_and_debug(initial_code: str, run_id: str, max_attempts: int = 3) -> tuple[str, bool]:
    # Each run gets its own sandbox subdirectory so concurrent requests
    # (e.g. from the FastAPI endpoint) never overwrite one another's files.
    test_dir = os.path.join(os.getcwd(), "sandbox", run_id)
    os.makedirs(test_dir, exist_ok=True)
    current_code = initial_code

    try:
        for attempt in range(1, max_attempts + 1):
            print(f"\n🐳 [DOCKER SANDBOX]: Executing code (Attempt {attempt}/{max_attempts})...")
            file_path = os.path.join(test_dir, "app.py")
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(current_code)

            try:
                result = subprocess.run(
                    [
                        "docker", "run", "--rm",
                        "--network", "none",              # generated code has no network access
                        "--memory", DOCKER_MEMORY_LIMIT,   # cap memory
                        "--cpus", DOCKER_CPU_LIMIT,        # cap CPU
                        "--pids-limit", "64",              # prevent fork bombs
                        "-v", f"{test_dir}:/app",
                        "-w", "/app",
                        "python:3.10-slim", "python", "app.py",
                    ],
                    capture_output=True, text=True,
                    timeout=DOCKER_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired:
                print(f"⏱️ [DOCKER SANDBOX]: Execution exceeded {DOCKER_TIMEOUT_SECONDS}s and was killed.")
                if attempt < max_attempts:
                    current_code = run_debugger_agent(
                        current_code,
                        f"Execution timed out after {DOCKER_TIMEOUT_SECONDS} seconds "
                        "(possible infinite loop or blocking call).",
                        attempt,
                    )
                    continue
                else:
                    return current_code, False

            if result.returncode == 0:
                print("✅ [DOCKER SANDBOX]: Execution Successful!")
                print(f"Output:\n{result.stdout.strip()}")
                return current_code, True
            else:
                print("❌ [DOCKER SANDBOX]: Runtime Crash Detected!")
                print(f"Stderr Trace:\n{result.stderr.strip()}")
                if attempt < max_attempts:
                    print(f"\n🔄 [HANDOFF]: Passing Stack Trace -> Debugger Agent")
                    current_code = run_debugger_agent(current_code, result.stderr, attempt)
                else:
                    print("\n⚠️ [DOCKER SANDBOX]: Exceeded maximum debug iterations.")
                    return current_code, False
        return current_code, False
    finally:
        # Clean up the per-run sandbox directory so disk usage doesn't grow unbounded.
        shutil.rmtree(test_dir, ignore_errors=True)

# ==========================================
# 5. Full Pipeline Runner
# ==========================================
def run_studio_pipeline(requirement: str) -> dict:
    """Runs the full pipeline and returns a result dict describing what
    happened, including whether any stage fell back to placeholder output."""
    print("==================================================")
    print("   MULTI-AGENT SOFTWARE STUDIO - PIPELINE RUNNER  ")
    print("==================================================")

    if not requirement or not requirement.strip():
        raise ValueError("requirement must be a non-empty string")

    run_id = uuid.uuid4().hex[:8]
    fallback_stages = []

    pm_spec, pm_fallback = call_agent(
        "Product Manager Agent", "You are a PM. Create a minimal technical spec.", requirement
    )
    if pm_fallback:
        fallback_stages.append("Product Manager")

    backend_code, be_fallback = call_agent(
        "Backend Engineer Agent",
        "You are a Backend Engineer. Write a complete runnable Python script.",
        f"Spec:\n{pm_spec}",
    )
    if be_fallback:
        fallback_stages.append("Backend Engineer")

    cleaned_initial_code = backend_code.replace("```python", "").replace("```", "").strip()

    if not cleaned_initial_code:
        print("❌ [ABORT] Backend Engineer failed to generate code. Pipeline halted.")
        return {
            "run_id": run_id,
            "success": False,
            "error": "Backend Engineer failed to generate code.",
            "fallback_stages": fallback_stages,
        }

    final_code, success = execute_and_debug(cleaned_initial_code, run_id, max_attempts=3)

    doc, doc_fallback = call_agent(
        "Technical Writer Agent",
        "You are a Technical Writer. Write documentation for the final codebase.",
        f"Final Code:\n{final_code}\nExecution Status: {'Success' if success else 'Failed'}",
    )
    if doc_fallback:
        fallback_stages.append("Technical Writer")

    # Each run gets its own output subdirectory so concurrent pipeline runs
    # (e.g. multiple API requests) never clobber each other's results.
    run_output_dir = os.path.join("output", run_id)
    os.makedirs(run_output_dir, exist_ok=True)
    with open(os.path.join(run_output_dir, "app.py"), "w", encoding="utf-8") as f:
        f.write(final_code)
    with open(os.path.join(run_output_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(doc)

    print("\n==================================================")
    print(f"🎉 PIPELINE COMPLETE: Code & Docs saved to /output/{run_id}")
    if fallback_stages:
        print(f"⚠️ Note: these stages used fallback output (API was rate-limited): {', '.join(fallback_stages)}")
    print("==================================================")

    return {
        "run_id": run_id,
        "success": success,
        "output_dir": run_output_dir,
        "fallback_stages": fallback_stages,
    }


if __name__ == "__main__":
    req = "Write a python script that creates a dictionary of 5 sample items, calculates their average value, and prints a formatted summary."
    run_studio_pipeline(req)