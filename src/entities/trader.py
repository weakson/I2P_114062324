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
        # note: per-banner shop buttons will be created dynamically; no global shop_button here
        # dynamic buttons for buy/sell overlays
        self._buy_item_buttons: list[Button] = []
        self._sell_mon_buttons: list[Button] = []
        self._buy_price = 10
        # overlay scrolling state
        self._overlay_scroll_offset = 0
        self._overlay_max_offset = 0
    
    def _shopping (self) -> None:
        # original shop behavior: perform a simple buy (first potion) or sell (last monster)
        if self.show_overlay == "buy":
            # try to buy the first potion-like item
            items = self.game_manager.bag._items_data
            coin_idx = next((i for i, it in enumerate(items) if it.get('name','').lower().startswith('coin') or it.get('name','').lower() == 'coins'), None)
            if coin_idx is None:
                return
            # find first potion-like item
            pot_idx = next((i for i, it in enumerate(items) if 'potion' in it.get('name','').lower()), None)
            if pot_idx is None:
                return
            if items[coin_idx].get('count', 0) >= self._buy_price:
                items[coin_idx]['count'] = items[coin_idx].get('count', 0) - self._buy_price
                items[pot_idx]['count'] = items[pot_idx].get('count', 0) + 1
        elif self.show_overlay == "sell":
            # sell last monster for fixed coins (but prevent selling if this would leave zero monsters)
            mons = self.game_manager.bag._monsters_data
            if not mons or len(mons) <= 1:
                return
            mons.pop()
            items = self.game_manager.bag._items_data
            coin_idx = next((i for i, it in enumerate(items) if it.get('name','').lower().startswith('coin') or it.get('name','').lower() == 'coins'), None)
            if coin_idx is None:
                items.append({'name': 'Coins', 'count': 200, 'sprite_path': 'ingame_ui/coin.png'})
            else:
                items[coin_idx]['count'] = items[coin_idx].get('count', 0) + 200

    @override
    def update(self, dt: float) -> None:

        if self.show_overlay != "":
            self.buy_button.update(dt)
            self.sell_button.update(dt)
            # prepare interactive buttons for current overlay
            # handle mouse wheel scrolling for overlay
            mw = getattr(input_manager, 'mouse_wheel', 0)
            scroll_step = 90
            # determine total items and max offset depending on overlay
            if self.show_overlay == "buy":
                purchasable = [it for it in self.game_manager.bag._items_data if 'potion' in it.get('name','').lower()]
                total_h = len(purchasable) * 90
            elif self.show_overlay == "sell":
                monsters = self.game_manager.bag._monsters_data
                total_h = len(monsters) * 90
            else:
                total_h = 0
            visible_h = 635 - 275
            self._overlay_max_offset = max(0, total_h - visible_h)
            if mw:
                self._overlay_scroll_offset = max(0, min(self._overlay_max_offset, self._overlay_scroll_offset - mw * scroll_step))

            if self.show_overlay == "buy":
                start_x = 320
                gap_y = 90
                purchasable = [it for it in self.game_manager.bag._items_data if 'potion' in it.get('name','').lower()]
                self._buy_item_buttons = []
                for i, it in enumerate(purchasable):
                    # baseline y then subtract scroll offset
                    shop_x = 900
                    y = 300 + i * gap_y - self._overlay_scroll_offset
                    # only create/update buttons that fall within visible overlay area
                    if y <= 275 or y >= 635:
                        continue
                    def make_buy(j, item_ref):
                        return lambda j=j, item_ref=item_ref: self._buy_item_by_name(item_ref.get('name',''))
                    b = Button("UI/button_shop.png", "UI/button_shop_hover.png", shop_x, y, 75, 75, make_buy(i, it))
                    b.update(dt)
                    self._buy_item_buttons.append(b)

            elif self.show_overlay == "sell":
                start_x = 280
                start_y = 300
                gap_y = 90
                monsters = self.game_manager.bag._monsters_data
                self._sell_mon_buttons = []
                for i, m in enumerate(monsters):
                    shop_x = 900
                    y = 300 + i * gap_y - self._overlay_scroll_offset
                    # only create/update buttons that fall within visible overlay area
                    if y <= 275 or y >= 635:
                        continue
                    def make_sell(idx: int):
                        return lambda idx=idx: self._sell_mon(idx)
                    b = Button("UI/button_shop.png", "UI/button_shop_hover.png", shop_x, y, 75, 75, make_sell(i))
                    b.update(dt)
                    self._sell_mon_buttons.append(b)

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
            # per-banner shop buttons are drawn next to each banner (no global shop button)

            # show coins count
            screen.blit (font.render(f"Coins: {self._coins_count()}", True, (255,255,0)), (600, 160))

            # banner layout settings (shared for buy & sell)
            banner_x = 320
            banner_width = 520
            # BUY overlay: show purchasable potions with buy button
            if self.show_overlay == "buy":
                start_x = banner_x
                start_y = 300
                gap_y = 90
                purchasable = [it for it in self.game_manager.bag._items_data if 'potion' in it.get('name','').lower()]
                # draw banners with scroll offset and only render visible ones
                for i, it in enumerate(purchasable):
                    y = start_y + i * gap_y - self._overlay_scroll_offset
                    if y <= 275 or y >= 635:
                        continue
                    block = Sprite ("UI/raw/UI_Flat_Banner03a.png", (banner_width, 75))
                    screen.blit (block.image, (start_x, y))
                    # image
                    try:
                        img = Sprite(it.get('sprite_path','ingame_ui/potion.png'), (60,60))
                        screen.blit(img.image, (start_x + 12, y + 7))
                    except Exception:
                        pass
                    screen.blit(font.render(it.get('name',''), True, (0,0,0)), (start_x + 90, y + 6))
                    screen.blit(font.render(f"x{int(it.get('count',0))}", True, (0,0,0)), (start_x + 240, y + 6))
                    # show per-item price if provided, otherwise fallback to default buy price
                    item_price = it.get('price', self._buy_price)
                    screen.blit(font.render(f"Price: {item_price}", True, (0,0,0)), (start_x + 90, y + 28))
                # draw prebuilt buy buttons (they were created in update() only for visible items)
                for b in self._buy_item_buttons:
                    try:
                        b.draw(screen)
                    except Exception:
                        pass

            # SELL overlay: show all monsters with a sell button (use same x and width as buy)
            elif self.show_overlay == "sell":
                start_x = banner_x
                start_y = 300
                gap_y = 90
                monsters = self.game_manager.bag._monsters_data
                for i, m in enumerate(monsters):
                    y = start_y + i * gap_y - self._overlay_scroll_offset
                    if y <= 275 or y >= 635:
                        continue
                    block = Sprite ("UI/raw/UI_Flat_Banner03a.png", (banner_width, 75))
                    screen.blit (block.image, (start_x, y))
                    # sprite
                    try:
                        img = Sprite(m.get('sprite_path','menu_sprites/menusprite1.png'), (60,60))
                        screen.blit(img.image, (start_x + 12, y + 7))
                    except Exception:
                        pass
                    font_small = pygame.font.Font("assets/fonts/Minecraft.ttf", 14)
                    screen.blit(font_small.render(m.get('name',''), True, (0,0,0)), (start_x + 90, y + 6))
                    screen.blit(font_small.render(f"LV:{m.get('level',1)} ATK:{m.get('atk',0)} PROP:{m.get('prop','')}", True, (0,0,0)), (start_x + 90, y + 26))
                    hp = int(m.get('hp',0))
                    max_hp = int(m.get('max_hp', hp if hp>0 else 1))
                    # hp bar
                    pg = pygame
                    pg.draw.rect(screen, (120,120,120), (start_x + 90, y + 44, 150, 12))
                    ratio = max(0.0, min(1.0, hp / max_hp))
                    pg.draw.rect(screen, (50,200,50), (start_x + 90, y + 44, int(150 * ratio), 12))
                    screen.blit(font_small.render(f"HP: {hp}/{max_hp}", True, (0,0,0)), (start_x + 250, y + 40))
                # draw prebuilt sell buttons
                for b in self._sell_mon_buttons:
                    try:
                        b.draw(screen)
                    except Exception:
                        pass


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

    # ----- shop helpers -----
    def _coins_count(self) -> int:
        try:
            items = self.game_manager.bag._items_data
        except Exception:
            return 0
        for it in items:
            if it.get('name','').lower().startswith('coin') or it.get('name','').lower() == 'coins':
                return int(it.get('count', 0))
        return 0

    def _buy_item_by_name(self, name: str) -> None:
        items = self.game_manager.bag._items_data
        # find coins
        coin_idx = next((i for i, it in enumerate(items) if it.get('name','').lower().startswith('coin') or it.get('name','').lower() == 'coins'), None)
        if coin_idx is None:
            return
        # find item by name
        it_idx = next((i for i, it in enumerate(items) if it.get('name','').lower() == name.lower()), None)
        if it_idx is None:
            return
        # price may be defined on item dict; fallback to default
        price = int(items[it_idx].get('price', self._buy_price))
        if items[coin_idx].get('count', 0) < price:
            return
        items[coin_idx]['count'] = items[coin_idx].get('count', 0) - price
        items[it_idx]['count'] = items[it_idx].get('count', 0) + 1

    def _sell_mon(self, mon_index: int) -> None:
        mons = self.game_manager.bag._monsters_data
        # do not allow selling if there would be zero monsters left
        if not mons or len(mons) <= 1:
            return
        if mon_index < 0 or mon_index >= len(mons):
            return
        mons.pop(mon_index)
        # give coins (200)
        items = self.game_manager.bag._items_data
        coin_idx = next((i for i, it in enumerate(items) if it.get('name','').lower().startswith('coin') or it.get('name','').lower() == 'coins'), None)
        if coin_idx is None:
            # create coins entry if missing
            items.append({'name': 'Coins', 'count': 200, 'sprite_path': 'ingame_ui/coin.png'})
        else:
            items[coin_idx]['count'] = items[coin_idx].get('count', 0) + 200

    @override
    def to_dict(self) -> dict[str, object]:
        base: dict[str, object] = super().to_dict()
        base["classification"] = self.classification.value
        base["facing"] = self.direction.name
        base["max_tiles"] = self.max_tiles
        return base
