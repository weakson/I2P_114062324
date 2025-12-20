from __future__ import annotations
import pygame
import random
from enum import Enum
from dataclasses import dataclass
from typing import override

from .entity import Entity
from src.sprites import Sprite
from src.core import GameManager
from src.core.services import input_manager, scene_manager
from src.utils import GameSettings, Direction, Position, PositionCamera
from src.scenes.battle_scene import BattleScene


class EnemyTrainerClassification(Enum):
    STATIONARY = "stationary"

@dataclass
class IdleMovement:
    def update(self, enemy: "EnemyTrainer", dt: float) -> None:
        return

class EnemyTrainer(Entity):
    classification: EnemyTrainerClassification
    max_tiles: int | None
    _movement: IdleMovement
    warning_sign: Sprite
    detected: bool
    los_direction: Direction

    @override
    def __init__(
        self,
        x: float,
        y: float,
        game_manager: GameManager,
        classification: EnemyTrainerClassification = EnemyTrainerClassification.STATIONARY,
        max_tiles: int | None = 2,
        facing: Direction | None = None,
    ) -> None:
        super().__init__(x, y, game_manager, "enemy_trainer")
        self.classification = classification
        self.max_tiles = max_tiles
        if classification == EnemyTrainerClassification.STATIONARY:
            self._movement = IdleMovement()
            if facing is None:
                raise ValueError("Idle EnemyTrainer requires a 'facing' Direction at instantiation")
            self._set_direction(facing)
        else:
            raise ValueError("Invalid classification")
        self.warning_sign = Sprite("exclamation.png", (GameSettings.TILE_SIZE // 2, GameSettings.TILE_SIZE // 2))
        self.warning_sign.update_pos(Position(x + GameSettings.TILE_SIZE // 4, y - GameSettings.TILE_SIZE // 2))
        self.detected = False

    @override
    def update(self, dt: float) -> None:
        self._movement.update(self, dt)
        self._has_los_to_player()
        if self.detected and input_manager.key_pressed(pygame.K_SPACE):
            enemy_data = self._generate_enemy_data()
            scene_manager.register_scene("battle", BattleScene(self.game_manager, enemy_data, "battle"))
            scene_manager.change_scene("battle")
        self.animation.update_pos(self.position)

    @override
    def draw(self, screen: pygame.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)
        if self.detected:
            self.warning_sign.draw(screen, camera)
        if GameSettings.DRAW_HITBOXES:
            los_rect = self._get_los_rect()
            if los_rect is not None:
                pygame.draw.rect(screen, (255, 255, 0), camera.transform_rect(los_rect), 1)

    def _set_direction(self, direction: Direction) -> None:
        self.direction = direction
        if direction == Direction.RIGHT:
            self.animation.switch("right")
        elif direction == Direction.LEFT:
            self.animation.switch("left")
        elif direction == Direction.DOWN:
            self.animation.switch("down")
        else:
            self.animation.switch("up")
        self.los_direction = self.direction

    def _get_los_rect(self) -> pygame.Rect | None:
        '''
        TODO: Create hitbox to detect line of sight of the enemies towards the player
        '''

        tx = int (self.position.x)
        ty = int (self.position.y)
        ts = GameSettings.TILE_SIZE

        if self.los_direction == Direction.RIGHT:
            return pygame.Rect(tx + ts, ty, ts * (self.max_tiles or 0), ts)
        if self.los_direction == Direction.LEFT:
            return pygame.Rect(tx - ts * self.max_tiles, ty, ts * self.max_tiles, ts)
        if self.los_direction == Direction.DOWN:
            return pygame.Rect(tx, ty + ts, ts, ts * self.max_tiles)
        if self.los_direction == Direction.UP:
            return pygame.Rect(tx, ty - ts * self.max_tiles, ts, ts * self.max_tiles)

        return None

    def _has_los_to_player(self) -> None:
        player = self.game_manager.player
        if player is None:
            self.detected = False
            return
        los_rect = self._get_los_rect()
        if los_rect is None:
            self.detected = False
            return
        '''
        TODO: Implement line of sight detection
        If it's detected, set self.detected to True
        '''
        player_rect = pygame.Rect(int(player.position.x), int(player.position.y), GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)

        self.detected = los_rect.colliderect(player_rect)

    @classmethod
    @override
    def from_dict(cls, data: dict, game_manager: GameManager) -> "EnemyTrainer":
        classification = EnemyTrainerClassification(data.get("classification", "stationary"))
        max_tiles = data.get("max_tiles")
        facing_val = data.get("facing")
        facing: Direction | None = None
        if facing_val is not None:
            if isinstance(facing_val, str):
                facing = Direction[facing_val]
            elif isinstance(facing_val, Direction):
                facing = facing_val
        if facing is None and classification == EnemyTrainerClassification.STATIONARY:
            facing = Direction.DOWN
        return cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
            classification,
            max_tiles,
            facing,
        )

    def _generate_enemy_data(self) -> dict:
        # generate a simple trainer with 1 random monster (moderate stats, menusprite1..16)
        names = [
            "Chilizard", "Voltki", "Aquon", "Floria", "Glimmer", "Drakle", "Boulder",
            "Shade", "Fang", "Breeze", "Spark", "Muddo", "Icy", "Blaze", "Ripple", "Stone"
        ]
        props = ["fire", "water", "grass", "electric", "ghost", "dragon"]
        name = random.choice(names)
        prop = random.choice(props)
        level = random.randint(2, 8)
        atk = random.randint(15, 40)
        max_hp = random.randint(60, 140)
        hp = max_hp
        sprite_idx = random.randint(1, 16)
        sprite_path = f"menu_sprites/menusprite{sprite_idx}.png"
        mon = {
            "name": name,
            "evo": 1,
            "atk": atk,
            "hp": hp,
            "max_hp": max_hp,
            "level": level,
            "prop": prop,
            "sprite_path": sprite_path,
        }
        return {"trainer_name": "Enemy Trainer", "monsters": [mon]}

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        return base