import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from main import run_studio_pipeline

load_dotenv()

app = FastAPI(title="Multi-Agent Software Studio API")

# Restrict CORS to known frontend origins instead of "*". Override via
# ALLOWED_ORIGINS in .env (comma-separated) for other deployments.
allowed_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class Requirement(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=4000)


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/generate")
def generate_software(req: Requirement):
    # 1. Run the multi-agent pipeline (FastAPI runs sync handlers in a
    # threadpool automatically, so this won't block other requests).
    try:
        result = run_studio_pipeline(req.prompt)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {e}")

    if not result.get("success") and "error" in result:
        raise HTTPException(status_code=502, detail=result["error"])

    # 2. Read the generated files from this run's own output folder
    output_dir = result.get("output_dir")
    files = {}
    if output_dir and os.path.exists(output_dir):
        for filename in os.listdir(output_dir):
            filepath = os.path.join(output_dir, filename)
            if os.path.isfile(filepath):
                with open(filepath, "r", encoding="utf-8") as f:
                    files[filename] = f.read()

    # 3. Send the files back to the frontend, along with whether any stage
    # used fallback (placeholder) output instead of a real model response.
    return {
        "status": "Pipeline Complete" if result.get("success") else "Pipeline Completed With Errors",
        "run_id": result.get("run_id"),
        "execution_success": result.get("success", False),
        "fallback_stages": result.get("fallback_stages", []),
        "files": files,
    }
