"""
Main game server with pygame GUI and gRPC server
"""
import pygame
import math
import threading
import time
import grpc
from concurrent import futures
import sys
import os
import argparse

# Add parent directory to path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)
sys.path.insert(0, os.path.join(parent_dir, 'src'))

import config
from game_logic import Game, Point, Barrier

# Import generated gRPC code (will be in root after generation)
try:
    import game_pb2
    import game_pb2_grpc
except ImportError:
    print("Warning: gRPC code not found. Run setup script to generate game_pb2.py and game_pb2_grpc.py")
    sys.exit(1)


class GameServiceServicer(game_pb2_grpc.GameServiceServicer):
    def __init__(self, game: Game):
        self.game = game
    
    def Connect(self, request, context):
        """Handle client connection"""
        client_id, team = self.game.add_client(request.name)
        return game_pb2.ConnectResponse(
            client_id=client_id,
            success=True,
            message="Connected successfully",
            team=team
        )
    
    def GetGameState(self, request, context):
        """Handle client action and return game state"""
        client_id = request.client_id
        
        if not client_id or client_id not in self.game.clients:
            return game_pb2.GameState()
        
        # Set client action
        self.game.set_client_action(
            client_id,
            request.move_x,
            request.move_y,
            request.look_angle,
            request.shoot
        )
        
        # Get client
        client = self.game.clients[client_id]
        
        # Get visible clients and barriers
        visible_clients = client.get_visible_clients(self.game.clients, self.game.barriers)
        visible_barriers = client.get_visible_barriers(self.game.barriers)
        
        # Build response
        game_state = game_pb2.GameState()
        
        # Self state
        game_state.self.client_id = client.client_id
        game_state.self.name = client.name
        game_state.self.position.x = client.position.x
        game_state.self.position.y = client.position.y
        game_state.self.angle = client.angle
        game_state.self.shots_remaining = client.shots_remaining
        game_state.self.alive = client.alive
        game_state.self.team = client.team
        
        # Other visible clients
        for other_client in visible_clients:
            other_state = game_state.other_clients.add()
            other_state.client_id = other_client.client_id
            other_state.name = other_client.name
            other_state.position.x = other_client.position.x
            other_state.position.y = other_client.position.y
            other_state.angle = other_client.angle
            other_state.shots_remaining = other_client.shots_remaining
            other_state.alive = other_client.alive
            other_state.team = other_client.team
        
        # Visible barriers
        for barrier in visible_barriers:
            barrier_msg = game_state.barriers.add()
            barrier_msg.x = barrier.x
            barrier_msg.y = barrier.y
            barrier_msg.width = barrier.width
            barrier_msg.height = barrier.height
        
        # Hit/kill info
        game_state.hit_enemy = client.hit_enemy
        game_state.killed_enemy = client.killed_enemy
        game_state.hit_enemy_name = client.hit_enemy_name
        
        return game_state
    
    def Disconnect(self, request, context):
        """Handle client disconnection"""
        if request.client_id in self.game.clients:
            self.game.remove_client(request.client_id)
        return game_pb2.DisconnectResponse(success=True)


def run_grpc_server(game: Game, port: int = 50051):
    """Run gRPC server in a separate thread"""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    game_pb2_grpc.add_GameServiceServicer_to_server(GameServiceServicer(game), server)
    server.add_insecure_port(f'[::]:{port}')
    server.start()
    print(f"gRPC server started on port {port}")
    try:
        server.wait_for_termination()
    except KeyboardInterrupt:
        server.stop(0)


def get_client_color(client):
    """Get color for client based on team"""
    if not config.TEAM_MODE:
        return config.ALL_VS_ALL_COLOR if client.shots_remaining > 0 else (255, 0, 0)
    
    if client.team == 0:
        return config.TEAM_0_COLOR if client.shots_remaining > 0 else (100, 0, 0)
    elif client.team == 1:
        return config.TEAM_1_COLOR if client.shots_remaining > 0 else (100, 0, 0)
    else:
        return config.ALL_VS_ALL_COLOR if client.shots_remaining > 0 else (255, 0, 0)


def draw_fov(surface, client, color=(100, 100, 255, 50)):
    """Draw field of view indicator"""
    if not config.SHOW_FOV:
        return
    
    # Create a surface for the FOV triangle
    fov_surface = pygame.Surface((config.FOV_DISTANCE * 2, config.FOV_DISTANCE * 2), pygame.SRCALPHA)
    
    # Calculate triangle points
    center_x = config.FOV_DISTANCE
    center_y = config.FOV_DISTANCE
    
    angle1 = client.angle - math.radians(config.FOV_ANGLE / 2)
    angle2 = client.angle + math.radians(config.FOV_ANGLE / 2)
    
    p1 = (center_x, center_y)
    p2 = (center_x + math.cos(angle1) * config.FOV_DISTANCE, center_y + math.sin(angle1) * config.FOV_DISTANCE)
    p3 = (center_x + math.cos(angle2) * config.FOV_DISTANCE, center_y + math.sin(angle2) * config.FOV_DISTANCE)
    
    # Use team color for FOV if in team mode
    if config.TEAM_MODE and client.team >= 0:
        if client.team == 0:
            fov_color = (*config.TEAM_0_COLOR, 30)
        else:
            fov_color = (*config.TEAM_1_COLOR, 30)
    else:
        fov_color = color
    
    pygame.draw.polygon(fov_surface, fov_color, [p1, p2, p3])
    
    # Blit to main surface
    blit_x = client.position.x - config.FOV_DISTANCE
    blit_y = client.position.y - config.FOV_DISTANCE
    surface.blit(fov_surface, (blit_x, blit_y))


def draw_direction_arrow(surface, client):
    """Draw direction arrow"""
    if not config.SHOW_DIRECTION:
        return
    
    arrow_length = 30
    arrow_end_x = client.position.x + math.cos(client.angle) * arrow_length
    arrow_end_y = client.position.y + math.sin(client.angle) * arrow_length
    
    pygame.draw.line(surface, (255, 0, 0), (client.position.x, client.position.y), 
                     (arrow_end_x, arrow_end_y), 2)
    
    # Draw arrowhead
    arrowhead_size = 8
    angle1 = client.angle + math.pi - math.pi / 6
    angle2 = client.angle + math.pi + math.pi / 6
    
    p1 = (arrow_end_x, arrow_end_y)
    p2 = (arrow_end_x + math.cos(angle1) * arrowhead_size, arrow_end_y + math.sin(angle1) * arrowhead_size)
    p3 = (arrow_end_x + math.cos(angle2) * arrowhead_size, arrow_end_y + math.sin(angle2) * arrowhead_size)
    
    pygame.draw.polygon(surface, (255, 0, 0), [p1, p2, p3])


def run_headless(game: Game, port: int = 50051):
    """Run server in headless mode (no GUI)"""
    print("Game server started in HEADLESS mode!")
    print(f"Mode: {'Team Mode' if config.TEAM_MODE else 'All vs All'}")
    print(f"gRPC server running on port {port}")
    print("Press Ctrl+C to stop")
    
    last_time = time.time()
    
    try:
        while True:
            dt = time.time() - last_time
            last_time = time.time()
            dt = min(dt, 0.1)  # Cap dt to prevent large jumps
            
            # Update game
            game.update(dt)
            
            # Small sleep to prevent 100% CPU usage
            time.sleep(0.01)
    except KeyboardInterrupt:
        print("\nShutting down server...")


def run_gui(game: Game):
    """Run server with GUI"""
    pygame.init()
    screen = pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
    pygame.display.set_caption("Top-Down Shooter Game Server")
    clock = pygame.time.Clock()
    font = pygame.font.Font(None, 24)
    small_font = pygame.font.Font(None, 18)
    
    # Barrier editing state
    placing_barrier = False
    barrier_start_pos = None
    selected_barrier = None
    dragging_barrier = False
    drag_offset = None
    
    running = True
    last_time = time.time()
    
    print("Game server started!")
    print(f"Mode: {'Team Mode' if config.TEAM_MODE else 'All vs All'}")
    print("Controls:")
    print("  Left click + drag: Place barrier")
    print("  Right click on barrier: Select/move barrier")
    print("  Delete: Remove selected barrier")
    print("  S: Save scenario")
    print("  L: Load scenario")
    
    
    while running:
        dt = time.time() - last_time
        last_time = time.time()
        dt = min(dt, 0.1)  # Cap dt to prevent large jumps
        
        # Update game
        game.update(dt)
        
        # Handle events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # Left click
                    mouse_pos = pygame.mouse.get_pos()
                    # Check if clicking on existing barrier
                    clicked_barrier = None
                    for i, barrier in enumerate(game.barriers):
                        if (barrier.x <= mouse_pos[0] <= barrier.x + barrier.width and
                            barrier.y <= mouse_pos[1] <= barrier.y + barrier.height):
                            clicked_barrier = i
                            break
                    
                    if clicked_barrier is not None:
                        selected_barrier = clicked_barrier
                        dragging_barrier = True
                        drag_offset = (mouse_pos[0] - game.barriers[selected_barrier].x,
                                      mouse_pos[1] - game.barriers[selected_barrier].y)
                    else:
                        placing_barrier = True
                        barrier_start_pos = mouse_pos
                        selected_barrier = None
                
                elif event.button == 3:  # Right click
                    mouse_pos = pygame.mouse.get_pos()
                    # Select barrier
                    for i, barrier in enumerate(game.barriers):
                        if (barrier.x <= mouse_pos[0] <= barrier.x + barrier.width and
                            barrier.y <= mouse_pos[1] <= barrier.y + barrier.height):
                            selected_barrier = i
                            dragging_barrier = True
                            drag_offset = (mouse_pos[0] - barrier.x, mouse_pos[1] - barrier.y)
                            break
            
            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:  # Left click
                    if placing_barrier:
                        mouse_pos = pygame.mouse.get_pos()
                        width = abs(mouse_pos[0] - barrier_start_pos[0])
                        height = abs(mouse_pos[1] - barrier_start_pos[1])
                        if width > 5 and height > 5:  # Minimum size
                            x = min(barrier_start_pos[0], mouse_pos[0])
                            y = min(barrier_start_pos[1], mouse_pos[1])
                            game.add_barrier(x, y, width, height)
                        placing_barrier = False
                        barrier_start_pos = None
                    dragging_barrier = False
            
            elif event.type == pygame.MOUSEMOTION:
                if dragging_barrier and selected_barrier is not None:
                    mouse_pos = pygame.mouse.get_pos()
                    game.barriers[selected_barrier].x = mouse_pos[0] - drag_offset[0]
                    game.barriers[selected_barrier].y = mouse_pos[1] - drag_offset[1]
                    # Keep within bounds
                    barrier = game.barriers[selected_barrier]
                    barrier.x = max(0, min(config.WINDOW_WIDTH - barrier.width, barrier.x))
                    barrier.y = max(0, min(config.WINDOW_HEIGHT - barrier.height, barrier.y))
            
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_DELETE and selected_barrier is not None:
                    game.remove_barrier(selected_barrier)
                    selected_barrier = None
                elif event.key == pygame.K_s:
                    filename = "scenario.json"
                    game.save_scenario(filename)
                    print(f"Scenario saved to {filename}")
                elif event.key == pygame.K_l:
                    filename = "scenario.json"
                    if game.load_scenario(filename):
                        print(f"Scenario loaded from {filename}")
                    else:
                        print(f"Failed to load scenario from {filename}")
        
        # Draw everything
        screen.fill((30, 30, 30))
        
        # Draw barriers
        for i, barrier in enumerate(game.barriers):
            color = (150, 150, 150) if i == selected_barrier else (100, 100, 100)
            pygame.draw.rect(screen, color, (barrier.x, barrier.y, barrier.width, barrier.height))
            pygame.draw.rect(screen, (200, 200, 200), (barrier.x, barrier.y, barrier.width, barrier.height), 2)
        
        # Draw barrier being placed
        if placing_barrier and barrier_start_pos:
            mouse_pos = pygame.mouse.get_pos()
            width = abs(mouse_pos[0] - barrier_start_pos[0])
            height = abs(mouse_pos[1] - barrier_start_pos[1])
            x = min(barrier_start_pos[0], mouse_pos[0])
            y = min(barrier_start_pos[1], mouse_pos[1])
            pygame.draw.rect(screen, (150, 150, 200), (x, y, width, height), 2)
        
        # Draw clients
        for client in game.clients.values():
            if not client.alive:
                continue
            
            # Draw FOV
            draw_fov(screen, client)
            
            # Draw collision circle if colliding
            if client.colliding_with:
                pygame.draw.circle(screen, config.COLLISION_CIRCLE_COLOR, 
                                 (int(client.position.x), int(client.position.y)),
                                 config.CLIENT_RADIUS, config.COLLISION_CIRCLE_THICKNESS)
            
            # Draw client circle with team color
            color = get_client_color(client)
            pygame.draw.circle(screen, color, 
                             (int(client.position.x), int(client.position.y)),
                             config.CLIENT_RADIUS)
            pygame.draw.circle(screen, (255, 255, 255), 
                             (int(client.position.x), int(client.position.y)),
                             config.CLIENT_RADIUS, 2)
            
            # Draw direction arrow
            draw_direction_arrow(screen, client)
            
            # Draw name
            name_surface = small_font.render(client.name, True, (255, 255, 255))
            name_rect = name_surface.get_rect(center=(client.position.x, client.position.y - config.CLIENT_RADIUS - 15))
            screen.blit(name_surface, name_rect)
            
            # Draw shots remaining
            shots_text = f"{client.shots_remaining}"
            shots_surface = small_font.render(shots_text, True, (255, 255, 255))
            shots_rect = shots_surface.get_rect(center=(client.position.x, client.position.y + config.CLIENT_RADIUS + 10))
            screen.blit(shots_surface, shots_rect)
        
        # Draw UI info
        team_0_count = sum(1 for c in game.clients.values() if c.team == 0 and c.alive)
        team_1_count = sum(1 for c in game.clients.values() if c.team == 1 and c.alive)
        
        info_text = [
            f"Mode: {'Team Mode' if config.TEAM_MODE else 'All vs All'}",
            f"Clients: {len(game.clients)}",
            f"Barriers: {len(game.barriers)}",
        ]
        if config.TEAM_MODE:
            info_text.append(f"Team 0: {team_0_count} | Team 1: {team_1_count}")
        
        info_text.extend([
            "Left click + drag: Place barrier",
            "Right click: Select/move barrier",
            "Delete: Remove barrier",
            "S: Save scenario, L: Load scenario"
        ])
        
        y_offset = 10
        for text in info_text:
            surface = small_font.render(text, True, (200, 200, 200))
            screen.blit(surface, (10, y_offset))
            y_offset += 20
        
        pygame.display.flip()
        clock.tick(60)
    
    pygame.quit()


def main():
    parser = argparse.ArgumentParser(description='Top-Down Shooter Game Server')
    parser.add_argument('--headless', action='store_true', 
                       help='Run server in headless mode (no GUI)')
    parser.add_argument('--port', type=int, default=50051,
                       help='gRPC server port (default: 50051)')
    args = parser.parse_args()
    
    game = Game()
    
    # Start gRPC server in background thread
    grpc_thread = threading.Thread(target=run_grpc_server, args=(game, args.port), daemon=True)
    grpc_thread.start()
    
    # Give gRPC server a moment to start
    time.sleep(0.5)
    
    if args.headless:
        run_headless(game, args.port)
    else:
        run_gui(game)


if __name__ == "__main__":
    main()

