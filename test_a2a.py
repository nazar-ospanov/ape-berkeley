#!/usr/bin/env python3
"""
Test script for the fully A2A-compliant Math Agent API
"""

import requests
import json
import time

BASE_URL = "http://localhost:3000"

def test_endpoint(endpoint, method="GET", data=None, expected_status=200):
    """Test an API endpoint"""
    url = f"{BASE_URL}{endpoint}"
    
    try:
        if method == "GET":
            response = requests.get(url)
        elif method == "POST":
            response = requests.post(url, json=data)
        else:
            print(f"Unsupported method: {method}")
            return False
            
        if response.status_code == expected_status:
            print(f"✅ {method} {endpoint} - Status: {response.status_code}")
            if response.content:
                try:
                    result = response.json()
                    print(f"   Response: {json.dumps(result, indent=2)}")
                    return result
                except:
                    print(f"   Response: {response.text}")
                    return response.text
            return True
        else:
            print(f"❌ {method} {endpoint} - Status: {response.status_code}")
            print(f"   Expected: {expected_status}")
            print(f"   Response: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print(f"❌ {method} {endpoint} - Connection failed (server not running?)")
        return False
    except Exception as e:
        print(f"❌ {method} {endpoint} - Error: {e}")
        return False

def test_a2a_workflow():
    """Test the complete A2A workflow"""
    print("\n🔄 Testing Complete A2A Workflow:")
    print("=" * 50)
    
    # Step 1: Create a context
    print("\n1️⃣ Creating context...")
    context_response = test_endpoint("/rpc", "POST", {
        "jsonrpc": "2.0",
        "id": "context-1",
        "method": "context/create",
        "params": {}
    })
    
    if not context_response or "result" not in context_response:
        print("   ❌ Failed to create context")
        return
    
    context_id = context_response["result"]["contextId"]
    print(f"   ✅ Context created: {context_id}")
    
    # Step 2: Send a message
    print("\n2️⃣ Sending message...")
    message_response = test_endpoint("/rpc", "POST", {
        "jsonrpc": "2.0",
        "id": "message-1",
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "parts": [
                    {
                        "type": "text",
                        "content": "What is 15 + 25?"
                    }
                ],
                "messageId": "msg-001",
                "contextId": context_id
            }
        }
    })
    
    if not message_response or "result" not in message_response:
        print("   ❌ Failed to send message")
        return
    
    task_id = message_response["result"]["taskId"]
    print(f"   ✅ Message sent, task created: {task_id}")
    
    # Step 3: Poll for task completion
    print("\n3️⃣ Polling for task completion...")
    max_attempts = 10
    attempt = 0
    
    while attempt < max_attempts:
        attempt += 1
        print(f"   Attempt {attempt}/{max_attempts}...")
        
        task_response = test_endpoint("/rpc", "POST", {
            "jsonrpc": "2.0",
            "id": f"task-{attempt}",
            "method": "tasks/get",
            "params": {
                "taskId": task_id
            }
        })
        
        if not task_response or "result" not in task_response:
            print("   ❌ Failed to get task status")
            return
        
        task_status = task_response["result"]["status"]
        print(f"   Task status: {task_status}")
        
        if task_status == "completed":
            print("   ✅ Task completed!")
            result = task_response["result"]["result"]
            if result:
                print(f"   Math solution: {result['parts'][0]['content'][:100]}...")
            break
        elif task_status == "failed":
            print("   ❌ Task failed")
            break
        elif task_status in ["submitted", "working"]:
            print("   ⏳ Task still processing, waiting...")
            time.sleep(2)
        else:
            print(f"   ❓ Unknown status: {task_status}")
            break
    
    if attempt >= max_attempts:
        print("   ⏰ Timeout waiting for task completion")

def test_a2a_methods():
    """Test individual A2A RPC methods"""
    print("\n🔧 Testing A2A RPC Methods:")
    print("=" * 50)
    
    # Test context/create
    print("\n📝 Testing context/create...")
    test_endpoint("/rpc", "POST", {
        "jsonrpc": "2.0",
        "id": "test-context",
        "method": "context/create",
        "params": {}
    })
    
    # Test message/send
    print("\n📤 Testing message/send...")
    test_endpoint("/rpc", "POST", {
        "jsonrpc": "2.0",
        "id": "test-message",
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "parts": [
                    {
                        "type": "text",
                        "content": "What is 7 * 8?"
                    }
                ],
                "messageId": "test-msg-001"
            }
        }
    })
    
    # Test invalid method
    print("\n❌ Testing invalid method...")
    test_endpoint("/rpc", "POST", {
        "jsonrpc": "2.0",
        "id": "test-invalid",
        "method": "invalid/method",
        "params": {}
    })

def main():
    """Run all tests"""
    print("🚀 A2A Math Agent API Test Suite (Fully A2A Compliant)")
    print("=" * 60)
    
    # Test basic endpoints
    print("\n📡 Testing Basic Endpoints:")
    print("-" * 30)
    
    test_endpoint("/")
    test_endpoint("/health")
    test_endpoint("/.well-known/agent-card.json")
    
    # Test A2A RPC methods
    test_a2a_methods()
    
    # Test complete A2A workflow
    test_a2a_workflow()
    
    print("\n" + "=" * 60)
    print("🏁 A2A compliance test suite completed!")

if __name__ == "__main__":
    main() 