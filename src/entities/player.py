from __future__ import annotations
import pygame as pg
import random
from .entity import Entity
from src.scenes.battle_scene import BattleScene
from src.core.services import input_manager, scene_manager
from src.utils import Position, PositionCamera, GameSettings, Logger
from src.core import GameManager
import math
from typing import override

class Player(Entity):
    speed: float = 0.1 * GameSettings.TILE_SIZE
    game_manager: GameManager

    def __init__(self, x: float, y: float, game_manager: GameManager) -> None:
        super().__init__(x, y, game_manager)
        self.in_bush = False

    @override
    def update(self, dt: float) -> None:
        dis = Position(0, 0)
        # dis = self.position

        '''
        [TODO HACKATHON 2]
        Calculate the distance change, and then normalize the distance
        
        [TODO HACKATHON 4]
        Check if there is collision, if so try to make the movement smooth
        Hint #1 : use entity.py _snap_to_grid function or create a similar function
        Hint #2 : Beware of glitchy teleportation, you must do
                    1. Update X
                    2. If collide, snap to grid
                    3. Update Y
                    4. If collide, snap to grid
                  instead of update both x, y, then snap to grid
        
        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            dis.x -= ...
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            dis.x += ...
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            dis.y -= ...
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            dis.y += ...
        
        self.position = ...
        '''
        if input_manager.key_down(pg.K_LEFT) or input_manager.key_down(pg.K_a):
            self.animation.switch ("left")
            dis.x -= 1
        if input_manager.key_down(pg.K_RIGHT) or input_manager.key_down(pg.K_d):
            self.animation.switch ("right")
            dis.x += 1
        if input_manager.key_down(pg.K_UP) or input_manager.key_down(pg.K_w):
            self.animation.switch ("up")
            dis.y -= 1
        if input_manager.key_down(pg.K_DOWN) or input_manager.key_down(pg.K_s):
            self.animation.switch ("down")
            dis.y += 1
        if dis.x and dis.y:
            dis.x /= 1.414
            dis.y /= 1.414

        dis.x *= self.speed
        dis.y *= self.speed

        TS = GameSettings.TILE_SIZE
        tmpx = pg.Rect (self.position.x + dis.x, self.position.y, TS, TS)
        tmpy = pg.Rect (self.position.x, self.position.y + dis.y, TS, TS)

        self.position.x += dis.x
        self.position.y += dis.y

        if self.game_manager.check_collision (tmpx):
            self.position.x = self._snap_to_grid (self.position.x)
        if self.game_manager.check_collision (tmpy):
            self.position.y = self._snap_to_grid (self.position.y)
        if self.game_manager.check_bush (pg.Rect (self.position.x, self.position.y, TS, TS)) and input_manager.key_down(pg.K_SPACE):
            if not self.in_bush:
                self.in_bush = True
                enemy_data = self._generate_wild_data()
                scene_manager.register_scene("battle", BattleScene(self.game_manager, enemy_data, "catch"))
                scene_manager.change_scene("battle")
        else:
            self.in_bush = False

        # Check teleportation
        tp = self.game_manager.current_map.check_teleport(self.position)
        if tp:
            self.game_manager.switch_map(tp.destination)
                
        super().update(dt)

    @override
    def draw(self, screen: pg.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)
        
    @override
    def to_dict(self) -> dict[str, object]:
        return super().to_dict()
    
    @classmethod
    @override
    def from_dict(cls, data: dict[str, object], game_manager: GameManager) -> Player:
        return cls(data["x"] * GameSettings.TILE_SIZE, data["y"] * GameSettings.TILE_SIZE, game_manager)

    @property
    @override
    def camera(self) -> PositionCamera:
        '''
        [TODO HACKATHON 3]
        Implement the correct algorithm of player camera
        '''
        return PositionCamera(int(self.position.x) - (GameSettings.SCREEN_WIDTH - GameSettings.TILE_SIZE >> 1), int(self.position.y) - (GameSettings.SCREEN_HEIGHT - GameSettings.TILE_SIZE >> 1))

    def _generate_wild_data(self) -> dict:
        # generate a single wild monster with reasonable stats and random sprite
        names = ["Flick", "Mossy", "Pebble", "Flareon", "Aqua", "Volt", "Gloom", "Draco", "Bite", "Ripple", "Sparky", "Blip"]
        props = ["fire", "water", "grass", "electric", "ghost", "dragon"]
        name = random.choice(names)
        prop = random.choice(props)
        level = random.randint(1, 6)
        atk = random.randint(10, 30)
        max_hp = random.randint(40, 120)
        hp = max_hp
        sprite_idx = random.randint(1, 16)
        sprite_path = f"menu_sprites/menusprite{sprite_idx}.png"
        mon = {
            "name": name,
            "hp": hp,
            "max_hp": max_hp,
            "level": level,
            "atk": atk,
            "prop": prop,
            "sprite_path": sprite_path,
        }
        return {"trainer_name": "Wild", "monsters": [mon]}
