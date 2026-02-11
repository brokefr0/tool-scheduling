import operator
from typing import Annotated, Any, Dict, List, Union
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, END

# --- 1. Define the Data Models ---

class Task(BaseModel):
    id: str = Field(description="Unique identifier for this task (e.g., 'step_1')")
    tool_name: str = Field(description="Name of the MCP tool to execute")
    arguments: Dict[str, Any] = Field(default_factory=dict, description="Arguments to pass to the tool")
    dependencies: List[str] = Field(default_factory=list, description="IDs of tasks that must complete before this one")

class SchedulerInput(BaseModel):
    tasks: List[Task] = Field(description="List of tasks to schedule and execute")

# --- 2. Define the Internal Graph State ---

# We need a reducer to handle parallel execution results merging into the state
def merge_outputs(current: dict, new: dict) -> dict:
    current.update(new)
    return current

def merge_errors(current: list, new: list) -> list:
    if not new:
        return current
    return current + new

class SchedulerState(BaseModel):
    # Maps task_id -> tool_output
    outputs: Annotated[Dict[str, Any], merge_outputs]
    # We can also track errors here
    errors: Annotated[List[str], merge_errors] = []

# --- 3. The Scheduler Logic ---

class DynamicScheduler:
    def __init__(self, tools_map: Dict[str, Any]):
        self.tools_map = tools_map  # Map of tool_name -> tool_callable (e.g. LangChain Tool)

    def _validate_dag(self, tasks: List[Task]):
        """
        Checks if the tasks form a valid DAG (Directed Acyclic Graph).
        Raises ValueError if a cycle is detected or dependencies are missing.
        """
        task_ids = {t.id for t in tasks}
        adj_list = {t.id: [] for t in tasks}
        in_degree = {t.id: 0 for t in tasks}

        # Build Graph
        for task in tasks:
            for dep in task.dependencies:
                if dep not in task_ids:
                    raise ValueError(f"Task '{task.id}' depends on unknown task '{dep}'")
                adj_list[dep].append(task.id)
                in_degree[task.id] += 1

        # Kahn's Algorithm for Cycle Detection
        queue = [tid for tid, degree in in_degree.items() if degree == 0]
        visited_count = 0

        while queue:
            node = queue.pop(0)
            visited_count += 1
            for neighbor in adj_list[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if visited_count != len(tasks):
            raise ValueError("Invalid Graph: Cycle detected in task dependencies.")

    def create_node_function(self, task: Task):
        """
        Factory function that creates a node execution function for a specific task.
        """
        async def execute_node(state: SchedulerState):
            print(f"--- Executing Task: {task.id} ({task.tool_name}) ---")
            
            # Resolve inputs
            # Replaces {task_id} in string arguments with the output of that task
            resolved_args = {}
            for k, v in task.arguments.items():
                if isinstance(v, str) and v.startswith("{") and v.endswith("}"):
                    ref_id = v[1:-1]
                    if ref_id in state.outputs:
                        resolved_args[k] = state.outputs[ref_id]
                    else:
                        resolved_args[k] = v # Leave as is if not found
                else:
                    resolved_args[k] = v
            
            try:
                tool = self.tools_map.get(task.tool_name)
                if not tool:
                    raise ValueError(f"Tool '{task.tool_name}' not found.")
                
                # Check directly for .invoke method (LangChain Tool)
                if hasattr(tool, "invoke"):
                     # We use invoke (sync) or ainvoke (async). 
                     # If the tool is async, ainvoke is better.
                     if hasattr(tool, "ainvoke"):
                         result = await tool.ainvoke(resolved_args)
                     else:
                         result = tool.invoke(resolved_args)
                elif callable(tool):
                     # Fallback for simple functions
                     if asyncio.iscoroutinefunction(tool):
                         result = await tool(**resolved_args)
                     else:
                         result = tool(**resolved_args)
                else:
                     raise ValueError(f"Tool '{task.tool_name}' is not callable/invokable.")
                
                # Helper to extract text if result is a complex object (like CallToolResult or ToolMessage)
                final_output = result
                if isinstance(result, list):
                    # Handle list of content blocks (common in LangChain/MCP)
                    texts = []
                    for item in result:
                        if hasattr(item, 'text'): 
                            texts.append(item.text)
                        elif isinstance(item, dict) and 'text' in item:
                            texts.append(item['text'])
                        else:
                            texts.append(str(item))
                    if texts:
                        final_output = "\n".join(texts)
                elif hasattr(result, 'content'):
                     final_output = result.content
                
                result_str = str(final_output)
                
                return {"outputs": {task.id: result_str}}
            except Exception as e:
                error_msg = f"Error in task {task.id}: {str(e)}"
                return {"errors": [error_msg]}
                
        return execute_node

    async def schedule(self, input_data: SchedulerInput) -> Dict[str, Any]:
        """
        The main tool function to be exposed to the LLM.
        """
        tasks = input_data.tasks
        
        # Step 1: Validate
        try:
            self._validate_dag(tasks)
        except ValueError as e:
            return {"error": f"Validation Failed: {str(e)}"}

        # Step 2: Build the Dynamic Graph
        builder = StateGraph(SchedulerState)
        
        # Add Nodes
        for task in tasks:
            node_func = self.create_node_function(task)
            builder.add_node(task.id, node_func)

        # Add Edges
        for task in tasks:
            if not task.dependencies:
                # No dependencies -> Start immediately
                builder.add_edge("__start__", task.id)
            else:
                # Add edge from each dependency to this task
                for dep_id in task.dependencies:
                    builder.add_edge(dep_id, task.id)

        # Compile
        graph = builder.compile()

        # Step 3: Execute
        try:
            # Invoke the dynamic graph asynchronously
            final_state = await graph.ainvoke({"outputs": {}, "errors": []})
            
            if final_state.get("errors"):
                return {"status": "partial_failure", "results": final_state["outputs"], "errors": final_state["errors"]}
            
            return {"status": "success", "results": final_state["outputs"]}
            
        except Exception as e:
            return {"status": "execution_error", "details": str(e)}
