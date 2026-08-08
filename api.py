import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from main import run_studio_pipeline

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_methods=["*"],
    allow_headers=["*"],
)

class Requirement(BaseModel):
    prompt: str

@app.post("/generate")
def generate_software(req: Requirement):
    # 1. Run the multi-agent pipeline
    run_studio_pipeline(req.prompt)
    
    # 2. Read the generated files from the output folder
    results = {}
    output_dir = "output"
    
    if os.path.exists(output_dir):
        for filename in os.listdir(output_dir):
            filepath = os.path.join(output_dir, filename)
            if os.path.isfile(filepath):
                with open(filepath, "r", encoding="utf-8") as f:
                    results[filename] = f.read()
                    
    # 3. Send the files back to the frontend
    return {"status": "Pipeline Complete", "files": results}