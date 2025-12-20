from __future__ import annotations
import pygame as pg
from src.sprites import BackgroundSprite
from src.scenes.scene import Scene
from src.interface.components import Button
from src.core.services import scene_manager, input_manager, sound_manager
from src.utils import GameSettings, Position
from typing import Any
from src.sprites import Sprite
from copy import deepcopy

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
        # initial state: allow player to choose which monster to use
        self.state = "select_monster"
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
        # Potion buttons (available in battle)
        self.potion_hp_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            340, 600, 120, 50,
            self._use_potion_hp
        )
        self.potion_atk_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            200, 600, 120, 50,
            self._use_potion_atk
        )
        self.potion_weaken_button = Button(
            "UI/raw/UI_Flat_Button01a_4.png", "UI/raw/UI_Flat_Button01a_1.png",
            80, 600, 120, 50,
            self._use_potion_weaken
        )
        self.menu_options = ["Attack", "Run"]
        self.menu_index = 0

        # init monsters (player / enemy)
        self.player_monster = None
        self.enemy_monster = self._get_enemy_monster()
        # index of the selected monster from bag (to sync HP back after battle)
        self._selected_mon_index: int | None = None

        # UI: selection buttons for player's monsters
        # will contain tuples (Button, monster_dict, base_x, base_y)
        self._select_buttons: list[tuple[Button, dict, int, int]] = []
        self._selection_created = False
        # scrolling offset (pixels) for selection list
        self._selection_scroll_offset: int = 0
        self._selection_max_offset: int = 0

        # simple flag to avoid repeating actions within same update
        self._action_in_progress = False

    def enter(self) -> None:
        # called when scene becomes active
        # play battle bgm if desired
        # sound_manager.play_bgm("battle.ogg")  # optional if you have bgm
        # start in selection state, show a short intro message
        self.state = "select_monster"
        self.message = f"A battle started against {self.enemy_data.get('trainer_name', 'Trainer')}! Choose your monster."
        self.message_timer = 1.2
        sound_manager.play_bgm("RBY 107 Battle! (Trainer).ogg")

    def exit(self) -> None:
        pass

    def _get_player_monster(self):
        # Try to get a monster from game_manager.bag; fallback to a default
        monsters = getattr(self.game_manager, "bag")._monsters_data
        if not monsters:
            # fallback dummy
            return {
                "name": "NoMon",
                "hp": 1,
                "max_hp": 1,
                "level": 1,
                "atk": 1,
                "sprite_path": "menu_sprites/menusprite2.png",
                "prop": "fire",
            }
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
        if self.state == "select_monster":
            # create selection buttons once
            if not self._selection_created:
                self._create_selection_buttons()

            # handle scroll input (keyboard + mouse wheel)
            scroll_step = 80
            # keyboard
            if input_manager.key_pressed(pg.K_UP) or input_manager.key_pressed(pg.K_w):
                self._selection_scroll_offset = max(0, self._selection_scroll_offset - scroll_step)
            if input_manager.key_pressed(pg.K_DOWN) or input_manager.key_pressed(pg.K_s):
                self._selection_scroll_offset = min(self._selection_max_offset, self._selection_scroll_offset + scroll_step)
            # mouse wheel (positive = up)
            mw = getattr(input_manager, 'mouse_wheel', 0)
            if mw:
                # decrease offset for wheel up
                self._selection_scroll_offset = max(0, min(self._selection_max_offset, self._selection_scroll_offset - mw * scroll_step))

            # update buttons positions according to scroll offset and update them
            for btn, mon, base_x, base_y in list(self._select_buttons):
                new_y = base_y - self._selection_scroll_offset
                btn.hitbox.topleft = (base_x, new_y)
                btn.update(dt)
            return
        if self.state == "player_turn":
            self._update_player_turn()
        elif self.state == "enemy_turn":
            self._update_enemy_turn()
        else:
            # after showing result for a short time, return to game
            self.message_timer += dt
            if self.message_timer >= 3.0:
                # sync player monster HP back to bag (if selected)
                try:
                    if self._selected_mon_index is not None and self.player_monster is not None:
                        mons = getattr(self.game_manager, 'bag')._monsters_data
                        if 0 <= self._selected_mon_index < len(mons):
                            mons[self._selected_mon_index]['hp'] = int(self.player_monster.get('hp', mons[self._selected_mon_index].get('hp', 0)))
                except Exception:
                    pass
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
        # arrange buttons on the right side with equal spacing
        width, height = GameSettings.SCREEN_WIDTH, GameSettings.SCREEN_HEIGHT
        buttons = [self.potion_hp_button, self.potion_atk_button, self.potion_weaken_button, self.attack_button, self.run_button]
        count = len(buttons)
        spacing = 70
        start_y = height // 2 - (spacing * (count - 1)) // 2
        x = width - 160
        for i, btn in enumerate(buttons):
            btn.hitbox.topleft = (x, start_y + i * spacing)
            btn.update(dt)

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

    # ---------- Potion actions (battle-only, unlimited uses during player's turn) ----------
    def _use_potion_hp(self):
        # heal player monster by 10 hp (up to max); consumes one Potion from bag
        if self.state != "player_turn":
            return
        if not self.player_monster:
            return
        # find potion in bag
        items = getattr(self.game_manager, 'bag')._items_data
        # accept either 'recover potion' (user renamed) or legacy 'potion'
        idx = next((i for i, it in enumerate(items) if it.get('name','').lower() in ('recover potion', 'potion')), None)
        if idx is None:
            self.message = "No Potion in bag"
            self.message_timer = 0.6
            return
        if items[idx].get('count', 0) <= 0:
            self.message = "No Potion left"
            self.message_timer = 0.6
            return
        cur = int(self.player_monster.get("hp", 0))
        max_hp = int(self.player_monster.get("max_hp", cur))
        if cur >= max_hp:
            self.message = "HP is already full"
            self.message_timer = 0.6
            return
        heal = min(10, max_hp - cur)
        self.player_monster["hp"] = cur + heal
        items[idx]['count'] = max(0, int(items[idx].get('count', 0)) - 1)
        self.message = f"{self.player_monster.get('name','')} healed {heal} HP"
        self.message_timer = 0.6

    def _use_potion_atk(self):
        # increase player monster atk by +10 for this battle; consumes one Atk Potion from bag
        if self.state != "player_turn":
            return
        if not self.player_monster:
            return
        items = getattr(self.game_manager, 'bag')._items_data
        idx = next((i for i, it in enumerate(items) if it.get('name','').lower() == 'atk potion'), None)
        if idx is None or items[idx].get('count', 0) <= 0:
            self.message = "No Atk Potion left"
            self.message_timer = 0.6
            return
        # consume
        items[idx]['count'] = max(0, int(items[idx].get('count', 0)) - 1)
        self.player_monster["atk"] = int(self.player_monster.get("atk", 0)) + 10
        self.message = f"{self.player_monster.get('name','')} ATK increased!"
        self.message_timer = 0.6

    def _use_potion_weaken(self):
        # decrease enemy monster atk by 10 (minimum 1); consumes one Weaken Potion from bag
        if self.state != "player_turn":
            return
        if not self.enemy_monster:
            return
        items = getattr(self.game_manager, 'bag')._items_data
        idx = next((i for i, it in enumerate(items) if it.get('name','').lower() == 'weaken potion'), None)
        if idx is None or items[idx].get('count', 0) <= 0:
            self.message = "No Weaken Potion left"
            self.message_timer = 0.6
            return
        # consume
        items[idx]['count'] = max(0, int(items[idx].get('count', 0)) - 1)
        new_atk = max(1, int(self.enemy_monster.get("atk", 1)) - 10)
        delta = int(self.enemy_monster.get("atk", 1)) - new_atk
        self.enemy_monster["atk"] = new_atk
        self.message = f"Enemy ATK -{delta}!"
        self.message_timer = 0.6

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
            # draw potion buttons and labels (show remaining counts)
            # get counts from bag items
            def _count(name: str) -> int:
                try:
                    items = getattr(self.game_manager, 'bag')._items_data
                except Exception:
                    return 0
                for it in items:
                    if it.get('name', '').lower() == name.lower():
                        return int(it.get('count', 0))
                return 0

            hp_c = _count('recover potion') or _count('potion')
            atk_c = _count('atk potion')
            weak_c = _count('weaken potion')

            self.potion_hp_button.draw(screen)
            self.potion_atk_button.draw(screen)
            self.potion_weaken_button.draw(screen)
            # draw Attack and Escape buttons (actual buttons)
            self.attack_button.draw(screen)
            self.run_button.draw(screen)
            # draw labels with counts aligned to buttons
            bx, by = self.potion_hp_button.hitbox.topleft
            Font = pg.font.Font ("assets/fonts/Minecraft.ttf", 20)
            screen.blit(Font.render(f"Heal ({hp_c})", True, (0, 0, 0)), (bx + 8, by + 12))
            bx, by = self.potion_atk_button.hitbox.topleft
            screen.blit(Font.render(f"ATK+ ({atk_c})", True, (0, 0, 0)), (bx + 8, by + 12))
            bx, by = self.potion_weaken_button.hitbox.topleft
            screen.blit(Font.render(f"Weaken ({weak_c})", True, (0, 0, 0)), (bx + 8, by + 12))
            # draw attack/run labels using their positions
            bx, by = self.attack_button.hitbox.topleft
            screen.blit (Font.render ("Attack", True, (0, 0, 0)), (bx + 8, by + 12))
            bx, by = self.run_button.hitbox.topleft
            screen.blit (Font.render ("Escape", True, (0, 0, 0)), (bx + 8, by + 12))

        # enemy area: right-top (shifted slightly left)
        enemy_x = width - 420
        enemy_y = 40
        self._draw_monster_block(screen, self.enemy_monster, enemy_x, enemy_y, "ENEMY")

        # player area: left-bottom
        player_x = 40
        player_y = height - 180
        self._draw_monster_block(screen, self.player_monster, player_x, player_y, "PLAYER")

        # message area (center)
        if self.message:
            text_surf = self.font.render(self.message, True, (0, 0, 0))
            rect = text_surf.get_rect(center=(width // 2, height // 2 + 100))
            screen.blit(text_surf, rect)

        # if selecting, draw selection UI
        if self.state == "select_monster":
            self._draw_selection_ui(screen, width, height)
            return

    def _draw_monster_block(self, screen, mon, x, y, label):
        # handle missing monster (e.g., before selection)
        if mon is None:
            txt = self.font.render(f"{label}: ---", True, (0, 0, 0))
            screen.blit(txt, (x, y))
            return
        # sprite
        sprite_path = mon.get("sprite_path", "")
        sprite_size = (GameSettings.TILE_SIZE * 2, GameSettings.TILE_SIZE * 2)
        try:
            spr = Sprite(sprite_path, sprite_size)
        except Exception:
            spr = None

        # layout: sprite on left, texts on right
        tx = x + (spr.rect.width + 12 if spr else 0) + 8

        # name and label
        name = mon.get("name", "???")
        title_txt = self.font.render(f"{label}: {name}", True, (0, 0, 0))
        screen.blit(title_txt, (tx, y))

        # other stats
        atk = int(mon.get("atk", 0))
        prop = mon.get("prop", "")
        level = int(mon.get("level", 1))
        atk_txt = self.font.render(f"ATK: {atk}", True, (0, 0, 0))
        prop_txt = self.font.render(f"PROP: {prop}", True, (0, 0, 0))
        lvl_txt = self.font.render(f"LV: {level}", True, (0, 0, 0))
        # layout: place atk, prop, level on same line with more spacing to avoid overlap
        screen.blit(atk_txt, (tx, y + 22))
        screen.blit(prop_txt, (tx + 140, y + 22))
        screen.blit(lvl_txt, (tx + 280, y + 22))

        # hp bar
        hp = int(mon.get("hp", 0))
        max_hp = int(mon.get("max_hp", 1))
        bar_w = 220
        bar_h = 18
        ratio = max(0.0, min(1.0, hp / max_hp))
        pg.draw.rect(screen, (100, 100, 100), (tx, y + 48, bar_w, bar_h))
        pg.draw.rect(screen, (50, 200, 50), (tx, y + 48, int(bar_w * ratio), bar_h))
        hp_txt = self.font.render(f"HP: {hp}/{max_hp}", True, (0, 0, 0))
        screen.blit(hp_txt, (tx + bar_w + 8, y + 44))

        # draw sprite after texts to respect rect
        if spr:
            spr.rect.topleft = (x, y)
            spr.draw(screen)

    # ---------- Selection UI helpers ----------
    def _create_selection_buttons(self):
        # create buttons for each monster in player's bag
        monsters = getattr(self.game_manager, 'bag')._monsters_data
        sw = GameSettings.SCREEN_WIDTH
        sh = GameSettings.SCREEN_HEIGHT
        # layout: vertical list centered
        start_x = sw // 2 - 260
        start_y = sh // 2 - 120
        gap_y = 100
        btn_w = 520
        btn_h = 80

        def make_onclick(mon, idx):
            def _select():
                # choose this monster (record index) and begin player turn
                m = deepcopy(mon)
                m['hp'] = int(m.get('hp', m.get('max_hp', 1)))
                m['max_hp'] = int(m.get('max_hp', m['hp']))
                self.player_monster = m
                self._selected_mon_index = idx
                self.state = 'player_turn'
                # clear selection UI
                self._select_buttons = []
                self._selection_created = False
            return _select

        for i, mon in enumerate(monsters):
            x = start_x
            y = start_y + i * gap_y
            # create a button for the whole entry (initial y; will be repositioned each frame)
            btn = Button(
                "UI/raw/UI_Flat_Button01a_4.png",
                "UI/raw/UI_Flat_Button01a_1.png",
                x, y, btn_w, btn_h,
                make_onclick(mon, i)
            )
            # store base positions for scrolling
            self._select_buttons.append((btn, mon, x, y))

        self._selection_created = True
        # compute max scroll offset
        total_h = len(monsters) * gap_y
        visible_h = sh - start_y - 80
        self._selection_max_offset = max(0, total_h - visible_h)

    def _draw_selection_ui(self, screen, width, height):
        # draw title
        title = self.font.render("Choose your monster", True, (0, 0, 0))
        screen.blit(title, (width // 2 - title.get_width() // 2, 40))

        # draw each button and monster info
        for entry in self._select_buttons:
            btn, mon, base_x, base_y = entry
            btn.draw(screen)
            # draw sprite and stats inside the button area
            rect = btn.hitbox
            # monster sprite
            sprite_path = mon.get('sprite_path', '')
            try:
                spr = Sprite(sprite_path, (64, 64))
            except Exception:
                spr = None
            if spr:
                spr.rect.topleft = (rect.x + 8, rect.y + (rect.height - 64)//2)
                spr.draw(screen)
            # stats text
            name_txt = self.font.render(str(mon.get('name', '')), True, (0, 0, 0))
            atk_txt = self.font.render(f"ATK: {int(mon.get('atk', 0))}", True, (0, 0, 0))
            prop_txt = self.font.render(f"PROP: {mon.get('prop', '')}", True, (0, 0, 0))
            hp = int(mon.get('hp', mon.get('max_hp', 1)))
            max_hp = int(mon.get('max_hp', hp))
            hp_txt = self.font.render(f"HP: {hp}/{max_hp}", True, (0, 0, 0))
            # positions
            tx = rect.x + 80
            ty = rect.y + 10
            screen.blit(name_txt, (tx, ty))
            screen.blit(atk_txt, (tx, ty + 20))
            screen.blit(prop_txt, (tx + 100, ty + 20))
            # draw hp bar under texts
            bar_x = tx
            bar_y = rect.y + rect.height - 26
            bar_w = 300
            bar_h = 14
            ratio = max(0.0, min(1.0, hp / max_hp))
            pg.draw.rect(screen, (120, 120, 120), (bar_x, bar_y, bar_w, bar_h))
            pg.draw.rect(screen, (50, 200, 50), (bar_x, bar_y, int(bar_w * ratio), bar_h))
            screen.blit(hp_txt, (bar_x + bar_w + 8, bar_y))