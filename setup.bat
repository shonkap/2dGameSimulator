@echo off
REM Windows setup script for the shooter game

REM Create virtual environment if it doesn't exist
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Upgrade pip
echo Upgrading pip...
python -m pip install --upgrade pip

REM Install required packages
echo Installing required packages...
pip install -r requirements.txt

REM Generate gRPC Python code from proto file
echo Generating gRPC Python code...
python -m grpc_tools.protoc -Iproto --python_out=. --grpc_python_out=. proto/game.proto

echo.
echo Setup complete!
echo To activate the virtual environment in the future, run: venv\Scripts\activate

pause

