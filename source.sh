#!/bin/bash

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install required packages
echo "Installing required packages..."
pip install -r requirements.txt

# Generate gRPC Python code from proto file
echo "Generating gRPC Python code..."
python -m grpc_tools.protoc -Iproto --python_out=. --grpc_python_out=. proto/game.proto

echo "Setup complete!"
echo "To activate the virtual environment in the future, run: source venv/bin/activate"

