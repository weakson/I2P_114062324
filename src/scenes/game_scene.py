import pygame as pg
import random
import threading
import time

from src.interface.components.slider import Slider
from src.interface.components.checkbox import Checkbox
from src.scenes.scene import Scene
from src.core import GameManager, OnlineManager
from src.utils import Logger, PositionCamera, GameSettings, Position
from src.core.services import sound_manager, scene_manager
from src.sprites import Sprite
from src.entities.remote_player import RemotePlayer
from typing import override, Dict, Tuple
from src.interface.components import Button
from src.interface.components.chat_overlay import ChatOverlay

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
        # Remote players container (id -> RemotePlayer)
        self.remote_players: dict[int, RemotePlayer] = {}
        self._chat_bubbles: Dict[int, Tuple[str, str]] = {}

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
        self._chat_overlay = ChatOverlay(
            # send_callback=lambda txt: self.online_manager.send_chat_(txt) if self.online_manager else False,
            # get_messages=lambda n: self.online_manager.get_recent_chat(n) if self.online_manager else [],
            send_callback=self._send_chat,
            get_messages=self._get_messages,
        )
        # Backpack item UI state
        self._backpack_item_buttons: list[Button] = []
        self._use_target_buttons: list[Button] = []
        self._pending_item_index: int | None = None

    def _send_chat(self, txt: str) -> bool:
        try:
            if self.online_manager:
                return self.online_manager.send_chat(txt)
            # offline: show locally as a bubble and return True so input clears
            pid = 0
            self._chat_bubbles[pid] = (txt, time.monotonic() + 5.0)
            return True
        except Exception:
            return False

    def _get_messages(self, n: int) -> list[dict]:
        if self.online_manager:
            try:
                return self.online_manager.get_recent_chat(n)
            except Exception:
                return []
        # offline: synthesize simple message dicts from current local bubbles
        msgs = []
        for pid, (text, _) in list(self._chat_bubbles.items()):
            msgs.append({"id": 0, "from": pid, "text": text})
        return msgs[-n:]
        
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
        # Stop online manager if exists
        if self.online_manager:
            self.online_manager.exit()
        
    @override
    def update(self, dt: float):
        # Check if there is assigned next scene
        self.game_manager.try_switch_map()
        
        # Update player and other data
        if self.game_manager.player:
            self.game_manager.player.update(dt)
        pos = self.game_manager.player.position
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

        # Backpack overlay: build and update item buttons and target buttons
        if self.show_overlay == "backpack":
            # item buttons (right column)
            # moved further right per request
            start_x = 820
            start_y = 185
            line_height = 60
            items = self.game_manager.bag._items_data
            self._backpack_item_buttons = []
            for i, item in enumerate(items):
                y = start_y + i * line_height
                # only create a "Use" button for the Evolution Potion (背包內可用)
                name = item.get("name", "").lower()
                if name in ("evolution potion", "進化藥水"):
                    def make_click(idx: int):
                        return lambda idx=idx: self._start_using_item(idx)
                    btn = Button(
                        "UI/raw/UI_Flat_Button01a_4.png",
                        "UI/raw/UI_Flat_Button01a_1.png",
                        start_x, y, 100, 40,
                        make_click(i)
                    )
                    self._backpack_item_buttons.append(btn)
                    btn.update(dt)

            # if using an item, show target buttons over monsters
            # if using an item, show target buttons over monsters
            if self._pending_item_index is not None:
                monsters = self.game_manager.bag._monsters_data
                start_xm = 260
                start_ym = 155
                mon_line = 80
                if not self._use_target_buttons:
                    self._use_target_buttons = []
                    for j, _ in enumerate(monsters):
                        my = start_ym + j * mon_line
                        def make_target(idx: int):
                            return lambda idx=idx: self._apply_item_to_mon(idx)
                        # small button to the right of monster block (moved further right)
                        # move target button slightly left (closer to monster)
                        b = Button(
                            "UI/raw/UI_Flat_Button01a_4.png",
                            "UI/raw/UI_Flat_Button01a_1.png",
                            start_xm + 320, my + 20, 80, 30,
                            make_target(j)
                        )
                        self._use_target_buttons.append(b)
                for b in self._use_target_buttons:
                    b.update(dt)
        
        # TODO: UPDATE CHAT OVERLAY:

        if self._chat_overlay:
            # if self.input_manager.key_down(pg.K_t) and self.input_manager.key_down(pg.K_LCTRL):
            # if pg.key.get_pressed()[pg.K_t] and pg.key.get_pressed()[pg.K_LCTRL]:
            if pg.key.get_pressed()[pg.K_t]:
                self._chat_overlay.open()
            self._chat_overlay.update(dt)
        # Update chat bubbles from recent messages

        # This part's for the chatting feature, we've made it for you.
        if self.online_manager:
            try:
                msgs = self.online_manager.get_recent_chat(50)
                max_id = self._last_chat_id_seen
                now = time.monotonic()
                for m in msgs:
                    mid = int(m.get("id", 0))
                    if mid <= self._last_chat_id_seen:
                        continue
                    sender = int(m.get("from", -1))
                    text = str(m.get("text", ""))
                    if sender >= 0 and text:
                        self._chat_bubbles[sender] = (text, now + 5.0)
                    if mid > max_id:
                        max_id = mid
                self._last_chat_id_seen = max_id
            except Exception:
                pass

        if self.game_manager.player is not None and self.online_manager is not None:
            # send local player position to server
            _ = self.online_manager.update(
                self.game_manager.player.position.x,
                self.game_manager.player.position.y,
                self.game_manager.current_map.path_name
            )

            # synchronize remote players list (thread-safe read)
            try:
                list_online = self.online_manager.get_list_players()
            except Exception:
                list_online = []

            seen_ids: set[int] = set()
            for p in list_online:
                pid = int(p.get("id")) if p.get("id") is not None else None
                if pid is None:
                    continue
                # only consider players on the same map
                if p.get("map") != self.game_manager.current_map.path_name:
                    continue
                # skip ourselves
                if self.online_manager.player_id == pid:
                    continue
                seen_ids.add(pid)
                if pid not in self.remote_players:
                    self.remote_players[pid] = RemotePlayer(pid, float(p.get("x", 0)), float(p.get("y", 0)))
                else:
                    self.remote_players[pid].target_position = Position(float(p.get("x", 0)), float(p.get("y", 0)))
                # advance remote player's internal update for smoothing
                try:
                    self.remote_players[pid].update(dt)
                except Exception:
                    pass

            # remove disconnected or disappeared remotes
            for rid in list(self.remote_players.keys()):
                if rid not in seen_ids:
                    del self.remote_players[rid]
        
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
        if self._chat_overlay:
            self._chat_overlay.draw(screen)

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
                    hp = int(m.get("hp", 0))
                    max_hp = int(m.get("max_hp", hp if hp>0 else 1))
                    Img = Sprite (m["sprite_path"], (60, 60))
                    # sprite
                    screen.blit (Img.image, (start_x + 15, y))
                    # stats: name / level
                    screen.blit (font.render(Name, True, (0,0,0)), (start_x + 80, y + 6))
                    screen.blit (font.render(f"Level: {Level}", True, (0,0,0)), (start_x + 80, y + 26))
                    # atk and prop
                    screen.blit (font.render(f"ATK: {int(m.get('atk',0))}", True, (0,0,0)), (start_x + 220, y + 6))
                    screen.blit (font.render(f"PROP: {m.get('prop','')}", True, (0,0,0)), (start_x + 220, y + 26))
                    # hp bar
                    bar_x = start_x + 80
                    bar_y = y + 42
                    bar_w = 150
                    bar_h = 12
                    ratio = max(0.0, min(1.0, hp / max_hp))
                    pg.draw.rect(screen, (120,120,120), (bar_x, bar_y, bar_w, bar_h))
                    pg.draw.rect(screen, (50,200,50), (bar_x, bar_y, int(bar_w * ratio), bar_h))
                    screen.blit (font.render(f"HP: {hp}/{max_hp}", True, (0,0,0)), (bar_x + bar_w + 8, bar_y))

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

                # draw item buttons
                try:
                    for btn in self._backpack_item_buttons:
                        btn.draw(screen)
                        # draw "Use" label centered on the button
                        try:
                            lab = pg.font.Font("assets/fonts/Minecraft.ttf", 14)
                        except Exception:
                            lab = pg.font.Font(None, 14)
                        label_s = lab.render("Use", True, (0,0,0))
                        bx, by = btn.hitbox.topleft
                        bw, bh = btn.hitbox.size
                        screen.blit(label_s, (bx + (bw - label_s.get_width())//2, by + (bh - label_s.get_height())//2))
                except Exception:
                    pass

                # if selecting target for an item, draw target buttons near monsters
                if self._pending_item_index is not None:
                    try:
                        for b in self._use_target_buttons:
                            b.draw(screen)
                            # draw small label "Use" on the button
                            try:
                                lab = pg.font.Font("assets/fonts/Minecraft.ttf", 14)
                            except Exception:
                                lab = pg.font.Font(None, 14)
                            label_s = lab.render("Use", True, (0,0,0))
                            bx, by = b.hitbox.topleft
                            bw, bh = b.hitbox.size
                            screen.blit(label_s, (bx + (bw - label_s.get_width())//2, by + (bh - label_s.get_height())//2))
                    except Exception:
                        pass

        
        # draw remote players
        if self.remote_players and self.game_manager.player:
            for rp in self.remote_players.values():
                try:
                    rp.draw(screen, camera)
                except Exception:
                    pass

            try:
                self._draw_chat_bubbles(screen)
            except Exception:
                pass

    def _draw_chat_bubbles(self, screen: pg.Surface, camera: PositionCamera) -> None:
            # Note: this function was moved into the class scope by patching.
            if not self.online_manager:
                return

            # REMOVE EXPIRED BUBBLES
            now = time.monotonic()
            expired = [pid for pid, (_, ts) in list(self._chat_bubbles.items()) if ts <= now]
            for pid in expired:
                try:
                    del self._chat_bubbles[pid]
                except KeyError:
                    pass
            if not self._chat_bubbles:
                return

            # determine local player id if available
            local_pid = self.online_manager.player_id if self.online_manager else None

            # prepare font
            try:
                font = pg.font.Font("assets/fonts/Minecraft.ttf", 14)
            except Exception:
                font = pg.font.Font(None, 14)

            # draw bubbles for each stored message
            for pid, (text, _) in list(self._chat_bubbles.items()):
                # find world position for pid
                world_pos = None
                if pid == local_pid:
                    if self.game_manager.player:
                        world_pos = self.game_manager.player.position
                else:
                    rp = self.remote_players.get(pid)
                    if rp:
                        world_pos = rp.position
                    else:
                        # fallback to online_manager listing
                        try:
                            lst = self.online_manager.get_list_players()
                            entry = next((e for e in lst if int(e.get("id", -1)) == pid), None)
                            if entry and entry.get("map") == self.game_manager.current_map.path_name:
                                world_pos = Position(float(entry.get("x", 0)), float(entry.get("y", 0)))
                        except Exception:
                            world_pos = None

                if world_pos is None:
                    continue

                # draw the bubble above the player's head
                try:
                    self._draw_chat_bubble_for_pos(screen, camera, world_pos, text, font)
                except Exception:
                    pass

    def _draw_chat_bubble_for_pos(self, screen: pg.Surface, camera: PositionCamera, world_pos: Position, text: str, font: pg.font.Font):
        # Convert world position to screen position
        screen_pos = camera.transform_position_as_position(world_pos)
        # place bubble a bit above the player sprite
        offset_y = GameSettings.TILE_SIZE + 8
        x = int(screen_pos.x)
        y = int(screen_pos.y) - offset_y

        # render text
        txt_surf = font.render(text, True, (0, 0, 0))
        pad = 6
        w = txt_surf.get_width() + pad * 2
        h = txt_surf.get_height() + pad * 2

        # center bubble horizontally on player
        bx = x - w // 2
        by = y - h

        # create a semi-transparent surface for bubble
        surf = pg.Surface((w, h), pg.SRCALPHA)
        surf.fill((255, 255, 255, 220))
        # draw border
        pg.draw.rect(surf, (0, 0, 0, 200), surf.get_rect(), 1)
        # blit text onto bubble surface
        surf.blit(txt_surf, (pad, pad))

        # blit bubble to screen
        screen.blit(surf, (bx, by))

    # ----------------- Item usage helpers -----------------
    def _start_using_item(self, item_index: int) -> None:
        # begin the item usage flow (select a monster target)
        items = self.game_manager.bag._items_data
        if item_index < 0 or item_index >= len(items):
            return
        if items[item_index].get("count", 0) <= 0:
            return
        # only allow potion-like items from backpack (e.g., Recover/Atk/Weaken/Evolution)
        if 'potion' not in items[item_index].get("name", "").lower():
            return
        self._pending_item_index = item_index
        self._use_target_buttons = []

    def _apply_item_to_mon(self, monster_index: int) -> None:
        if self._pending_item_index is None:
            return
        items = self.game_manager.bag._items_data
        monsters = self.game_manager.bag._monsters_data
        ii = self._pending_item_index
        if ii < 0 or ii >= len(items):
            self._pending_item_index = None
            return
        if monster_index < 0 or monster_index >= len(monsters):
            return


        item = items[ii]
        name = item.get("name", "").lower()
        if 'potion' not in name or item.get("count", 0) <= 0:
            self._pending_item_index = None
            return

        mon = monsters[monster_index]
        # Evolution Potion: multiply atk and max_hp by 1.5, set hp to max_hp, change sprite to a random different one
        if name == 'evolution potion' or name == '進化藥水':
            # multiply atk and max_hp
            atk = int(mon.get('atk', 1))
            max_hp = int(mon.get('max_hp', mon.get('hp', 1)))
            new_atk = max(1, int(atk * 1.5))
            new_max_hp = max(1, int(max_hp * 1.5))
            mon['atk'] = new_atk
            mon['max_hp'] = new_max_hp
            mon['hp'] = new_max_hp
            # choose a new sprite randomly from menusprite1..16 that is different from current
            candidates = [f"menu_sprites/menusprite{n}.png" for n in range(1, 17)]
            cur_sprite = mon.get('sprite_path', '')
            choices = [c for c in candidates if c != cur_sprite]
            if choices:
                mon['sprite_path'] = random.choice(choices)
        else:
            # default generic potion: heal 10 hp (up to max)
            cur = int(mon.get("hp", 0))
            max_hp = int(mon.get("max_hp", cur))
            heal = min(10, max_hp - cur)
            mon["hp"] = cur + heal

        # consume item
        item["count"] = max(0, item.get("count", 0) - 1)

        # clear pending state
        self._pending_item_index = None
        self._use_target_buttons = []