"""
Player GUI client for the top-down shooter game
"""
import pygame
import math
import grpc
import sys
import os
import argparse
import time

# Add parent directory to path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, parent_dir)
sys.path.insert(0, os.path.join(parent_dir, 'src'))

# Import generated gRPC code
try:
    import game_pb2
    import game_pb2_grpc
except ImportError:
    print("Error: gRPC code not found. Make sure game_pb2.py and game_pb2_grpc.py are generated.")
    print("Run the setup script first.")
    sys.exit(1)

# Import server config for constants
import config


class PlayerClient:
    def __init__(self, server_address: str, player_name: str):
        self.server_address = server_address
        self.player_name = player_name
        self.client_id = None
        self.team = -1
        
        # Connect to server
        self.channel = grpc.insecure_channel(server_address)
        self.stub = game_pb2_grpc.GameServiceStub(self.channel)
        
        # Connect player
        try:
            response = self.stub.Connect(game_pb2.ConnectRequest(name=player_name))
            if response.success:
                self.client_id = response.client_id
                self.team = response.team
                print(f"Connected as {player_name} (ID: {self.client_id}, Team: {self.team})")
            else:
                print(f"Failed to connect: {response.message}")
                sys.exit(1)
        except Exception as e:
            print(f"Error connecting to server: {e}")
            sys.exit(1)
        
        # Game state
        self.game_state = None
        self.last_update_time = 0
        self.update_interval = 1.0 / 60.0  # 60 updates per second
        
        # Input state
        self.move_x = 0.0
        self.move_y = 0.0
        self.look_angle = 0.0
        self.shoot = False
        
        # Pygame setup
        pygame.init()
        self.screen = pygame.display.set_mode((config.WINDOW_WIDTH, config.WINDOW_HEIGHT))
        pygame.display.set_caption(f"Player: {player_name} - Team {self.team if self.team >= 0 else 'All vs All'}")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 24)
        self.small_font = pygame.font.Font(None, 18)
        
        # Camera/view settings
        self.camera_x = 0
        self.camera_y = 0
        
        # Hit feedback
        self.last_hit_time = 0
        self.hit_feedback_duration = 0.3
    
    def disconnect(self):
        """Disconnect from server"""
        if self.client_id:
            try:
                self.stub.Disconnect(game_pb2.DisconnectRequest(client_id=self.client_id))
                print("Disconnected from server")
            except:
                pass
        self.channel.close()
    
    def update_game_state(self):
        """Poll server for game state updates"""
        try:
            action = game_pb2.ClientAction(
                client_id=self.client_id,
                move_x=self.move_x,
                move_y=self.move_y,
                look_angle=self.look_angle,
                shoot=self.shoot
            )
            self.game_state = self.stub.GetGameState(action)
            
            # Reset shoot flag after sending
            self.shoot = False
            
            # Check for hits
            if self.game_state.hit_enemy or self.game_state.killed_enemy:
                self.last_hit_time = time.time()
                if self.game_state.killed_enemy:
                    print(f"Killed {self.game_state.hit_enemy_name}!")
                else:
                    print(f"Hit {self.game_state.hit_enemy_name}!")
            
            return True
        except Exception as e:
            print(f"Error updating game state: {e}")
            return False
    
    def handle_input(self):
        """Handle keyboard and mouse input"""
        keys = pygame.key.get_pressed()
        
        # Movement (WASD or arrow keys)
        self.move_x = 0.0
        self.move_y = 0.0
        
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            self.move_y = -1.0
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            self.move_y = 1.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.move_x = -1.0
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.move_x = 1.0
        
        # Normalize diagonal movement
        if abs(self.move_x) > 0 and abs(self.move_y) > 0:
            self.move_x *= 0.707  # 1/sqrt(2)
            self.move_y *= 0.707
        
        # Shooting (spacebar)
        if keys[pygame.K_SPACE]:
            self.shoot = True
        
        # Mouse aiming
        mouse_pos = pygame.mouse.get_pos()
        if self.game_state and self.game_state.self:
            # Calculate angle from player position to mouse
            player_x = self.game_state.self.position.x
            player_y = self.game_state.self.position.y
            
            # Convert screen coordinates to world coordinates
            world_mouse_x = mouse_pos[0] - (config.WINDOW_WIDTH / 2 - player_x)
            world_mouse_y = mouse_pos[1] - (config.WINDOW_HEIGHT / 2 - player_y)
            
            self.look_angle = math.atan2(
                world_mouse_y - player_y,
                world_mouse_x - player_x
            )
    
    def world_to_screen(self, world_x: float, world_y: float) -> tuple:
        """Convert world coordinates to screen coordinates"""
        if not self.game_state or not self.game_state.self:
            return (world_x, world_y)
        
        player_x = self.game_state.self.position.x
        player_y = self.game_state.self.position.y
        
        # Center camera on player
        screen_x = world_x - player_x + config.WINDOW_WIDTH / 2
        screen_y = world_y - player_y + config.WINDOW_HEIGHT / 2
        
        return (screen_x, screen_y)
    
    def draw_fov(self, surface, player_x: float, player_y: float, angle: float):
        """Draw field of view indicator"""
        if not config.SHOW_FOV:
            return
        
        # Create a surface for the FOV triangle
        fov_surface = pygame.Surface((config.FOV_DISTANCE * 2, config.FOV_DISTANCE * 2), pygame.SRCALPHA)
        
        center_x = config.FOV_DISTANCE
        center_y = config.FOV_DISTANCE
        
        angle1 = angle - math.radians(config.FOV_ANGLE / 2)
        angle2 = angle + math.radians(config.FOV_ANGLE / 2)
        
        p1 = (center_x, center_y)
        p2 = (center_x + math.cos(angle1) * config.FOV_DISTANCE, center_y + math.sin(angle1) * config.FOV_DISTANCE)
        p3 = (center_x + math.cos(angle2) * config.FOV_DISTANCE, center_y + math.sin(angle2) * config.FOV_DISTANCE)
        
        # Use team color for FOV
        if config.TEAM_MODE and self.team >= 0:
            if self.team == 0:
                fov_color = (*config.TEAM_0_COLOR, 30)
            else:
                fov_color = (*config.TEAM_1_COLOR, 30)
        else:
            fov_color = (100, 100, 255, 30)
        
        pygame.draw.polygon(fov_surface, fov_color, [p1, p2, p3])
        
        # Convert to screen coordinates
        screen_x, screen_y = self.world_to_screen(player_x, player_y)
        blit_x = screen_x - config.FOV_DISTANCE
        blit_y = screen_y - config.FOV_DISTANCE
        surface.blit(fov_surface, (blit_x, blit_y))
    
    def draw_direction_arrow(self, surface, x: float, y: float, angle: float):
        """Draw direction arrow"""
        if not config.SHOW_DIRECTION:
            return
        
        screen_x, screen_y = self.world_to_screen(x, y)
        arrow_length = 30
        arrow_end_x = screen_x + math.cos(angle) * arrow_length
        arrow_end_y = screen_y + math.sin(angle) * arrow_length
        
        pygame.draw.line(surface, (255, 0, 0), (screen_x, screen_y), 
                         (arrow_end_x, arrow_end_y), 2)
        
        # Draw arrowhead
        arrowhead_size = 8
        angle1 = angle + math.pi - math.pi / 6
        angle2 = angle + math.pi + math.pi / 6
        
        p1 = (arrow_end_x, arrow_end_y)
        p2 = (arrow_end_x + math.cos(angle1) * arrowhead_size, arrow_end_y + math.sin(angle1) * arrowhead_size)
        p3 = (arrow_end_x + math.cos(angle2) * arrowhead_size, arrow_end_y + math.sin(angle2) * arrowhead_size)
        
        pygame.draw.polygon(surface, (255, 0, 0), [p1, p2, p3])
    
    def get_client_color(self, client_state):
        """Get color for client based on team"""
        if not config.TEAM_MODE:
            return config.ALL_VS_ALL_COLOR if client_state.shots_remaining > 0 else (255, 0, 0)
        
        if client_state.team == 0:
            return config.TEAM_0_COLOR if client_state.shots_remaining > 0 else (100, 0, 0)
        elif client_state.team == 1:
            return config.TEAM_1_COLOR if client_state.shots_remaining > 0 else (100, 0, 0)
        else:
            return config.ALL_VS_ALL_COLOR if client_state.shots_remaining > 0 else (255, 0, 0)
    
    def render(self):
        """Render the game view"""
        if not self.game_state or not self.game_state.self:
            return
        
        self.screen.fill((30, 30, 30))
        
        player = self.game_state.self
        
        # Draw barriers
        for barrier in self.game_state.barriers:
            screen_x, screen_y = self.world_to_screen(barrier.x, barrier.y)
            screen_width = barrier.width
            screen_height = barrier.height
            
            # Only draw if on screen
            if (-screen_width < screen_x < config.WINDOW_WIDTH + screen_width and
                -screen_height < screen_y < config.WINDOW_HEIGHT + screen_height):
                pygame.draw.rect(self.screen, (100, 100, 100), 
                               (screen_x, screen_y, screen_width, screen_height))
                pygame.draw.rect(self.screen, (200, 200, 200), 
                               (screen_x, screen_y, screen_width, screen_height), 2)
        
        # Draw FOV
        self.draw_fov(self.screen, player.position.x, player.position.y, player.angle)
        
        # Draw other clients
        for other_client in self.game_state.other_clients:
            if not other_client.alive:
                continue
            
            screen_x, screen_y = self.world_to_screen(other_client.position.x, other_client.position.y)
            
            # Only draw if on screen
            if (-config.CLIENT_RADIUS * 2 < screen_x < config.WINDOW_WIDTH + config.CLIENT_RADIUS * 2 and
                -config.CLIENT_RADIUS * 2 < screen_y < config.WINDOW_HEIGHT + config.CLIENT_RADIUS * 2):
                
                color = self.get_client_color(other_client)
                pygame.draw.circle(self.screen, color, 
                                 (int(screen_x), int(screen_y)),
                                 config.CLIENT_RADIUS)
                pygame.draw.circle(self.screen, (255, 255, 255), 
                                 (int(screen_x), int(screen_y)),
                                 config.CLIENT_RADIUS, 2)
                
                # Draw direction arrow
                self.draw_direction_arrow(self.screen, other_client.position.x, 
                                        other_client.position.y, other_client.angle)
                
                # Draw name
                name_surface = self.small_font.render(other_client.name, True, (255, 255, 255))
                name_rect = name_surface.get_rect(center=(screen_x, screen_y - config.CLIENT_RADIUS - 15))
                self.screen.blit(name_surface, name_rect)
                
                # Draw shots remaining
                shots_text = f"{other_client.shots_remaining}"
                shots_surface = self.small_font.render(shots_text, True, (255, 255, 255))
                shots_rect = shots_surface.get_rect(center=(screen_x, screen_y + config.CLIENT_RADIUS + 10))
                self.screen.blit(shots_surface, shots_rect)
        
        # Draw player (self)
        screen_x, screen_y = self.world_to_screen(player.position.x, player.position.y)
        color = self.get_client_color(player)
        pygame.draw.circle(self.screen, color, 
                         (int(screen_x), int(screen_y)),
                         config.CLIENT_RADIUS)
        pygame.draw.circle(self.screen, (255, 255, 255), 
                         (int(screen_x), int(screen_y)),
                         config.CLIENT_RADIUS, 2)
        
        # Draw direction arrow for player
        self.draw_direction_arrow(self.screen, player.position.x, player.position.y, player.angle)
        
        # Draw player name
        name_surface = self.font.render(player.name + " (YOU)", True, (255, 255, 255))
        name_rect = name_surface.get_rect(center=(screen_x, screen_y - config.CLIENT_RADIUS - 20))
        self.screen.blit(name_surface, name_rect)
        
        # Draw crosshair at mouse position
        mouse_pos = pygame.mouse.get_pos()
        pygame.draw.circle(self.screen, (255, 255, 0), mouse_pos, 5, 1)
        pygame.draw.line(self.screen, (255, 255, 0), 
                        (mouse_pos[0] - 10, mouse_pos[1]), 
                        (mouse_pos[0] + 10, mouse_pos[1]), 1)
        pygame.draw.line(self.screen, (255, 255, 0), 
                        (mouse_pos[0], mouse_pos[1] - 10), 
                        (mouse_pos[0], mouse_pos[1] + 10), 1)
        
        # Hit feedback
        if time.time() - self.last_hit_time < self.hit_feedback_duration:
            overlay = pygame.Surface((config.WINDOW_WIDTH, config.WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((255, 0, 0, 100))
            self.screen.blit(overlay, (0, 0))
        
        # Draw health bar
        health_bar_width = 200
        health_bar_height = 20
        health_bar_x = 10
        health_bar_y = config.WINDOW_HEIGHT - 80
        
        # Background
        pygame.draw.rect(self.screen, (50, 50, 50), 
                        (health_bar_x, health_bar_y, health_bar_width, health_bar_height))
        
        # Health fill (shots remaining)
        health_percent = player.shots_remaining / config.MAX_SHOTS
        health_width = int(health_bar_width * health_percent)
        health_color = (0, 255, 0) if health_percent > 0.5 else (255, 255, 0) if health_percent > 0.25 else (255, 0, 0)
        pygame.draw.rect(self.screen, health_color, 
                        (health_bar_x, health_bar_y, health_width, health_bar_height))
        
        # Border
        pygame.draw.rect(self.screen, (255, 255, 255), 
                        (health_bar_x, health_bar_y, health_bar_width, health_bar_height), 2)
        
        # Health text
        health_text = f"Health: {player.shots_remaining}/{config.MAX_SHOTS}"
        health_surface = self.font.render(health_text, True, (255, 255, 255))
        self.screen.blit(health_surface, (health_bar_x, health_bar_y - 25))
        
        # Draw UI info
        info_text = [
            f"Name: {player.name}",
            f"Team: {self.team if self.team >= 0 else 'All vs All'}",
            f"Status: {'Alive' if player.alive else 'Dead'}",
            "",
            "Controls:",
            "WASD/Arrows: Move",
            "Space: Shoot",
            "Mouse: Aim",
            "ESC: Quit"
        ]
        
        y_offset = 10
        for text in info_text:
            if text:
                surface = self.small_font.render(text, True, (200, 200, 200))
                self.screen.blit(surface, (10, y_offset))
            y_offset += 20
        
        pygame.display.flip()
    
    def run(self):
        """Main game loop"""
        running = True
        
        print("Player client started!")
        print("Controls:")
        print("  WASD or Arrow Keys: Move")
        print("  Space: Shoot")
        print("  Mouse: Aim")
        print("  ESC: Quit")
        
        try:
            while running:
                # Handle events
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                    elif event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            running = False
                
                # Handle input
                self.handle_input()
                
                # Update game state
                current_time = time.time()
                if current_time - self.last_update_time >= self.update_interval:
                    if not self.update_game_state():
                        print("Lost connection to server")
                        running = False
                    self.last_update_time = current_time
                
                # Render
                self.render()
                
                self.clock.tick(60)
        
        except KeyboardInterrupt:
            pass
        finally:
            self.disconnect()
            pygame.quit()


def main():
    parser = argparse.ArgumentParser(description='Player GUI Client for Top-Down Shooter')
    parser.add_argument('--server', type=str, default='localhost:50051',
                       help='Server address (default: localhost:50051)')
    parser.add_argument('--name', type=str, default='Player',
                       help='Player name (default: Player)')
    args = parser.parse_args()
    
    client = PlayerClient(args.server, args.name)
    client.run()


if __name__ == "__main__":
    main()

