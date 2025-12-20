from __future__ import annotations
import pygame as pg
from src.utils import Position, PositionCamera, GameSettings
from src.sprites import Animation


class RemotePlayer:
    """Lightweight remote player representation for rendering and smoothing.

    This is intentionally minimal and does not integrate with GameManager.
    """
    id: int
    position: Position
    target_position: Position
    animation: Animation

    def __init__(self, id: int, x: float, y: float) -> None:
        self.id = id
        self.position = Position(x, y)
        self.target_position = self.position.copy()
        # Reuse the default character sprite used by Entity
        self.animation = Animation(
            "character/ow1.png", ["down", "left", "right", "up"], 4,
            (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)
        )
        self.animation.update_pos(self.position)

    def update(self, dt: float) -> None:
        # Simple linear interpolation smoothing
        alpha = 10.0
        t = max(0.0, min(1.0, alpha * dt))
        dx = self.target_position.x - self.position.x
        dy = self.target_position.y - self.position.y
        self.position.x += dx * t
        self.position.y += dy * t
        self.animation.update_pos(self.position)
        if dx > 0:
            self.animation.switch ("right")
        elif dx < 0:
            self.animation.switch ("left")
        elif dy > 0:
            self.animation.switch ("down")
        elif dy < 0:
            self.animation.switch ("up")
        self.animation.update(dt)

    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        self.animation.draw(screen, camera)
