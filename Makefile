.PHONY: build run clean test help

# Default target
help:
	@echo "Available commands:"
	@echo "  build    - Build the Docker image"
	@echo "  run      - Run the containerized application"
	@echo "  clean    - Clean up Docker images and containers"
	@echo "  test     - Test the API endpoints"
	@echo "  help     - Show this help message"

# Build the Docker image
build:
	@echo "Building Docker image..."
	docker build -t a2a-math-agent .
	@echo "Build complete!"

# Run the containerized application
run:
	@echo "Starting A2A Math Agent..."
	docker run -d --name a2a-math-agent -p 3000:3000 a2a-math-agent
	@echo "Application is running at http://localhost:3000"
	@echo "Use 'make logs' to view logs"

# Stop and remove the container
stop:
	@echo "Stopping container..."
	docker stop a2a-math-agent || true
	docker rm a2a-math-agent || true
	@echo "Container stopped and removed"

# View container logs
logs:
	docker logs -f a2a-math-agent

# Clean up Docker resources
clean:
	@echo "Cleaning up Docker resources..."
	docker stop a2a-math-agent || true
	docker rm a2a-math-agent || true
	docker rmi a2a-math-agent || true
	@echo "Cleanup complete!"

# Test the API endpoints
test:
	@echo "Testing API endpoints..."
	@echo "Testing root endpoint..."
	curl -s http://localhost:3000/ | jq . || echo "Root endpoint test failed"
	@echo "Testing agent card endpoint..."
	curl -s http://localhost:3000/.well-known/agent-card.json | jq . || echo "Agent card endpoint test failed"
	@echo "Testing health endpoint..."
	curl -s http://localhost:3000/health | jq . || echo "Health endpoint test failed"
	@echo "Testing A2A message/send RPC method..."
	curl -s -X POST http://localhost:3000/rpc \
		-H "Content-Type: application/json" \
		-d '{"jsonrpc": "2.0", "id": 1, "method": "message/send", "params": {"message": {"role": "user", "parts": [{"type": "text", "content": "What is 5 + 3?"}]}}}' | jq . || echo "A2A message/send test failed"

# Test A2A compliance
test-a2a:
	@echo "Running A2A compliance test suite..."
	python test_a2a.py

# Development mode (run without Docker)
dev:
	@echo "Starting development server..."
	python main.py

# Install dependencies locally
install:
	@echo "Installing Python dependencies..."
	pip install -r requirements.txt
	@echo "Dependencies installed!" 