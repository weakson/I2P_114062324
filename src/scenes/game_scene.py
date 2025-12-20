import pygame as pg
import threading
import time

from src.interface.components.slider import Slider
from src.interface.components.checkbox import Checkbox
from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, scene_manager
from src.sprites import Sprite
from typing import override
from src.interface.components import Button

class GameScene(Scene):
    game_manager: GameManager
    online_manager: OnlineManager | None
    sprite_online: Sprite
    
    def __init__(self):
        super().__init__()
        # Game Manager
        manager = GameManager.load("saves/game0.json")
        if manager is None:
            Logger.error("Failed to load game manager")
            exit(1)
        self.game_manager = manager
        
        # Online Manager
        if GameSettings.IS_ONLINE:
            self.online_manager = OnlineManager()
        else:
            self.online_manager = None
        self.sprite_online = Sprite("ingame_ui/options1.png", (GameSettings.TILE_SIZE, GameSettings.TILE_SIZE))

        px, py = GameSettings.SCREEN_WIDTH // 2, GameSettings.SCREEN_HEIGHT * 3 // 4
        self.show_overlay = ""

        self.backpack_button = Button(
            "UI/button_backpack.png", "UI/button_backpack_hover.png",
            px + 475, py - 500, 60, 60,
            lambda: setattr (self, 'show_overlay', "backpack")
        )
        self.setting_button = Button(
            "UI/button_setting.png", "UI/button_setting_hover.png",
            px + 550, py - 500, 60, 60,
            lambda: setattr (self, 'show_overlay', "settings")
        )
        self.guide_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            px + 400, py - 500, 60, 60,
            lambda: setattr (self, 'show_overlay', "guide")
        )
        self.tran_born_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            280, 185, 60, 60,
            lambda: (setattr (self.game_manager.player, 'position', Position(16<<6, 30<<6)), setattr (self, 'show_overlay', ""))
        )
        self.tran_gym_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            360, 185, 60, 60,
            lambda: (setattr (self.game_manager.player, 'position', Position(24<<6, 24<<6)), setattr (self, 'show_overlay', ""))
        )
        self.tran_snow_button = Button(
            "UI/button_play.png", "UI/button_play_hover.png",
            440, 185, 60, 60,
            lambda: (setattr (self.game_manager.player, 'position', Position(16<<6, 29<<6)), setattr (self, 'show_overlay', ""))
        )
        self.back_button = Button(
            "UI/button_x.png", "UI/button_x_hover.png",
            960, 155, 60, 60,
            lambda: setattr (self, 'show_overlay', "")
        )
        self.save_button = Button(
            "UI/button_save.png", "UI/button_save_hover.png",
            285, 550, 75, 75,
            lambda: self.game_manager.save("saves/backup.json")
        )
        self.load_button = Button(
            "UI/button_load.png", "UI/button_load_hover.png",
            385, 550, 75, 75,
            self._on_load_backup
        )
        self.home_button = Button(
            "UI/button_back.png", "UI/button_back_hover.png",
            485, 550, 75, 75,
            lambda: (scene_manager.change_scene("menu"), setattr (self, 'show_overlay', ""))
        )
        self.mute_checkbox = Checkbox(
            img_on_path="UI/raw/UI_Flat_ToggleOn03a.png",
            img_off_path="UI/raw/UI_Flat_ToggleOff03a.png",
            x = 500,
            y = 300,
            width = 64,
            height = 25,
            on_click = lambda: sound_manager.set_muted()
        )
        self.volume_slider = Slider(
            "UI/raw/UI_Flat_BarFill01f.png",
            "UI/raw/UI_Flat_ToggleOn02a.png",
            x=285, y=450, width=400, height=20, min_value=0, max_value=100, value=70,
            on_press=lambda v: sound_manager.set_volume(v / 100.0)
        )
        self.map_list = {
            "snow.tmx": Sprite("tileset/snow.png", (240, 160)),
            "gym.tmx": Sprite("tileset/gym.png", (266, 160)),
            "map.tmx": Sprite("tileset/map.png", (270, 160)),
        }
        
    def _on_load_backup(self):
        new_manager = GameManager.load("saves/backup.json")
        if new_manager is not None:
            self.game_manager = new_manager

    @override
    def enter(self) -> None:
        sound_manager.play_bgm("RBY 103 Pallet Town.ogg")
        if self.online_manager:
            self.online_manager.enter()
        
    @override
    def exit(self) -> None:
        if self.online_manager:
            self.online_manager.exit()
        
    @override
    def update(self, dt: float):
        # Check if there is assigned next scene
        self.game_manager.try_switch_map()
        
        # Update player and other data
        if self.game_manager.player:
            self.game_manager.player.update(dt)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.update(dt)
        for trader in self.game_manager.current_traders:
            trader.update(dt)
            
        # Update others
        self.game_manager.bag.update(dt)

        self.backpack_button.update (dt)
        self.setting_button.update (dt)
        self.guide_button.update (dt)

        if self.show_overlay != "":
            self.back_button.update (dt)

        if self.show_overlay == "settings":
            self.mute_checkbox.update (dt)
            self.volume_slider.update (dt)
            self.save_button.update (dt)
            self.load_button.update (dt)
            self.home_button.update (dt)

        if self.show_overlay == "guide":
            self.tran_born_button.update (dt)
            self.tran_gym_button.update (dt)
            self.tran_snow_button.update (dt)
        
        if self.game_manager.player is not None and self.online_manager is not None:
            _ = self.online_manager.update(
                self.game_manager.player.position.x, 
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name
            )
        
    @override
    def draw(self, screen: pg.Surface):        
        if self.game_manager.player:
            '''
            [TODO HACKATHON 3]
            Implement the camera algorithm logic here
            Right now it's hard coded, you need to follow the player's positions
            you may use the below example, but the function still incorrect, you may trace the entity.py
            
            camera = self.game_manager.player.camera
            '''
            camera = self.game_manager.player.camera
            # camera = PositionCamera(16 * GameSettings.TILE_SIZE, 30 * GameSettings.TILE_SIZE)
            self.game_manager.current_map.draw(screen, camera)
            self.game_manager.player.draw(screen, camera)
        else:
            camera = PositionCamera(0, 0)
            self.game_manager.current_map.draw(screen, camera)
        for enemy in self.game_manager.current_enemy_trainers:
            enemy.draw(screen, camera)
        for trader in self.game_manager.current_traders:
            trader.draw(screen, camera)

        # self.game_manager.bag.draw(screen)

        screen.blit (self.map_list[self.game_manager.current_map_key].image, (0, 0))

        self.backpack_button.draw(screen)
        self.setting_button.draw(screen)
        self.guide_button.draw(screen)

        if self.show_overlay != "":
            overlay_surface = pg.Surface(screen.get_size(), pg.SRCALPHA)
            overlay_surface.fill((0, 0, 0, 128))
            screen.blit(overlay_surface, (0, 0))

            # overlay_rect = pg.Rect(240, 135, 800, 500)
            overlay_rect = Sprite ("UI/raw/UI_Flat_FrameMarker03a.png", (800, 500))
            under_line = Sprite ("UI/raw/UI_Flat_BarFill01g.png", (800, 15))
            # pg.draw.rect(screen, (255, 255, 255), overlay_rect)
            screen.blit (overlay_rect.image, (240, 135))
            screen.blit (under_line.image, (240, 635))
            self.back_button.draw(screen)

            if self.show_overlay == "guide":
                font = pg.font.Font("assets/fonts/Minecraft.ttf", 25)
                self.tran_born_button.draw(screen)
                screen.blit (font.render("Born", True, (0,0,0)), (280, 250))
                self.tran_gym_button.draw(screen)
                screen.blit (font.render("Gym", True, (0,0,0)), (360, 250))
                self.tran_snow_button.draw(screen)
                screen.blit (font.render("Snow", True, (0,0,0)), (440, 250))

            if self.show_overlay == "settings":
                font = pg.font.Font("assets/fonts/Minecraft.ttf", 50)
                screen.blit (font.render("Settings", True, (0,0,0)), (280, 185))
                font = pg.font.Font("assets/fonts/Minecraft.ttf", 25)
                mute = f"Mute Sound: {'On' if sound_manager.is_muted else 'Off'}"
                screen.blit (font.render(mute, True, (0,0,0)), (280, 300))
                snd = f"Volume: {int(sound_manager.volume * 100)}%"
                screen.blit (font.render(snd, True, (0,0,0)), (280, 400))
                self.mute_checkbox.draw(screen)
                self.volume_slider.draw(screen)
                self.save_button.draw(screen)
                self.load_button.draw(screen)
                self.home_button.draw(screen)
            
            if self.show_overlay == "backpack":
                start_x = 260
                start_y = 155
                line_height = 80
                monsters = self.game_manager.bag._monsters_data
                font = pg.font.Font("assets/fonts/Minecraft.ttf", 10)
                block = Sprite ("UI/raw/UI_Flat_Banner03a.png", (300, 75))
                for i, m in enumerate(monsters):
                    y = start_y + i * line_height
                    screen.blit (block.image, (start_x, y))
                    Name = m["name"]
                    Level = m["level"]
                    hp = m["hp"]
                    max_hp = m["max_hp"]
                    Info = f"HP: {hp}/{max_hp}"
                    Img = Sprite (m["sprite_path"], (60, 60))
                    screen.blit (Img.image, (start_x + 15, y))
                    screen.blit (font.render(Name, True, (0,0,0)), (start_x + 80, y + 10))
                    Tot_rect = Sprite ("UI/raw/UI_Flat_BarFill01g.png", (150, 10))
                    Cur_rect = Sprite ("UI/raw/UI_Flat_BarFill01a.png", (150 * hp // max_hp, 10))
                    screen.blit (Tot_rect.image, (start_x + 80, y + 30))
                    screen.blit (Cur_rect.image, (start_x + 80, y + 30))
                    screen.blit (font.render(Info, True, (0,0,0)), (start_x + 80, y + 50))
                    screen.blit (font.render(f"Level: {Level}", True, (0,0,0)), (start_x + 240, y + 30))

                start_x = 640
                start_y = 185
                line_height = 60
                items = self.game_manager.bag._items_data
                for i, m in enumerate(items):
                    y = start_y + i * line_height
                    Name = m["name"]
                    Count = m["count"]
                    Img = Sprite (m["sprite_path"], (45, 45))
                    screen.blit (Img.image, (start_x + 15, y))
                    screen.blit (font.render(Name, True, (0,0,0)), (start_x + 70, y))
                    screen.blit (font.render(f"x{Count}", True, (0,0,0)), (start_x + 300, y))

        
        if self.online_manager and self.game_manager.player:
            list_online = self.online_manager.get_list_players()
            for player in list_online:
                if player["map"] == self.game_manager.current_map.path_name:
                    cam = self.game_manager.player.camera
                    pos = cam.transform_position_as_position(Position(player["x"], player["y"]))
                    self.sprite_online.update_pos(pos)
                    self.sprite_online.draw(screen)
