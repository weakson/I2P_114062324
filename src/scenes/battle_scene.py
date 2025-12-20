from __future__ import annotations
import pygame as pg
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, input_manager, sound_manager
from src.utils import GameSettings, Position
from typing import Any

weakness = {"fire": "grass", "water": "fire", "grass": "water", "electric": "water", "ghost": "ghost", "dragon": "dragon"}

class BattleScene(Scene):
    def __init__(self, game_manager: Any, enemy_data: dict, tp: str):
        super().__init__()
        self.game_manager = game_manager
        self.enemy_data = enemy_data
        self.tp = tp

        self.font = pg.font.Font("assets/fonts/Minecraft.ttf", 18)
        self.background = BackgroundSprite("backgrounds/background1.png")

        # State: "player_turn", "enemy_turn", "result"
        self.state = "player_turn"
        self.message = ""
        self.message_timer = 0.0

        # Menu
        self.attack_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            500, 600, 120, 50,
            self._player_attack
        )
        self.run_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            660, 600, 120, 50,
            self._attempt_run
        )
        self.menu_options = ["Attack", "Run"]
        self.menu_index = 0

        # init monsters (player / enemy)
        self.player_monster = self._get_player_monster()
        self.enemy_monster = self._get_enemy_monster()

        # simple flag to avoid repeating actions within same update
        self._action_in_progress = False

    def enter(self) -> None:
        # called when scene becomes active
        # play battle bgm if desired
        # sound_manager.play_bgm("battle.ogg")  # optional if you have bgm
        self.state = "player_turn"
        self.message = f"A battle started against {self.enemy_data.get('trainer_name', 'Trainer')}!"
        self.message_timer = 1.2
        sound_manager.play_bgm("RBY 107 Battle! (Trainer).ogg")

    def exit(self) -> None:
        pass

    def _get_player_monster(self):
        # Try to get a monster from game_manager.bag; fallback to a default
        monsters = getattr(self.game_manager, "bag")._monsters_data
        m = monsters[0].copy()
        # ensure fields
        m["hp"] = int(m.get("hp", m.get("max_hp", 20)))
        m["max_hp"] = int(m.get("max_hp", m["hp"]))
        m["level"] = int(m.get("level", 1))
        return m

    def _get_enemy_monster(self):
        # take first enemy monster from enemy_data, fallback if not present
        monsters = self.enemy_data.get("monsters", [])
        m = monsters[0].copy()
        m["hp"] = int(m.get("hp", m.get("max_hp", 15)))
        m["max_hp"] = int(m.get("max_hp", m["hp"]))
        m["level"] = int(m.get("level", 1))
        return m

    def update(self, dt: float) -> None:
        # message timer handling
        if self.state != "result" and self.message_timer > 0:
            self.message_timer -= dt
            if self.message_timer <= 0:
                self.message_timer = 0
                self.message = ""
            # while a message is showing, skip input to let player read
            return

        # handle state machine
        if self.state == "player_turn":
            self._update_player_turn()
        elif self.state == "enemy_turn":
            self._update_enemy_turn()
        else:
            # after showing result for a short time, return to game
            self.message_timer += dt
            if self.message_timer >= 3.0:
                # back to game
                sound_manager.stop_all_sounds()
                scene_manager.change_scene("game")

    def _update_player_turn(self):
        # navigate menu
        # if input_manager.key_pressed(pg.K_LEFT) or input_manager.key_pressed(pg.K_a):
        #     self.menu_index = (self.menu_index - 1) % len(self.menu_options)
        # if input_manager.key_pressed(pg.K_RIGHT) or input_manager.key_pressed(pg.K_d):
        #     self.menu_index = (self.menu_index + 1) % len(self.menu_options)
        dt = pg.time.Clock().tick(60) / 1000.0
        self.attack_button.update (dt)
        self.run_button.update (dt)

        # confirm
        # if input_manager.key_pressed(pg.K_SPACE) or input_manager.key_pressed(pg.K_RETURN):
        #     choice = self.menu_options[self.menu_index]
        #     if choice == "Attack":
        #         self._player_attack()
        #     elif choice == "Run":
        #         self._attempt_run()

    def _player_attack(self):
        if self._action_in_progress:
            return
        self._action_in_progress = True

        # simple damage formula
        atk = self.player_monster.get ("atk", 1)
        is_weak =  weakness.get(self.player_monster.get("prop", ""), "") == self.enemy_monster.get("prop", "")
        if is_weak:
            atk = int(atk * 2)
        self.message = "Critical Damage!\n" if is_weak else ""
        self.enemy_monster["hp"] = max(0, int(self.enemy_monster["hp"] - atk))
        self.message += f"{self.player_monster['name']} used Attack! {atk} dmg."
        self.message_timer = 0.9

        # check enemy death
        if self.enemy_monster["hp"] <= 0:
            sound_manager.pause_all()
            sound_manager.play_sound ("RBY 108 Victory! (Trainer).ogg")
            self.message += " Enemy fainted!"
            self.state = "result"
            # set message timer then auto-return
            self.message_timer = 1.2
            self._action_in_progress = False
            # You can reward player here or update game_manager
            if self.tp == "catch":
                award = self.enemy_monster.copy()
                award["hp"] = award["max_hp"]
                self.game_manager.bag._monsters_data.append(award)
        else:
            # switch to enemy turn after message
            self.state = "enemy_turn"
            self._action_in_progress = False

    def _attempt_run(self):
        self.message = "Got away safely!"
        self.message_timer = 1.0
        self.state = "result"

    def _update_enemy_turn(self):
        # enemy attacks immediately
        if self._action_in_progress:
            return
        self._action_in_progress = True

        atk = self.enemy_monster.get ("atk", 1)
        is_weak = weakness.get(self.enemy_monster.get("prop", ""), "") == self.player_monster.get("prop", "")
        if is_weak:
            atk = int(atk * 2)
        self.message = "Critical Damage!\n" if is_weak else ""
        self.player_monster["hp"] = max(0, int(self.player_monster["hp"] - atk))
        self.message += f"{self.enemy_monster['name']} used Attack! {atk} dmg."
        self.message_timer = 0.9

        if self.player_monster["hp"] <= 0:
            self.message += " You fainted!"
            self.state = "result"
            self.message_timer = 1.2
            self._action_in_progress = False
        else:
            # go back to player turn
            self.state = "player_turn"
            self._action_in_progress = False

    def draw(self, screen: pg.Surface) -> None:
        # clear background
        screen.blit(self.background.image, (0, 0))

        # positions
        width, height = GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT

        if self.state == "player_turn":
            Font = pg.font.Font ("assets/fonts/Minecraft.ttf", 20)
            self.attack_button.draw (screen)
            self.run_button.draw (screen)
            screen.blit (Font.render ("Attack", True, (0, 0, 0)), (525, 615)) # (500, 600) 120 * 50
            screen.blit (Font.render ("Escape", True, (0, 0, 0)), (685, 615))

        # enemy area (top)
        enemy_x = width // 2 - 150
        enemy_y = 60
        self._draw_monster_block(screen, self.enemy_monster, enemy_x, enemy_y, "ENEMY")

        # player area (bottom)
        player_x = width // 2 - 150
        player_y = height - 180
        self._draw_monster_block(screen, self.player_monster, player_x, player_y, "PLAYER")

        # message area (center)
        if self.message:
            text_surf = self.font.render(self.message, True, (0, 0, 0))
            rect = text_surf.get_rect(center=(width // 2, height // 2 + 100))
            screen.blit(text_surf, rect)

    def _draw_monster_block(self, screen, mon, x, y, label):
        # name
        name = mon.get("name", "???")
        txt = self.font.render(f"{label}: {name}", True, (0, 0, 0))
        screen.blit(txt, (x, y))

        # hp bar
        hp = int(mon.get("hp", 0))
        max_hp = int(mon.get("max_hp", 1))
        bar_w = 220
        bar_h = 18
        ratio = max(0.0, min(1.0, hp / max_hp))
        pg.draw.rect(screen, (100, 100, 100), (x, y + 28, bar_w, bar_h))
        pg.draw.rect(screen, (50, 200, 50), (x, y + 28, int(bar_w * ratio), bar_h))
        hp_txt = self.font.render(f"HP: {hp}/{max_hp}", True, (0, 0, 0))
        screen.blit(hp_txt, (x + bar_w + 8, y + 22))