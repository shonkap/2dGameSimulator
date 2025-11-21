"""
Core game logic for the top-down shooter
"""
import math
import uuid
import time
from typing import Dict, List, Tuple, Optional
import config


class Point:
    def __init__(self, x: float, y: float):
        self.x = x
        self.y = y
    
    def distance_to(self, other: 'Point') -> float:
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)
    
    def angle_to(self, other: 'Point') -> float:
        return math.atan2(other.y - self.y, other.x - self.x)


class Barrier:
    def __init__(self, x: float, y: float, width: float, height: float):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
    
    def get_rect(self) -> Tuple[float, float, float, float]:
        return (self.x, self.y, self.width, self.height)
    
    def point_inside(self, point: Point) -> bool:
        return (self.x <= point.x <= self.x + self.width and
                self.y <= point.y <= self.y + self.height)
    
    def collides_with_circle(self, center: Point, radius: float) -> bool:
        # Find closest point on rectangle to circle center
        closest_x = max(self.x, min(center.x, self.x + self.width))
        closest_y = max(self.y, min(center.y, self.y + self.height))
        
        # Check if distance is less than radius
        dist = math.sqrt((center.x - closest_x)**2 + (center.y - closest_y)**2)
        return dist < radius


class Client:
    def __init__(self, client_id: str, name: str, x: float, y: float, team: int = -1):
        self.client_id = client_id
        self.name = name
        self.position = Point(x, y)
        self.angle = 0.0  # radians
        self.velocity_x = 0.0
        self.velocity_y = 0.0
        self.shots_remaining = config.MAX_SHOTS
        self.alive = True
        self.last_shot_time = 0.0
        self.shot_cooldown = 0.1  # seconds between shots
        self.colliding_with = []  # list of client_ids this client is colliding with
        self.hit_enemy = False
        self.killed_enemy = False
        self.hit_enemy_name = ""
        self.team = team  # -1 for all vs all, 0 or 1 for teams
    
    def is_enemy(self, other: 'Client') -> bool:
        """Check if another client is an enemy"""
        if not config.TEAM_MODE:
            # All vs all mode - everyone is an enemy
            return True
        # Team mode - only different teams are enemies
        return self.team != other.team and self.team != -1 and other.team != -1
    
    def update(self, dt: float, move_x: float, move_y: float, look_angle: float, shoot: bool,
               barriers: List[Barrier], other_clients: Dict[str, 'Client']):
        """Update client state"""
        if not self.alive:
            return
        
        # Update angle
        self.angle = look_angle
        
        # Update velocity based on input
        target_velocity_x = move_x * config.MAX_SPEED
        target_velocity_y = move_y * config.MAX_SPEED
        
        # Accelerate/decelerate towards target velocity
        if abs(target_velocity_x - self.velocity_x) < config.ACCELERATION * dt:
            self.velocity_x = target_velocity_x
        else:
            if target_velocity_x > self.velocity_x:
                self.velocity_x += config.ACCELERATION * dt
            else:
                self.velocity_x -= config.DECELERATION * dt
        
        if abs(target_velocity_y - self.velocity_y) < config.ACCELERATION * dt:
            self.velocity_y = target_velocity_y
        else:
            if target_velocity_y > self.velocity_y:
                self.velocity_y += config.ACCELERATION * dt
            else:
                self.velocity_y -= config.DECELERATION * dt
        
        # Clamp velocity to max speed
        speed = math.sqrt(self.velocity_x**2 + self.velocity_y**2)
        if speed > config.MAX_SPEED:
            self.velocity_x = (self.velocity_x / speed) * config.MAX_SPEED
            self.velocity_y = (self.velocity_y / speed) * config.MAX_SPEED
        
        # Calculate new position
        new_x = self.position.x + self.velocity_x * dt
        new_y = self.position.y + self.velocity_y * dt
        new_position = Point(new_x, new_y)
        
        # Check collision with barriers
        can_move = True
        if any(barrier.collides_with_circle(new_position, config.CLIENT_RADIUS) for barrier in barriers):
            can_move = False
        
        # Check collision with other clients
        self.colliding_with = []
        for other_id, other_client in other_clients.items():
            if other_id != self.client_id and other_client.alive:
                dist = new_position.distance_to(other_client.position)
                if dist < config.CLIENT_RADIUS * 2:
                    can_move = False
                    self.colliding_with.append(other_id)
        
        # Update position if no collision
        if can_move:
            self.position = new_position
            # Keep within bounds
            self.position.x = max(config.CLIENT_RADIUS, min(config.WINDOW_WIDTH - config.CLIENT_RADIUS, self.position.x))
            self.position.y = max(config.CLIENT_RADIUS, min(config.WINDOW_HEIGHT - config.CLIENT_RADIUS, self.position.y))
        
        # Handle shooting
        current_time = time.time()
        if shoot and self.shots_remaining > 0 and current_time - self.last_shot_time >= self.shot_cooldown:
            # Shooting doesn't reduce your own shots - only getting hit does
            self.last_shot_time = current_time
            
            # Bullet travels along the aim angle
            shot_end = Point(
                self.position.x + math.cos(self.angle) * config.SHOT_RANGE,
                self.position.y + math.sin(self.angle) * config.SHOT_RANGE
            )
            
            # Find all potential targets (enemy clients) sorted by distance
            potential_targets = []
            for other_id, other_client in other_clients.items():
                if other_id != self.client_id and other_client.alive and self.is_enemy(other_client):
                    dist = self.position.distance_to(other_client.position)
                    if dist <= config.SHOT_RANGE:
                        potential_targets.append((dist, other_client))
            
            # Sort by distance (closest first)
            potential_targets.sort(key=lambda x: x[0])
            
            # Check barriers first - bullets stop at barriers
            closest_barrier_hit = None
            closest_barrier_dist = config.SHOT_RANGE + 1
            
            for barrier in barriers:
                # Check if bullet line intersects barrier
                if self._line_intersects_rect(self.position, shot_end, barrier):
                    # Find closest point on barrier to shooter (approximate distance)
                    barrier_center = Point(barrier.x + barrier.width / 2, barrier.y + barrier.height / 2)
                    # Project barrier center onto shot line to get distance
                    dx = shot_end.x - self.position.x
                    dy = shot_end.y - self.position.y
                    line_len = math.sqrt(dx*dx + dy*dy)
                    if line_len > 0:
                        to_barrier_x = barrier_center.x - self.position.x
                        to_barrier_y = barrier_center.y - self.position.y
                        t = (to_barrier_x * dx + to_barrier_y * dy) / (line_len * line_len)
                        t = max(0, min(1, t))  # Clamp to [0, 1]
                        dist_along_line = t * line_len
                        
                        if dist_along_line < closest_barrier_dist:
                            closest_barrier_dist = dist_along_line
                            closest_barrier_hit = barrier
            
            # Check clients - bullets stop at first hit
            hit_client = None
            hit_client_dist = config.SHOT_RANGE + 1
            
            for dist, other_client in potential_targets:
                # Check if bullet trajectory line intersects the target's circle
                # Calculate distance from target center to the shot line
                dx = shot_end.x - self.position.x
                dy = shot_end.y - self.position.y
                line_len = math.sqrt(dx*dx + dy*dy)
                
                if line_len > 0:
                    # Vector from shooter to target
                    to_target_x = other_client.position.x - self.position.x
                    to_target_y = other_client.position.y - self.position.y
                    
                    # Project target center onto shot line to find closest point on line
                    t = (to_target_x * dx + to_target_y * dy) / (line_len * line_len)
                    
                    # Check if the closest point on the line is within the line segment (0 < t <= 1)
                    # and in front of the shooter
                    if 0 < t <= 1:
                        # Point on line closest to target center
                        proj_x = self.position.x + t * dx
                        proj_y = self.position.y + t * dy
                        
                        # Distance from target center to the bullet line
                        dist_to_line = math.sqrt((other_client.position.x - proj_x)**2 + 
                                                (other_client.position.y - proj_y)**2)
                        
                        # Check if the line intersects the target's circle
                        # The line touches the circle if distance to line is <= circle radius
                        if dist_to_line <= config.CLIENT_RADIUS:
                            # Check if there's a barrier blocking the shot
                            blocked = False
                            if closest_barrier_hit and closest_barrier_dist < dist:
                                blocked = True
                            else:
                                # Check all barriers
                                for barrier in barriers:
                                    if self._line_intersects_rect(self.position, other_client.position, barrier):
                                        # Check if barrier is closer than target
                                        barrier_dist = min(
                                            self.position.distance_to(Point(barrier.x, barrier.y)),
                                            self.position.distance_to(Point(barrier.x + barrier.width, barrier.y)),
                                            self.position.distance_to(Point(barrier.x + barrier.width, barrier.y + barrier.height)),
                                            self.position.distance_to(Point(barrier.x, barrier.y + barrier.height))
                                        )
                                        if barrier_dist < dist:
                                            blocked = True
                                            break
                            
                            if not blocked:
                                hit_client = other_client
                                hit_client_dist = dist
                                break  # Bullet stops at first hit
            
            # Process hit
            if hit_client:
                # Hit! Reduce the target's shots (their health)
                hit_client.shots_remaining -= 1
                if hit_client.shots_remaining <= 0:
                    hit_client.alive = False
                    self.killed_enemy = True
                    self.hit_enemy_name = hit_client.name
                else:
                    self.hit_enemy = True
                    self.hit_enemy_name = hit_client.name
        
        # Check if this client should die
        if self.shots_remaining <= 0:
            self.alive = False
    
    def _point_in_fov(self, point: Point) -> bool:
        """Check if a point is within this client's field of view"""
        dist = self.position.distance_to(point)
        if dist > config.FOV_DISTANCE:
            return False
        
        angle_to_point = self.position.angle_to(point)
        angle_diff = abs(self.angle - angle_to_point)
        if angle_diff > math.pi:
            angle_diff = 2 * math.pi - angle_diff
        
        return angle_diff <= math.radians(config.FOV_ANGLE / 2)
    
    def _line_intersects_rect(self, p1: Point, p2: Point, barrier: Barrier) -> bool:
        """Check if line segment intersects rectangle"""
        # Check if line intersects any edge of the rectangle
        rect_points = [
            Point(barrier.x, barrier.y),
            Point(barrier.x + barrier.width, barrier.y),
            Point(barrier.x + barrier.width, barrier.y + barrier.height),
            Point(barrier.x, barrier.y + barrier.height)
        ]
        
        for i in range(4):
            p3 = rect_points[i]
            p4 = rect_points[(i + 1) % 4]
            if self._line_segments_intersect(p1, p2, p3, p4):
                return True
        
        return False
    
    def _line_segments_intersect(self, p1: Point, p2: Point, p3: Point, p4: Point) -> bool:
        """Check if two line segments intersect"""
        def ccw(A, B, C):
            return (C.y - A.y) * (B.x - A.x) > (B.y - A.y) * (C.x - A.x)
        
        return ccw(p1, p3, p4) != ccw(p2, p3, p4) and ccw(p1, p2, p3) != ccw(p1, p2, p4)
    
    def get_visible_clients(self, other_clients: Dict[str, 'Client'], barriers: List[Barrier]) -> List['Client']:
        """Get list of clients visible to this client (in FOV and not blocked by barriers)"""
        visible = []
        for other_id, other_client in other_clients.items():
            if other_id != self.client_id and other_client.alive:
                if self._point_in_fov(other_client.position):
                    # Check line of sight - make sure no barriers block the view
                    has_los = True
                    for barrier in barriers:
                        if self._line_intersects_rect(self.position, other_client.position, barrier):
                            has_los = False
                            break
                    if has_los:
                        visible.append(other_client)
        return visible
    
    def get_visible_barriers(self, barriers: List[Barrier]) -> List[Barrier]:
        """Get list of barriers visible to this client (clipped to FOV and not blocked by other barriers)"""
        visible = []
        
        for barrier in barriers:
            # First check if barrier is in FOV at all
            corners = [
                Point(barrier.x, barrier.y),
                Point(barrier.x + barrier.width, barrier.y),
                Point(barrier.x + barrier.width, barrier.y + barrier.height),
                Point(barrier.x, barrier.y + barrier.height)
            ]
            
            # Check if any corner is in FOV
            any_corner_in_fov = any(self._point_in_fov(corner) for corner in corners)
            
            # Also check if barrier edges intersect FOV cone
            fov_half_angle = math.radians(config.FOV_ANGLE / 2)
            fov_angle1 = self.angle - fov_half_angle
            fov_angle2 = self.angle + fov_half_angle
            fov_end1 = Point(
                self.position.x + math.cos(fov_angle1) * config.FOV_DISTANCE,
                self.position.y + math.sin(fov_angle1) * config.FOV_DISTANCE
            )
            fov_end2 = Point(
                self.position.x + math.cos(fov_angle2) * config.FOV_DISTANCE,
                self.position.y + math.sin(fov_angle2) * config.FOV_DISTANCE
            )
            
            barrier_edges = [
                (corners[0], corners[1]),  # top
                (corners[1], corners[2]),  # right
                (corners[2], corners[3]),  # bottom
                (corners[3], corners[0]),  # left
            ]
            
            intersects_fov = any_corner_in_fov
            if not intersects_fov:
                for edge_start, edge_end in barrier_edges:
                    if (self._line_segments_intersect(self.position, fov_end1, edge_start, edge_end) or
                        self._line_segments_intersect(self.position, fov_end2, edge_start, edge_end)):
                        intersects_fov = True
                        break
            
            if not intersects_fov:
                continue
            
            # If barrier is in FOV, show it (simplified - always show barriers in FOV)
            # We'll clip to FOV but not worry about other barriers blocking it
            # (barriers should always be visible if in FOV)
            visible_points = []
            num_samples = 20  # Higher sampling for better accuracy
            
            # Sample along all four edges - just check if in FOV
            for i in range(num_samples + 1):
                t = i / num_samples
                
                # Top edge (left to right)
                p = Point(barrier.x + t * barrier.width, barrier.y)
                if self._point_in_fov(p):
                    visible_points.append(p)
                
                # Bottom edge (left to right)
                p = Point(barrier.x + t * barrier.width, barrier.y + barrier.height)
                if self._point_in_fov(p):
                    visible_points.append(p)
                
                # Left edge (top to bottom)
                p = Point(barrier.x, barrier.y + t * barrier.height)
                if self._point_in_fov(p):
                    visible_points.append(p)
                
                # Right edge (top to bottom)
                p = Point(barrier.x + barrier.width, barrier.y + t * barrier.height)
                if self._point_in_fov(p):
                    visible_points.append(p)
            
            # Also check corners
            for corner in corners:
                if self._point_in_fov(corner):
                    visible_points.append(corner)
            
            if visible_points:
                # Calculate bounding box of visible points, clipped to barrier bounds
                vis_min_x = max(barrier.x, min(p.x for p in visible_points))
                vis_max_x = min(barrier.x + barrier.width, max(p.x for p in visible_points))
                vis_min_y = max(barrier.y, min(p.y for p in visible_points))
                vis_max_y = min(barrier.y + barrier.height, max(p.y for p in visible_points))
                
                clipped_x = vis_min_x
                clipped_y = vis_min_y
                clipped_width = vis_max_x - vis_min_x
                clipped_height = vis_max_y - vis_min_y
                
                # Only add if the clipped barrier has positive dimensions
                if clipped_width > 0 and clipped_height > 0:
                    visible.append(Barrier(clipped_x, clipped_y, clipped_width, clipped_height))
            else:
                # If no points sampled are in FOV, but barrier intersects FOV, show the whole barrier
                # This handles edge cases where sampling might miss parts
                visible.append(barrier)
        
        return visible


class Game:
    def __init__(self):
        self.clients: Dict[str, Client] = {}
        self.barriers: List[Barrier] = []
        self.last_update_time = time.time()
        # Track team sizes for balancing
        self.team_0_count = 0
        self.team_1_count = 0
    
    def add_client(self, name: str, x: float = None, y: float = None) -> Tuple[str, int]:
        """Add a new client to the game. Returns (client_id, team)"""
        client_id = str(uuid.uuid4())
        
        # If position not specified, find a random spawn location
        if x is None or y is None:
            import random
            max_attempts = 100
            for attempt in range(max_attempts):
                # Random position with margin from edges
                margin = config.CLIENT_RADIUS + config.SPAWN_BUFFER_DISTANCE
                x = random.uniform(margin, config.WINDOW_WIDTH - margin)
                y = random.uniform(margin, config.WINDOW_HEIGHT - margin)
                
                # Check if this position is too close to any existing client
                spawn_point = Point(x, y)
                too_close = False
                for existing_client in self.clients.values():
                    dist = spawn_point.distance_to(existing_client.position)
                    min_dist = config.CLIENT_RADIUS * 2 + config.SPAWN_BUFFER_DISTANCE
                    if dist < min_dist:
                        too_close = True
                        break
                
                # Check if position collides with barriers
                if not too_close:
                    for barrier in self.barriers:
                        if barrier.collides_with_circle(spawn_point, config.CLIENT_RADIUS):
                            too_close = True
                            break
                
                if not too_close:
                    break
            
            # If we couldn't find a good spot after max attempts, use center as fallback
            if attempt == max_attempts - 1:
                x = config.WINDOW_WIDTH / 2
                y = config.WINDOW_HEIGHT / 2
        
        # Assign team
        if config.TEAM_MODE:
            # Balance teams - assign to smaller team
            if self.team_0_count <= self.team_1_count:
                team = 0
                self.team_0_count += 1
            else:
                team = 1
                self.team_1_count += 1
        else:
            # All vs all mode
            team = -1
        
        self.clients[client_id] = Client(client_id, name, x, y, team)
        return client_id, team
    
    def remove_client(self, client_id: str):
        """Remove a client from the game"""
        if client_id in self.clients:
            client = self.clients[client_id]
            # Update team counts
            if config.TEAM_MODE and client.team >= 0:
                if client.team == 0:
                    self.team_0_count -= 1
                elif client.team == 1:
                    self.team_1_count -= 1
            del self.clients[client_id]
    
    def add_barrier(self, x: float, y: float, width: float, height: float):
        """Add a barrier to the game"""
        self.barriers.append(Barrier(x, y, width, height))
    
    def remove_barrier(self, index: int):
        """Remove a barrier by index"""
        if 0 <= index < len(self.barriers):
            del self.barriers[index]
    
    def update(self, dt: float):
        """Update game state"""
        # Reset hit flags
        for client in self.clients.values():
            client.hit_enemy = False
            client.killed_enemy = False
            client.hit_enemy_name = ""
        
        # Update all clients
        for client in self.clients.values():
            # Get action for this client (will be set by gRPC handler)
            # For now, we'll need to store actions per client
            if hasattr(client, 'pending_action') and client.pending_action is not None:
                action = client.pending_action
                client.update(
                    dt,
                    action.get('move_x', 0),
                    action.get('move_y', 0),
                    action.get('look_angle', client.angle),
                    action.get('shoot', False),
                    self.barriers,
                    self.clients
                )
                client.pending_action = None
            else:
                # No action received, update with no movement (client maintains current angle)
                client.update(
                    dt,
                    0,  # no movement
                    0,  # no movement
                    client.angle,  # maintain current angle
                    False,  # don't shoot
                    self.barriers,
                    self.clients
                )
    
    def set_client_action(self, client_id: str, move_x: float, move_y: float, look_angle: float, shoot: bool):
        """Set action for a client (called by gRPC handler)"""
        if client_id in self.clients:
            self.clients[client_id].pending_action = {
                'move_x': move_x,
                'move_y': move_y,
                'look_angle': look_angle,
                'shoot': shoot
            }
    
    def save_scenario(self, filename: str):
        """Save current scenario (barriers) to file"""
        import json
        data = {
            'barriers': [
                {
                    'x': b.x,
                    'y': b.y,
                    'width': b.width,
                    'height': b.height
                }
                for b in self.barriers
            ]
        }
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
    
    def load_scenario(self, filename: str):
        """Load scenario (barriers) from file"""
        import json
        try:
            with open(filename, 'r') as f:
                data = json.load(f)
            self.barriers = [
                Barrier(b['x'], b['y'], b['width'], b['height'])
                for b in data.get('barriers', [])
            ]
            return True
        except Exception as e:
            print(f"Error loading scenario: {e}")
            return False

