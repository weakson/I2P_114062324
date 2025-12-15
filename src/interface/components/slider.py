from __future__ import annotations
import pygame as pg

from src.sprites import Sprite
from src.core.services import input_manager
from src.utils import Logger
from typing import Callable, override
from .component import UIComponent

class Slider(UIComponent):
    def __init__(self, bar_path, knob_path, x, y, width, height, min_value=0, max_value=100, value=70, on_press = None):
        # self.img_bar = pg.image.load(bar_path).convert_alpha()
        # self.img_bar = pg.transform.scale(self.img_bar, (width, height))
        # self.img_knob = pg.image.load(knob_path).convert_alpha()
        self.img_bar = Sprite (bar_path, (width, height))
        self.img_knob = Sprite (knob_path, (height, height))
        self.x, self.y, self.width, self.height = x, y, width, height
        self.min_value = min_value
        self.max_value = max_value
        self.value = value
        self.dragging = False
        self.knob_width = height
        self.knob_height = height
        self.on_press = on_press

    @override
    def update(self, dt: float) -> None:
        knob_x = self.x + int((self.value - self.min_value) / (self.max_value - self.min_value) * self.width)
        knob_rect = pg.Rect(knob_x - self.knob_width // 2, self.y + self.height // 2 - self.knob_height // 2, self.knob_width, self.knob_height)
        if input_manager.mouse_down (1):
            if knob_rect.collidepoint (input_manager.mouse_pos) or (self.dragging and self.x <= input_manager.mouse_pos[0] <= self.x + self.width):
                if self.on_press:
                    self.on_press (self.value)
                self.dragging = True
                rel_x = min (max(input_manager.mouse_pos[0], self.x), self.x + self.width)
                self.value = self.min_value + (rel_x - self.x) / self.width * (self.max_value - self.min_value)
        else:
            self.dragging = False
    
    @override
    def draw(self, screen: pg.Surface) -> None:
        screen.blit (self.img_bar.image, (self.x, self.y))
        knob_x = self.x + int((self.value - self.min_value) / (self.max_value - self.min_value) * self.width)
        knob_y = self.y + self.height // 2 - self.knob_height // 2
        screen.blit (self.img_knob.image, (knob_x - self.knob_width // 2, knob_y))