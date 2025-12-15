from __future__ import annotations
import pygame as pg

from src.sprites import Sprite
from src.core.services import input_manager
from src.utils import Logger
from typing import Callable, override
from .component import UIComponent

class Checkbox(UIComponent):
    img_checkbox_on: Sprite
    img_checkbox_off: Sprite
    img_checkbox: Sprite
    hitbox: pg.Rect
    on_click: Callable[[], None] | None

    def __init__(
        self,
        img_on_path: str, img_off_path:str,
        x: int, y: int, width: int, height: int,
        on_click: Callable[[], None] | None = None
    ):
        self.img_checkbox_on = Sprite(img_on_path, (width, height))
        self.img_checkbox_off = Sprite(img_off_path, (width, height))
        self.hitbox = pg.Rect(x, y, width, height)
        self.on_click = on_click
        self.checked = False
        self.img_checkbox = Sprite (img_off_path, (width, height))

    @override
    def update(self, dt: float) -> None:
        if self.hitbox.collidepoint (input_manager.mouse_pos) and input_manager.mouse_pressed (1):
            self.checked = not self.checked
            if self.on_click:
                self.on_click()
            if self.checked:
                self.img_checkbox = self.img_checkbox_on
            else:
                self.img_checkbox = self.img_checkbox_off
            self.was_pressed = True
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        _ = screen.blit (self.img_checkbox.image, self.hitbox)