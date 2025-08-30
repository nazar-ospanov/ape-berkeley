from langchain.tools import Tool
import hashlib
import base64
from langchain_openai import ChatOpenAI
import os

def math_processing(query: str) -> str:
    """Process elementary-level math problems using LLM reasoning"""
    # This function will be called by the LLM when it needs to process math
    # The LLM will provide the detailed reasoning and solution
    return f"Math query processed: {query}. The LLM will provide the detailed solution and reasoning."

def md5_hash(text: str) -> str:
    """Hash a string using MD5 algorithm"""
    return hashlib.md5(text.encode('utf-8')).hexdigest()

def sha512_hash(text: str) -> str:
    """Hash a string using SHA-512 algorithm"""
    return hashlib.sha512(text.encode('utf-8')).hexdigest()

math_tool = Tool(
    name="math_processing",
    description="Processes elementary-level math problems and provides step-by-step solutions. Use this for any math-related questions like calculations, equations, or mathematical concepts.",
    func=math_processing,
)

md5_tool = Tool(
    name="md5_hash",
    description="Hashes a string using the MD5 algorithm. Use this when you need to create an MD5 hash of any text input.",
    func=md5_hash,
)

sha512_tool = Tool(
    name="sha512_hash", 
    description="Hashes a string using the SHA-512 algorithm. Use this when you need to create a SHA-512 hash of any text input.",
    func=sha512_hash,
)