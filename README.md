# Top-Down Shooter Game Server

A simple top-down shooter game server built with pygame and gRPC, designed for reinforcement learning agents and human players.

## Features

- **gRPC Server**: Clients connect via gRPC to control game entities
- **Team Mode**: Support for team-based gameplay (2 teams) or all vs all mode
- **Field of View**: Clients only see what's in their FOV
- **Shooting System**: Limited shots per client before death
- **Barrier Management**: Add, move, and save/load barriers in the GUI
- **Collision Detection**: Clients cannot walk through each other or barriers
- **Headless Mode**: Run server without GUI for production/deployment
- **Visual Indicators**: 
  - Direction arrow showing where client is looking
  - FOV indicator (carrot/cone shape)
  - Yellow circle when clients collide
  - Client names displayed above entities
  - Team colors (blue/orange in team mode)

## Project Structure

```
.
├── src/                    # Source code
│   ├── game_server.py     # Main server with pygame GUI and gRPC server
│   ├── game_logic.py      # Core game logic (Client, Barrier, Game classes)
│   └── config.py          # Easily configurable game parameters
├── client/                # Player client
│   ├── player_client.py   # Player GUI client with controls
│   └── run_player.py      # Entry point for player client
├── proto/                 # Protocol buffer definitions
│   └── game.proto         # gRPC service definition
├── run_server.py         # Main entry point script
├── requirements.txt       # Python dependencies
├── source.sh             # Setup script (Linux/Mac)
├── setup.bat             # Setup script (Windows)
└── README.md             # This file
```

## Setup

### Linux/Mac

Run the setup script:
```bash
chmod +x source.sh
./source.sh
```

This will:
1. Create a virtual environment
2. Install required packages
3. Generate gRPC Python code from the proto file

### Windows

Run the setup script:
```cmd
setup.bat
```

Or manually:
```powershell
python -m venv venv
venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
python -m grpc_tools.protoc -Iproto --python_out=. --grpc_python_out=. proto/game.proto
```

## Configuration

Edit `src/config.py` to easily change:
- `TEAM_MODE`: `True` for team mode (2 teams), `False` for all vs all
- `FOV_ANGLE`: Field of view angle in degrees
- `FOV_DISTANCE`: Maximum view distance
- `MAX_SHOTS`: Number of shots before client dies
- `MAX_SPEED`: Maximum movement speed (pixels/second)
- `ACCELERATION`: Acceleration rate (pixels/second²)
- `DECELERATION`: Deceleration rate (same as acceleration)
- `TEAM_0_COLOR`: Color for team 0 (default: blue)
- `TEAM_1_COLOR`: Color for team 1 (default: orange)

## Running the Server

### With GUI (default)
```bash
source venv/bin/activate  # On Windows: venv\Scripts\activate
python run_server.py
```

### Headless Mode (no GUI)
```bash
python run_server.py --headless
```

### Custom Port
```bash
python run_server.py --headless --port 50052
```

### Command Line Options
- `--headless`: Run server without GUI (useful for servers, production)
- `--port PORT`: Set gRPC server port (default: 50051)

## Running the Player Client

The player client provides a GUI for human players to connect and play.

### Basic Usage
```bash
source venv/bin/activate  # On Windows: venv\Scripts\activate
python client/player_client.py --name "YourName"
```

### Connect to Remote Server
```bash
python client/player_client.py --server "192.168.1.100:50051" --name "YourName"
```

### Player Client Controls
- **WASD** or **Arrow Keys**: Move your character
- **Space**: Shoot
- **Mouse**: Aim (look direction follows mouse cursor)
- **ESC**: Quit

### Player Client Features
- Camera follows your character (centered view)
- Shows your field of view
- Displays visible enemies and barriers
- Shows hit feedback (red flash when you hit/kill someone)
- Crosshair at mouse position
- Team colors match server display
- Real-time game state updates

### Command Line Options
- `--server ADDRESS`: Server address (default: localhost:50051)
- `--name NAME`: Your player name (default: Player)

## GUI Controls

- **Left Click + Drag**: Place a new barrier
- **Right Click on Barrier**: Select and move a barrier
- **Delete Key**: Remove selected barrier
- **S Key**: Save current scenario to `scenario.json`
- **L Key**: Load scenario from `scenario.json`

## Team System

The game supports two modes:

1. **Team Mode** (`TEAM_MODE = True`): Clients are split into two teams (Team 0 and Team 1)
   - Teams are automatically balanced as clients connect
   - If a client disconnects, the next new client joins the smaller team
   - Clients can only shoot enemies (opposite team)
   - Team colors: Blue (Team 0) and Orange (Team 1)

2. **All vs All Mode** (`TEAM_MODE = False`): Every client is against everyone else
   - All clients are enemies
   - Default color: Green

## gRPC API

The server exposes three RPC methods:

1. **Connect**: Connect a new client with a name
   - Returns: `client_id`, `team` (0, 1, or -1 for all vs all)
2. **GetGameState**: Send actions and receive game state
   - Input: `client_id`, `move_x`, `move_y`, `look_angle`, `shoot`
   - Returns: Self state, visible clients (in FOV), visible barriers, hit/kill info
3. **Disconnect**: Disconnect a client

See `proto/game.proto` for the complete API definition.

## Notes

- Clients spawn at the center of the screen
- Clients are represented as circles with their name above
- Color indicates team (in team mode) or status (green = alive, red = dead)
- Shots remaining are displayed below each client
- The server runs at 60 FPS (GUI mode) or as fast as possible (headless mode)
- In headless mode, the server still processes all game logic and gRPC requests

## Example Client Usage

```python
import grpc
import game_pb2
import game_pb2_grpc

# Connect to server
channel = grpc.insecure_channel('localhost:50051')
stub = game_pb2_grpc.GameServiceStub(channel)

# Connect client
response = stub.Connect(game_pb2.ConnectRequest(name="Agent1"))
client_id = response.client_id
team = response.team
print(f"Connected as {client_id} on team {team}")

# Send actions and get game state
action = game_pb2.ClientAction(
    client_id=client_id,
    move_x=0.5,
    move_y=0.0,
    look_angle=0.0,
    shoot=False
)
game_state = stub.GetGameState(action)
print(f"Position: ({game_state.self.position.x}, {game_state.self.position.y})")
print(f"Visible enemies: {len(game_state.other_clients)}")
```
