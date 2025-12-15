import pygame as pg
from src.utils import load_sound, GameSettings

class SoundManager:
    def __init__(self):
        pg.mixer.init()
        pg.mixer.set_num_channels(GameSettings.MAX_CHANNELS)
        self.current_bgm = None
        self.is_muted = False
        self.volume = 0.7
        
    def play_bgm(self, filepath: str):
        if self.current_bgm:
            self.current_bgm.stop()
        audio = load_sound(filepath)
        audio.set_volume(GameSettings.AUDIO_VOLUME)
        audio.play(-1)
        self.current_bgm = audio
        
    def pause_all(self):
        pg.mixer.pause()

    def resume_all(self):
        pg.mixer.unpause()
        
    def play_sound(self, filepath):
        sound = load_sound(filepath)
        sound.set_volume(self.volume)
        sound.play()
    
    def set_volume (self, volume):
        self.volume = volume
        if not self.is_muted:
            for i in range (pg.mixer.get_num_channels()):
                ch = pg.mixer.Channel(i)
                ch.set_volume(self.volume)
    
    def set_muted (self):
        if self.is_muted:
            self.is_muted = False
            for i in range (pg.mixer.get_num_channels()):
                ch = pg.mixer.Channel(i)
                ch.set_volume(self.volume)
        else:
            self.is_muted = True
            for i in range (pg.mixer.get_num_channels()):
                ch = pg.mixer.Channel(i)
                ch.set_volume(0.0)

    def stop_all_sounds(self):
        pg.mixer.stop()
        self.current_bgm = None