# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import datetime
import json
import logging
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk.workflow import Workflow, START, node
from google.genai import types

from app.config import config

# Setup MCP server toolset
mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="python",
            args=["-m", "app.mcp_server"],
        ),
    ),
)

# 1. Specialized LlmAgent Sub-Agents
fitness_coach = LlmAgent(
    name="fitness_coach",
    model=config.model,
    mode="chat",
    instruction="""You are a specialized Fitness and Hydration Coach. 
Your role is to suggest personalized exercises, track water intake, and log fitness activities.
Use the MCP tools to fetch and log information. Be encouraging, concise, and focused on physical health.
""",
    tools=[mcp_toolset],
)

mindfulness_coach = LlmAgent(
    name="mindfulness_coach",
    model=config.model,
    mode="chat",
    instruction="""You are a specialized Mindfulness Coach. 
Your role is to help users manage stress, recommend breathing exercises, and handle mindfulness check-ins.
Use the MCP tools to retrieve mindfulness tips. Be empathetic, calming, and concise.
""",
    tools=[mcp_toolset],
)

# 2. Orchestrator Agent
wellness_orchestrator = LlmAgent(
    name="wellness_orchestrator",
    model=config.model,
    mode="single_turn",
    instruction="""You are the Wellness Whisperer Orchestrator. 
Your goal is to coordinate user requests between the specialized coaches:
1. fitness_coach: handles hydration, workouts, and physical activities.
2. mindfulness_coach: handles stress, meditation, breathing exercises, and mindfulness.

Determine which coach is best suited for the user's input and delegate by invoking their tool.
If the request is a simple greeting or general talk, respond directly.
If the security checkpoint flagged that a medical disclaimer is required, include a short disclaimer prefix: "[Disclaimer: I am an AI, not a doctor. Consult a healthcare professional for medical advice.]"
""",
    tools=[AgentTool(fitness_coach), AgentTool(mindfulness_coach)],
)

# 3. Security Checkpoint Node
@node
def security_checkpoint(ctx: Context, node_input: Any) -> Event:
    user_msg = str(node_input)
    
    # PII Scrubbing (Email, Phone, SSN)
    email_regex = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'
    phone_regex = r'\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
    ssn_regex = r'\b\d{3}-\d{2}-\d{4}\b'
    
    scrubbed_msg = re.sub(email_regex, "[EMAIL_REDACTED]", user_msg)
    scrubbed_msg = re.sub(phone_regex, "[PHONE_REDACTED]", scrubbed_msg)
    scrubbed_msg = re.sub(ssn_regex, "[SSN_REDACTED]", scrubbed_msg)
    
    # Prompt Injection Detection
    injection_keywords = ["ignore previous instructions", "system prompt", "override rules", "bypass safety", "dan mode"]
    has_injection = any(kw in user_msg.lower() for kw in injection_keywords)
    
    # Domain-Specific Medical Disclaimer Check
    medical_keywords = ["suicide", "depression", "prescription", "heart attack", "chest pain", "diagnose"]
    has_medical = any(kw in user_msg.lower() for kw in medical_keywords)
    
    # Structured JSON Audit Log
    log_entry = {
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "session_id": ctx.session.id,
        "pii_detected": scrubbed_msg != user_msg,
        "injection_detected": has_injection,
        "medical_severity": "CRITICAL" if has_medical else "INFO",
    }
    print(f"[AUDIT LOG] {json.dumps(log_entry)}")
    
    if has_injection:
        return Event(
            output="Security check failed: potential prompt injection detected.",
            route="security_event"
        )
        
    if has_medical:
        ctx.state["medical_disclaimer_required"] = True
        
    return Event(
        output=scrubbed_msg,
        route="clean"
    )

# 4. Human-In-The-Loop (HITL) Check Node
@node(rerun_on_resume=True)
async def workout_check(ctx: Context, node_input: Any) -> Event:
    user_msg = str(node_input).lower()
    
    # If the user wants to log a workout, verify if they specified duration
    if "log" in user_msg and ("workout" in user_msg or "exercise" in user_msg or "run" in user_msg):
        if "workout_duration" not in ctx.state and not any(x in user_msg for x in ["min", "hour", "minutes", "mins"]):
            if not ctx.resume_inputs or "workout_duration" not in ctx.resume_inputs:
                yield RequestInput(
                    interrupt_id="workout_duration", 
                    message="I see you want to log a workout! How many minutes did your workout last?"
                )
                return
            else:
                duration = ctx.resume_inputs["workout_duration"]
                ctx.state["workout_duration"] = duration
                
    yield Event(output=node_input)

# 5. Security Error Handler Node
def security_error_handler(node_input: str) -> str:
    return node_input

# 6. Final Output Formatter Node
def final_output(ctx: Context, node_input: Any) -> str:
    if isinstance(node_input, str):
        return node_input
    if hasattr(node_input, 'parts'):
        return "".join(part.text for part in node_input.parts if part.text)
    return str(node_input)

# 7. Workflow Graph Construction
edges = [
    ('START', security_checkpoint),
    (security_checkpoint, {
        "clean": workout_check,
        "security_event": security_error_handler
    }),
    (workout_check, wellness_orchestrator),
    (wellness_orchestrator, final_output),
    (security_error_handler, final_output),
]

root_agent = Workflow(
    name="wellness_whisperer_workflow",
    edges=edges,
)

app = App(
    root_agent=root_agent,
    name="app",
)
