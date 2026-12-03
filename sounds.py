"""
Sound effects and background music, synthesised in code (no audio files needed).

Requires pygame for audio playback:   pip install pygame
If pygame is missing, the game simply runs silently.
"""
import os
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import numpy as np

import settings as s


class SoundManager:

    def __init__(self):
        self.enabled = s.SOUND_ENABLED
        self.ready = False
        self.sounds = {}
        self.hit_sounds = []

        try:
            import pygame
            pygame.mixer.init(44100, -16, 2, 512)
            self.pygame = pygame
            self.rate, _, self.channels = pygame.mixer.get_init()
            pygame.mixer.set_reserved(1)                 # channel 0 is only for music
            self.music_channel = pygame.mixer.Channel(0)
            self._fading_out = False
            self._build_sounds()
            self._build_music()
            self.ready = True
        except Exception as error:   # missing pygame, no audio device, etc.
            print(f"Sound disabled ({error}). Install it with: pip install pygame")

    # ------------------------------------------------------------------
    # Synthesis helpers
    # ------------------------------------------------------------------
    def _tone(self, freq, duration, wave="sine", volume=0.6, sweep_to=None, harmonic=0.0):
        n = int(self.rate * duration)
        t = np.arange(n) / self.rate
        if sweep_to is not None:
            freqs = np.linspace(freq, sweep_to, n)
            phase = 2 * np.pi * np.cumsum(freqs) / self.rate
        else:
            phase = 2 * np.pi * freq * t

        if wave == "triangle":
            y = (2 / np.pi) * np.arcsin(np.sin(phase))
        else:
            y = np.sin(phase)
        if harmonic:
            y = y + harmonic * np.sin(2 * phase)

        attack = np.minimum(1.0, t / 0.004)              # tiny fade-in avoids clicks
        decay = np.exp(-5.0 * t / duration)              # natural fade-out
        return y * attack * decay * volume

    def _make(self, wave_data):
        """Convert a float waveform (-1..1) into a pygame Sound."""
        data = (np.clip(wave_data, -1, 1) * 32767).astype(np.int16)
        if self.channels == 2:
            data = np.column_stack([data, data])
        return self.pygame.mixer.Sound(buffer=data.tobytes())

    def _build_sounds(self):
        # Paddle hits: four pitches, higher as the rally gets faster
        self.hit_sounds = [
            self._make(self._tone(500 + i * 120, 0.11, harmonic=0.35, volume=0.55))
            for i in range(4)
        ]

        # Wall bounce: softer and lower
        self.sounds["wall"] = self._make(self._tone(300, 0.07, wave="triangle", volume=0.45))

        # Goal: a falling "wah-wah"
        self.sounds["goal"] = self._make(
            self._tone(560, 0.45, wave="triangle", sweep_to=150, volume=0.7)
        )

        # Win: rising arpeggio then a bright chord
        notes = [523.25, 659.25, 783.99, 1046.5]          # C5 E5 G5 C6
        parts = [self._tone(f, 0.14, harmonic=0.3, volume=0.55) for f in notes]
        chord_len = 0.9
        chord = sum(self._tone(f, chord_len, wave="triangle", volume=0.18)
                    for f in (523.25, 659.25, 783.99, 1046.5))
        self.sounds["win"] = self._make(np.concatenate(parts + [chord]))

        for snd in list(self.sounds.values()) + self.hit_sounds:
            snd.set_volume(s.SOUND_VOLUME)

    # ------------------------------------------------------------------
    # Background music
    # ------------------------------------------------------------------
    @staticmethod
    def _midi_to_hz(midi):
        return 440.0 * 2 ** ((midi - 69) / 12)

    def _note(self, midi, duration, volume, kind="pad", attack=0.8, release=1.2, detune=0.0):
        """One soft note. 'pad' = slow swell, 'pluck' = quick attack, gentle fade."""
        freq = self._midi_to_hz(midi)
        total = duration + release
        n = int(self.rate * total)
        t = np.arange(n) / self.rate
        y = np.sin(2 * np.pi * freq * t)
        if detune:   # a second slightly-detuned voice gives a warm, chorus-like pad
            y = 0.5 * (y + np.sin(2 * np.pi * freq * (1 + detune) * t))
        if kind == "pad":
            env = np.minimum(1.0, t / attack)
            tail = np.clip(1 - (t - duration) / release, 0, 1) ** 2
            env = env * np.where(t < duration, 1.0, tail)
        else:
            env = np.minimum(1.0, t / 0.01) * np.exp(-4.0 * t / total)
        return y * env * volume

    @staticmethod
    def _mix_into(buf, start, mono, pan=0.5):
        """Add a mono note into the stereo loop buffer, wrapping around the end
        so the loop point is seamless."""
        left, right = np.cos(pan * np.pi / 2), np.sin(pan * np.pi / 2)
        stereo = np.column_stack([mono * left, mono * right])
        n, end = len(buf), start + len(stereo)
        if end <= n:
            buf[start:end] += stereo
        else:
            first = n - start
            buf[start:] += stereo[:first]
            buf[:end - n] += stereo[first:]

    def _build_music(self):
        """A slow, calm loop: Am - F - C - G - Am - F - G - C (about 27 seconds)."""
        beat = 60.0 / 72                      # 72 beats per minute
        chord_len = 4 * beat
        # (bass note, chord notes) as MIDI numbers
        chords = [
            (45, [57, 60, 64]),   # Am
            (41, [53, 57, 60]),   # F
            (48, [60, 64, 67]),   # C
            (43, [55, 59, 62]),   # G
            (45, [57, 60, 64]),   # Am
            (41, [53, 57, 60]),   # F
            (43, [55, 59, 62]),   # G
            (48, [60, 64, 67]),   # C
        ]
        buf = np.zeros((int(self.rate * chord_len * len(chords)), 2))

        for i, (bass, notes) in enumerate(chords):
            start = int(self.rate * chord_len * i)

            for m in notes:                                   # warm pad
                self._mix_into(buf, start,
                               self._note(m, chord_len, 0.10, "pad", 0.9, 1.2, detune=0.004))
            self._mix_into(buf, start,                        # deep, quiet bass
                           self._note(bass, chord_len, 0.17, "pad", 0.4, 0.8))

            tones = [notes[0] + 12, notes[1] + 12, notes[2] + 12, notes[0] + 24]
            for j, idx in enumerate([0, 1, 2, 3, 2, 1, 2, 1]):   # gentle arpeggio
                note_start = start + int(self.rate * (beat / 2) * j)
                pluck = self._note(tones[idx], 0.5, 0.06 if j % 2 else 0.08, "pluck", release=0.9)
                self._mix_into(buf, note_start, pluck, 0.35 if j % 2 == 0 else 0.65)

        buf *= 0.9 / np.abs(buf).max()                        # normalise, no clipping
        data = (buf * 32767).astype(np.int16)
        if self.channels == 1:
            data = data.mean(axis=1).astype(np.int16)
        self.music = self.pygame.mixer.Sound(buffer=data.tobytes())

    def _music_volume(self):
        return s.MUSIC_VOLUME if self.enabled else 0.0

    def start_music(self, fade_ms=2500):
        """Start the loop (no-op if it is already playing)."""
        if not (self.ready and s.MUSIC_ENABLED):
            return
        if self.music_channel.get_busy():
            if not self._fading_out:
                return
            self.music_channel.stop()                  # restart requested mid fade-out
        self._fading_out = False
        self.music_channel.set_volume(self._music_volume())
        self.music_channel.play(self.music, loops=-1, fade_ms=fade_ms)

    def stop_music(self, fade_ms=1500):
        if self.ready and self.music_channel.get_busy():
            self._fading_out = True
            self.music_channel.fadeout(fade_ms)

    # ------------------------------------------------------------------
    def toggle_mute(self):
        self.enabled = not self.enabled
        if self.ready:
            self.music_channel.set_volume(self._music_volume())
        return self.enabled

    def play(self, name, level=0.0):
        """name: 'hit', 'wall', 'goal', 'win' or 'restart'.  level (0-1) sets the pitch of 'hit'."""
        if not self.ready:
            return
        if name == "restart":            # new game: bring the music in
            self.start_music()
            return
        if name == "win":                # game over: fade the music out
            self.stop_music()
        if not self.enabled:
            return
        if name == "hit":
            index = min(len(self.hit_sounds) - 1, int(level * len(self.hit_sounds)))
            self.hit_sounds[index].play()
        elif name in self.sounds:
            self.sounds[name].play()