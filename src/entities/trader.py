from __future__ import annotations
import pygame
from enum import Enum
from dataclasses import dataclass
from typing import override

from src.interface.components import Button
from .entity import Entity
from src.sprites import Sprite
from src.core import GameManager
from src.core.services import input_manager, scene_manager
from src.utils import GameSettings, Direction, Position, PositionCamera

class TraderClassification(Enum):
    STATIONARY = "stationary"

@dataclass
class IdleMovement:
    def update(self, trader: "Trader", dt: float) -> None:
        return

class Trader(Entity):
    classification: TraderClassification
    max_tiles: int | None
    _movement: IdleMovement
    warning_sign: Sprite
    trader_detected: bool
    los_direction: Direction

    @override
    def __init__(
        self,
        x: float,
        y: float,
        game_manager: GameManager,
        classification: TraderClassification = TraderClassification.STATIONARY,
        max_tiles: int | None = 2,
        facing: Direction | None = None,
    ) -> None:
        super().__init__(x, y, game_manager, "trader")
        self.classification = classification
        self.max_tiles = max_tiles
        if classification == TraderClassification.STATIONARY:
            self._movement = IdleMovement()
            if facing is None:
                raise ValueError("Idle Trader requires a 'facing' Direction at instantiation")
            self._set_direction(facing)
        else:
            raise ValueError("Invalid classification")
        self.warning_sign = Sprite("ingame_ui/coin.png", (GameSettings.TILE_SIZE // 2, GameSettings.TILE_SIZE // 2))
        self.warning_sign.update_pos(Position(x + GameSettings.TILE_SIZE // 4, y - GameSettings.TILE_SIZE // 2))
        self.trader_detected = False
        self.game_manager = game_manager
        self.show_overlay = ""
        self.buy_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            500, 200, 120, 50,
            lambda: setattr (self, 'show_overlay', "buy")
        )
        self.sell_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            660, 200, 120, 50,
            lambda: setattr (self, 'show_overlay', "sell")
        )
        self.shop_button = Button(
            "UI/button_shop.png", "UI/button_shop_hover.png",
            900, 300, 75, 75,
            self._shopping
        )
    
    def _shopping (self) -> None:
        if self.show_overlay == "buy":
            if self.game_manager.bag._items_data[1]["count"] > 10:
                self.game_manager.bag._items_data[1]["count"] -= 10
                self.game_manager.bag._items_data[0]["count"] += 1
        elif self.show_overlay == "sell":
            if self.game_manager.bag._monsters_data:
                self.game_manager.bag._monsters_data.pop()
                self.game_manager.bag._items_data[1]["count"] += 200

    @override
    def update(self, dt: float) -> None:

        self.buy_button.update(dt)
        self.sell_button.update(dt)
        self.shop_button.update(dt)

        self._movement.update(self, dt)
        self._trader_los_to_player()
        if self.trader_detected and input_manager.key_pressed(pygame.K_SPACE):
            self.show_overlay = "buy"
        if input_manager.key_pressed (pygame.K_ESCAPE):
            self.show_overlay = ""
        self.animation.update_pos(self.position)

    @override
    def draw(self, screen: pygame.Surface, camera: PositionCamera) -> None:
        super().draw(screen, camera)
        if self.trader_detected:
            self.warning_sign.draw(screen, camera)
        if GameSettings.DRAW_HITBOXES:
            los_rect = self._trader_rect()
            if los_rect is not None:
                pygame.draw.rect(screen, (0, 255, 0), camera.transform_rect(los_rect), 1)

        if self.show_overlay != "":
            overlay_surface = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
            overlay_surface.fill((0, 0, 0, 128))
            screen.blit(overlay_surface, (0, 0))

            overlay_rect = Sprite ("UI/raw/UI_Flat_FrameMarker03a.png", (800, 500))
            screen.blit (overlay_rect.image, (240, 135))

            under_line = Sprite ("UI/raw/UI_Flat_BarFill01g.png", (800, 15))
            screen.blit (under_line.image, (240, 635))

            font = pygame.font.Font("assets/fonts/Minecraft.ttf", 20)

            self.buy_button.draw(screen)
            screen.blit (font.render("Buy", True, (0,0,0)), (540, 215))
            self.sell_button.draw(screen)
            screen.blit (font.render("Sell", True, (0,0,0)), (700, 215))

            self.shop_button.draw(screen)

            block = Sprite ("UI/raw/UI_Flat_Banner03a.png", (600, 75))
            screen.blit (block.image, (280, 300))
            screen.blit (font.render(f"Coins: {self.game_manager.bag._items_data[1]['count']}", True, (255,255,0)), (600, 160))

            if self.show_overlay == "buy":
                screen.blit (font.render("Buy Potion cost 10 Coins", True, (0,0,0)), (320, 320))
            elif self.show_overlay == "sell":
                screen.blit (font.render("Sell Monster get 200 Coins", True, (0,0,0)), (320, 320))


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

    def _trader_rect(self) -> pygame.Rect | None:
        '''
        TODO: Create hitbox to detect line of sight of the enemies towards the player
        '''

        tx = int (self.position.x)
        ty = int (self.position.y)
        ts = GameSettings.TILE_SIZE

        if self.los_direction == Direction.RIGHT:
            return pygame.Rect(tx + ts, ty, ts * self.max_tile, ts)
        if self.los_direction == Direction.LEFT:
            return pygame.Rect(tx - ts * self.max_tiles, ty, ts * self.max_tiles, ts)
        if self.los_direction == Direction.DOWN:
            return pygame.Rect(tx, ty + ts, ts, ts * self.max_tiles)
        if self.los_direction == Direction.UP:
            return pygame.Rect(tx, ty - ts * self.max_tiles, ts, ts * self.max_tiles)

        return None

    def _trader_los_to_player(self) -> None:
        player = self.game_manager.player
        if player is None:
            self.trader_detected = False
            return
        trader_los_rect = self._trader_rect()
        if trader_los_rect is None:
            self.trader_detected = False
            return
        '''
        TODO: Implement line of sight detection
        If it's trader_detected, set self.trader_detected to True
        '''
        player_rect = pygame.Rect(int(player.position.x), int(player.position.y), GameSettings.TILE_SIZE, GameSettings.TILE_SIZE)

        self.trader_detected = trader_los_rect.colliderect(player_rect)

    @classmethod
    @override
    def from_dict(cls, data: dict, game_manager: GameManager) -> "Trader":
        classification = TraderClassification(data.get("classification", "stationary"))
        max_tiles = data.get("max_tiles")
        facing_val = data.get("facing")
        facing: Direction | None = None
        if facing_val is not None:
            if isinstance(facing_val, str):
                facing = Direction[facing_val]
            elif isinstance(facing_val, Direction):
                facing = facing_val
        if facing is None and classification == TraderClassification.STATIONARY:
            facing = Direction.DOWN
        return cls(
            data["x"] * GameSettings.TILE_SIZE,
            data["y"] * GameSettings.TILE_SIZE,
            game_manager,
            classification,
            max_tiles,
            facing,
        )

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        return base
