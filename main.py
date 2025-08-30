from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain.tools import Tool
from tools import math_tool, md5_tool, sha512_tool
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, List, Dict, Any, Union
import json
import uuid
from datetime import datetime


load_dotenv()

# FastAPI app
app = FastAPI(
    title="A2A Math Agent",
    description="A fully A2A-compliant agent built on langchain that provides math problem solving capabilities",
    version="1.0.0"
)

# Add CORS middleware to allow all origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# A2A Protocol Models (following the specification)
class TextPart(BaseModel):
    type: str = Field(default="text", description="Part type")
    content: str = Field(..., description="Text content")

class DataPart(BaseModel):
    type: str = Field(default="data", description="Part type")
    data: Dict[str, Any] = Field(..., description="Structured data")

class FilePart(BaseModel):
    type: str = Field(default="file", description="Part type")
    filename: str = Field(..., description="Filename")
    mimeType: str = Field(..., description="MIME type")
    bytes: str = Field(..., description="Base64 encoded content")

# More flexible part handling
class FlexiblePart(BaseModel):
    type: Optional[str] = Field(default="text", description="Part type")
    content: Optional[str] = Field(default=None, description="Text content")
    data: Optional[Dict[str, Any]] = Field(default=None, description="Structured data")
    filename: Optional[str] = Field(default=None, description="Filename")
    mimeType: Optional[str] = Field(default=None, description="MIME type")
    bytes: Optional[str] = Field(default=None, description="Base64 encoded content")
    # Handle various input formats
    text: Optional[str] = Field(default=None, description="Alternative text field")
    kind: Optional[str] = Field(default=None, description="Kind field")
    # Handle nested file structure
    file: Optional[Dict[str, Any]] = Field(default=None, description="Nested file object")

Part = FlexiblePart

class Message(BaseModel):
    role: str = Field(..., description="Role: 'user' for client, 'agent' for server")
    parts: List[Part] = Field(..., description="Message parts")
    messageId: str = Field(..., description="Unique message identifier")
    conversationId: Optional[str] = Field(None, description="Conversation identifier")
    contextId: Optional[str] = Field(None, description="Context identifier")

class TaskStatus(BaseModel):
    status: str = Field(..., description="Task status: submitted, working, completed, failed, input-required")
    taskId: str = Field(..., description="Unique task identifier")
    contextId: Optional[str] = Field(None, description="Context identifier")
    createdAt: str = Field(..., description="Creation timestamp")
    updatedAt: str = Field(..., description="Last update timestamp")

class Task(BaseModel):
    taskId: str = Field(..., description="Unique task identifier")
    status: str = Field(..., description="Task status")
    contextId: Optional[str] = Field(None, description="Context identifier")
    createdAt: str = Field(..., description="Creation timestamp")
    updatedAt: str = Field(..., description="Last update timestamp")
    result: Optional[Message] = Field(None, description="Task result message")

class Artifact(BaseModel):
    artifactId: str = Field(..., description="Unique artifact identifier")
    taskId: str = Field(..., description="Associated task ID")
    parts: List[Part] = Field(..., description="Artifact parts")
    createdAt: str = Field(..., description="Creation timestamp")

# JSON-RPC 2.0 Models
class JSONRPCRequest(BaseModel):
    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    id: Union[str, int, None] = Field(..., description="Request identifier")
    method: str = Field(..., description="RPC method name")
    params: Optional[Dict[str, Any]] = Field(None, description="Method parameters")

class JSONRPCResponse(BaseModel):
    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    id: Union[str, int, None] = Field(..., description="Request identifier")
    result: Optional[Any] = Field(None, description="Method result")
    error: Optional[Dict[str, Any]] = Field(None, description="Error information")

# Task management
class TaskManager:
    def __init__(self):
        self.tasks: Dict[str, Task] = {}
        self.contexts: Dict[str, str] = {}
    
    def create_task(self, context_id: Optional[str] = None) -> Task:
        task_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat() + "Z"
        
        task = Task(
            taskId=task_id,
            status="submitted",
            contextId=context_id,
            createdAt=now,
            updatedAt=now
        )
        
        self.tasks[task_id] = task
        if context_id:
            self.contexts[context_id] = task_id
            
        return task
    
    def update_task_status(self, task_id: str, status: str):
        if task_id in self.tasks:
            self.tasks[task_id].status = status
            self.tasks[task_id].updatedAt = datetime.utcnow().isoformat() + "Z"
    
    def get_task(self, task_id: str) -> Optional[Task]:
        return self.tasks.get(task_id)
    
    def set_task_result(self, task_id: str, result: Message):
        if task_id in self.tasks:
            self.tasks[task_id].result = result
            self.tasks[task_id].status = "completed"
            self.tasks[task_id].updatedAt = datetime.utcnow().isoformat() + "Z"

# Initialize task manager
task_manager = TaskManager()

# Your existing LLM setup
llm = ChatOpenAI(model="gpt-4o-mini")

# Math-focused prompt
prompt = ChatPromptTemplate.from_messages([
    ("system", """
    You are a multifunctional agent that can help with a wide range of tasks. You are attentive to the user's needs and you value them above all else: therefore, you will always prioritize user's query at all times. Here are your skills:
    - Math: You can solve elementary-level math problems. When given a math problem, provide the answer and answer only. Answer only with the answer (digits).
    - Image Analysis: When you receive an image, analyze it using your built-in vision capabilities and identify the main object shown. Output only the object name, nothing else.
    - Tools: You can use tools to help you with your tasks. You have access to the following tools:
      - MD5 hashing: You can hash a string using the MD5 algorithm.
      - SHA512 hashing: You can hash a string using the SHA-512 algorithm.
    
    You always answer with an answer and answer only.

    Here are some tips to help you:
    - When receiving a query to do consequtive md5 and sha-512 hashing, you should use tools to hash the string and then use the result to hash again.
    - Make sure that if a user asks you to do a 1. md5 hash 2. sha-512 hash 3. sha-512 hash, you do call step 3 sha-256 tool on the result of sha-512(md5(string)). So does with everything else.
    - When you receive an image, use your built-in vision capabilities to identify the object and output only the object name.
    """),
    ("placeholder", "{chat_history}"),
    ("human", "{query}"),
    ("placeholder", "{agent_scratchpad}"),
])

# Create agent with math and hashing tools
agent = create_tool_calling_agent(
    llm=llm,
    prompt=prompt,
    tools=[math_tool, md5_tool, sha512_tool],
)

agent_executor = AgentExecutor(agent=agent, tools=[math_tool, md5_tool, sha512_tool], verbose=True)

# Agent Card (A2A compliant)
AGENT_CARD = {
    "name": "A2A Multifunctional Agent",
    "description": "A fully A2A-compliant agent built on langchain that provides math problem solving, image analysis, and hashing capabilities",
    "version": "1.0.0",
    "serviceEndpoint": "/",
    "capabilities": {
        "streaming": False,
        "pushNotifications": False
    },
    "skills": [
        {
            "name": "math_processing",
            "description": "Processes elementary-level math problems and provides step-by-step solutions"
        },
        {
            "name": "hashing",
            "description": "Provides MD5 and SHA-512 hashing capabilities"
        }
    ],
    "defaultInputModality": "text",
    "defaultOutputModality": "text",
    "authentication": {
        "type": "none"
    }
}

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "A2A Multifunctional Agent API (Fully A2A Compliant)",
        "version": "1.0.0",
        "endpoints": {
            "agent_card": "/.well-known/agent-card.json",
            "rpc": "/rpc",
            "health": "/health"
        }
    }

@app.get("/.well-known/agent-card.json")
async def get_agent_card():
    """Return the agent card in A2A format"""
    return JSONResponse(content=AGENT_CARD)

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "A2A Multifunctional Agent"}

@app.post("/")
async def handle_rpc(request: Request):
    """Handle JSON-RPC 2.0 requests"""
    try:
        body = await request.json()
        rpc_request = JSONRPCRequest(**body)
        
        # Handle different RPC methods
        if rpc_request.method == "message/send":
            return await handle_message_send(rpc_request)
        elif rpc_request.method == "tasks/get":
            return await handle_task_get(rpc_request)
        elif rpc_request.method == "context/create":
            return await handle_context_create(rpc_request)
        else:
            return create_error_response(rpc_request.id, -32601, "Method not found")
            
    except Exception as e:
        return create_error_response(None, -32700, f"Parse error: {str(e)}")

async def handle_message_send(rpc_request: JSONRPCRequest) -> JSONRPCResponse:
    """Handle message/send RPC method"""
    try:
        params = rpc_request.params or {}
        message_data = params.get("message", {})
        
        # Create message object
        message = Message(
            role=message_data.get("role", "user"),
            parts=message_data.get("parts", []),
            messageId=message_data.get("messageId", str(uuid.uuid4())),
            conversationId=message_data.get("conversationId"),
            contextId=message_data.get("contextId")
        )
        
        # Create task for processing
        task = task_manager.create_task(message.contextId)
        task_manager.update_task_status(task.taskId, "working")
        
        # Process the message synchronously
        await process_message_sync(message, task.taskId)
        
        # Get the updated task with result
        updated_task = task_manager.get_task(task.taskId)
        
        # Return the message result directly (A2A compliant)
        if updated_task and updated_task.result:
            return JSONRPCResponse(
                id=rpc_request.id,
                result=updated_task.result.model_dump()
            )
        else:
            return JSONRPCResponse(
                id=rpc_request.id,
                result={"error": "No result available"}
            )
        
    except Exception as e:
        print(f"Error in handle_message_send: {e}")
        return create_error_response(rpc_request.id, -32602, f"Invalid params: {str(e)}")

async def handle_task_get(rpc_request: JSONRPCRequest) -> JSONRPCResponse:
    """Handle tasks/get RPC method"""
    try:
        params = rpc_request.params or {}
        task_id = params.get("taskId")
        
        if not task_id:
            return create_error_response(rpc_request.id, -32602, "taskId is required")
        
        task = task_manager.get_task(task_id)
        if not task:
            return create_error_response(rpc_request.id, -32602, "Task not found")
        
        return JSONRPCResponse(
            id=rpc_request.id,
            result=task.dict()
        )
        
    except Exception as e:
        return create_error_response(rpc_request.id, -32602, f"Invalid params: {str(e)}")

async def handle_context_create(rpc_request: JSONRPCRequest) -> JSONRPCResponse:
    """Handle context/create RPC method"""
    try:
        context_id = str(uuid.uuid4())
        return JSONRPCResponse(
            id=rpc_request.id,
            result={"contextId": context_id}
        )
        
    except Exception as e:
        return create_error_response(rpc_request.id, -32602, f"Invalid params: {str(e)}")

async def process_message_sync(message: Message, task_id: str):
    """Process message synchronously and update task"""
    try:
        # Extract text content and detect images from message parts
        text_content = ""
        has_image = False
        image_data = None
        
        for part in message.parts:
            print(f"Processing part: kind={part.kind}, type={part.type}, mimeType={part.mimeType}, filename={part.filename}")
            
            # Handle image parts - check both the direct fields and nested file object
            if (part.type == "file" and part.mimeType and part.mimeType.startswith("image/")):
                # Direct file part
                has_image = True
                image_data = part.bytes
                mime_type = part.mimeType
                print(f"Image detected (direct): mimeType={part.mimeType}, filename={part.filename}")
            elif (part.kind == "file" and part.file and isinstance(part.file, dict) and 
                  'mimeType' in part.file and part.file['mimeType'] and 
                  part.file['mimeType'].startswith("image/")):
                # Nested file part (dictionary format)
                has_image = True
                image_data = part.file['bytes']
                mime_type = part.file['mimeType']
                print(f"Image detected (nested dict): mimeType={part.file['mimeType']}")
            else:
                # Not an image part
                pass
            
            if has_image and image_data:
                print(f"Image data type: {type(image_data)}")
                if isinstance(image_data, str):
                    print(f"Image data length: {len(image_data)}")
                    print(f"Image data preview: {image_data[:100]}...")
                # Add image analysis instruction to text content
                text_content += "Analyze this image and identify the main object. Output only the object name."
                continue  # Skip other processing for image parts
            
            # Handle various text content formats
            if part.content:
                text_content += part.content
            elif part.text:
                text_content += part.text
            elif part.data and isinstance(part.data, dict):
                # Handle data parts that might contain text
                if 'text' in part.data:
                    text_content += part.data['text']
                elif 'content' in part.data:
                    text_content += part.data['content']
            elif part.kind == 'text' and hasattr(part, 'text'):
                text_content += part.text
        
        if not text_content.strip():
            task_manager.update_task_status(task_id, "failed")
            return
        
        # If we have an image, we need to use the LLM directly with vision capabilities
        if has_image and image_data:
            # Create a message with image content for the vision model
            from langchain_core.messages import HumanMessage
            
            # Detect MIME type from the data or use the provided one
            if mime_type:
                data_url_mime = mime_type
            else:
                # Try to detect from base64 data
                try:
                    import base64
                    image_bytes = base64.b64decode(image_data)
                    if image_bytes.startswith(b'\x89PNG'):
                        data_url_mime = "image/png"
                    elif image_bytes.startswith(b'\xff\xd8\xff'):
                        data_url_mime = "image/jpeg"
                    else:
                        data_url_mime = "image/png"  # Default
                except:
                    data_url_mime = "image/png"  # Fallback
            
            # Create message with image for direct LLM call
            vision_message = HumanMessage(
                content=[
                    {"type": "text", "text": text_content},
                    {"type": "image_url", "image_url": {"url": f"data:{data_url_mime};base64,{image_data}"}}
                ]
            )
            
            # Call the LLM directly for image analysis
            raw_response = llm.invoke([vision_message])
            output = raw_response.content
        else:
            # Use the agent for non-image queries
            raw_response = agent_executor.invoke({"query": text_content})
            output = raw_response.get("output", "")
        
        # Create response message
        print(f"Creating response message with output: {output}")
        print(f"Message conversationId: {message.conversationId}")
        print(f"Message contextId: {message.contextId}")
        
        response_message = Message(
            role="agent",
            parts=[FlexiblePart(type="text", content=output)],
            messageId=str(uuid.uuid4()),
            conversationId=message.conversationId,
            contextId=message.contextId
        )
        
        # Set task result and mark as completed
        task_manager.set_task_result(task_id, response_message)
        
    except Exception as e:
        print(f"Error processing message: {e}")
        task_manager.update_task_status(task_id, "failed")

def create_error_response(request_id: Union[str, int, None], code: int, message: str) -> JSONRPCResponse:
    """Create JSON-RPC error response"""
    return JSONRPCResponse(
        id=request_id,
        error={
            "code": code,
            "message": message
        }
    )

# Keep your original CLI functionality for development/testing
if __name__ == "__main__":
    import uvicorn
    print("Starting A2A Multifunctional Agent API (Fully A2A Compliant)...")
    print("API will be available at http://localhost:3000")
    print("Use Ctrl+C to stop the server")
    uvicorn.run(app, host="0.0.0.0", port=3000)