# ⚙️ Multi-Agent Software Studio

An autonomous, multi-agent AI software studio that converts high-level business requirements into production-ready, fully tested, and documented code using **Google Gemini 2.0** and **Containerized Docker Sandboxing**.

---

## 🚀 Key Features

- 🤖 **Multi-Agent Orchestration**: Specialized AI agents (Product Manager, Backend Engineer, Debugger, Technical Writer) collaborate sequentially to design, implement, test, and document code.
- 🐳 **Docker Sandboxing**: Automatically runs generated code inside isolated `python:3.10-slim` containers to verify runtime safety and execution without polluting your host environment.
- 🔄 **Self-Healing Debugger**: Catches runtime exceptions and stack traces inside the Docker sandbox and automatically passes them to the Debugger Agent to iteratively repair code.
- ⚡ **FastAPI Backend**: High-performance REST API backend powering real-time code generation and file downloads.
- 🎨 **Modern React Dashboard**: Built with React and Vite for entering requirements, tracking execution status, viewing generated files, and downloading code packages.
- 🛡️ **Resilient Execution**: Includes API rate-limit throttling and fallback mechanisms to ensure stable execution.

---

## 🏗️ Architecture & Agent Workflow

```mermaid
flowchart TD
    A[User Requirement] --> B[Product Manager Agent]
    B -->|Technical Spec| C[Backend Engineer Agent]
    C -->|Python Code| D[Docker Sandbox]
    D -->|Runtime Error| E[Debugger Agent]
    E -->|Corrected Code| D
    D -->|Success| F[Technical Writer Agent]
    F -->|Documentation| G[Output Package: app.py & README.md]
```

1. **Product Manager Agent**: Analyzes business requirements and generates a technical design specification.
2. **Backend Engineer Agent**: Writes raw, executable Python code fulfilling the specification.
3. **Docker Sandbox Execution**: Runs the generated code inside a Docker container (`python:3.10-slim`).
4. **Autonomous Debugger Loop**: If a runtime crash occurs, the stack trace is captured and sent to the Debugger Agent to produce a fix (up to 3 iterations).
5. **Technical Writer Agent**: Generates documentation based on the final verified codebase.

---

## 📁 Repository Structure

```
multi-agent-studio/
├── main.py             # Core Multi-Agent orchestration & Docker execution engine
├── api.py              # FastAPI server serving the /generate endpoint
├── requirements.txt    # Python dependencies
├── .env                # API key configuration (Gemini API)
├── output/             # Output folder for generated software packages (app.py, README.md)
├── sandbox/            # Temporary directory mounted into Docker container during execution
└── studio-ui/          # Modern React + Vite frontend application
    ├── src/
    │   ├── App.jsx     # Main studio UI component
    │   ├── main.jsx
    │   └── App.css
    ├── package.json
    └── vite.config.js
```

---

## 📋 Prerequisites

Ensure you have the following installed on your machine:

- **Python 3.10+**
- **Node.js 18+** & npm
- **Docker Desktop** (must be running for containerized code execution)
- **Google Gemini API Key** (Gemini 2.0 Flash)

---

## 🛠️ Setup & Installation

### 1. Clone the Repository

```bash
git clone https://github.com/AyushBaiju01/BAM.git
cd BAM
```

### 2. Set Up Environment Variables

Create a `.env` file in the root directory:

```env
GEMINI_API_KEY=your_gemini_api_key_here

# Optional overrides (see .env.example for defaults)
GEMINI_MODEL_ID=gemini-2.0-flash
DOCKER_TIMEOUT_SECONDS=20
DOCKER_MEMORY_LIMIT=256m
DOCKER_CPU_LIMIT=0.5
AGENT_THROTTLE_SECONDS=10
ALLOWED_ORIGINS=http://localhost:5173
```

> ⚠️ **Security note:** never hardcode your API key in source files or commit `.env` to git. If a key is ever accidentally committed or pushed to a public repo, revoke it in [Google AI Studio](https://aistudio.google.com/apikey) immediately and issue a new one — treat it as compromised even after removing it from the code.

### 3. Backend Setup (Python)

Create and activate a virtual environment, then install dependencies:

```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Frontend Setup (React UI)

Navigate to `studio-ui` and install Node dependencies:

```bash
cd studio-ui
npm install
```

---

## 🚀 Running the Application

### 1. Start Docker

Ensure Docker Desktop is running on your system.

### 2. Start FastAPI Backend

From the root directory:

```bash
uvicorn api:app --reload --port 8000
```
*The API server will run at `http://localhost:8000`.*

### 3. Start Frontend Dashboard

From the `studio-ui` directory:

```bash
cd studio-ui
npm run dev
```
*The UI will be accessible at `http://localhost:5173`.*

---

## 💻 CLI Usage

You can also run the agent studio pipeline directly from terminal:

```bash
python main.py
```

---

## 📄 License

This project is open source under the MIT License.
