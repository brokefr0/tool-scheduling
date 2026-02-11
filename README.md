# Tool Scheduler with Multi-Server MCP & LangGraph

A robust Agentic Tool Scheduling application that leverages **LangGraph** for orchestration, **FastMCP** for distributed tool servers, and **Groq** (Llama 3.3) for intelligent planning.

This system allows an AI agent to break down a complex natural language request into a sequence of dependent tasks (a DAG), schedule them across multiple independent MCP servers, and execute them efficiently, passing data between steps.

## 🚀 Features

-   **Dynamic Scheduling**: Validates and executes a Directed Acyclic Graph (DAG) of tasks.
-   **Multi-Server MCP**: Connects to three independent HTTP/SSE MCP servers running on different ports.
-   **Intelligent Planning**: Uses **Groq (Llama 3.3 70B)** to autonomously generate the execution plan from natural language.
-   **Variable Resolution**: Automatically passes outputs from one task as inputs to dependent tasks (e.g., `"{step_1_result}"` -> `35`).
-   **LangChain Integration**: Uses `langchain-mcp-adapters` to seamlessly treat remote MCP tools as standard LangChain tools.

## 🏗️ Architecture

```mermaid
graph TD
    User[User Request] --> Agent[Client Agent (Groq)]
    Agent -->|Generates JSON Plan| Scheduler[Dynamic Scheduler]
    
    subgraph "Execution Layer"
        Scheduler -->|HTTP/SSE| Math[Math Server :8001]
        Scheduler -->|HTTP/SSE| String[String Server :8002]
        Scheduler -->|HTTP/SSE| Utility[Utility Server :8003]
    end
    
    Math -->|Result| Scheduler
    String -->|Result| Scheduler
    Utility -->|Result| Scheduler
    
    Scheduler -->|Final Aggregated Result| User
```

## 🛠️ Components

### 1. Client Agent (`client_agent.py`)
The main entry point. It:
-   Starts the background MCP servers.
-   Connects to them via SSE.
-   Prompts Groq to convert the user's request into a structured `SchedulerInput` JSON.
-   Invokes the Scheduler.

### 2. Dynamic Scheduler (`scheduler.py`)
The orchestration engine.
-   **DAG Validation**: Ensures no circular dependencies.
-   **Graph Construction**: Builds a LangGraph state graph where each task is a node.
-   **Execution**: Runs tasks in topological order.
-   **Data Passing**: Resolves arguments like `"{task_id}"` using the outputs of completed tasks.

### 3. MCP Servers
Built with `fastmcp`, providing specialized tools:
-   **Math Server** (Port 8001): `add(a, b)`, `multiply(a, b)`
-   **String Server** (Port 8002): `concat(a, b)`, `to_upper(text)`, `reverse(text)`
-   **Utility Server** (Port 8003): `get_time()`, `echo(message)`

## 📦 Prerequisites

-   Python 3.10+
-   A **Groq API Key** (Get one at [console.groq.com](https://console.groq.com))

## ⚙️ Installation

1.  **Clone the repository** (or navigate to the project folder).

2.  **Install Dependencies**:
    ```bash
    pip install langgraph fastmcp pydantic uvicorn[standard] groq langchain-mcp-adapters python-dotenv
    ```

3.  **Configure Environment**:
    Create a `.env` file in the root directory:
    ```env
    GROQ_API_KEY=gsk_your_actual_key_here
    ```

## 🏃 Usage

Run the main client agent:

```bash
python client_agent.py
```

### What happens next?
1.  The script starts the 3 MCP servers in the background.
2.  It sends the default prompt: *"Calculate (15 + 20) * 2, then reverse the result string, and finally echo it with the current time."*
3.  **Groq** plans the tasks:
    -   `addition`: add(15, 20) -> 35
    -   `multiplication`: multiply(35, 2) -> 70
    -   `reversed_result`: reverse("70") -> "07"
    -   etc.
4.  The **Scheduler** executes them step-by-step.
5.  The final result is printed to the console.

## 🧩 Customization

To change the request, modify the `prompt` variable in `client_agent.py`:

```python
# client_agent.py
prompt = """
User Request: "Get the current time and convert it to uppercase."
"""
```

## 📂 File Structure

-   `client_agent.py`: Main runner and LLM integration.
-   `scheduler.py`: Logic for dependency resolution and execution.
-   `math_server.py`, `string_server.py`, `utility_server.py`: Tool definitions.
