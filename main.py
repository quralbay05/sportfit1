import base64
import copy
import json
import threading
import time

import flet as ft
import flet.canvas as cv

from calories import CalorieError, estimate_calories, format_result
from i18n import LANGS, make_t
from rig import Rig
from workouts import TODAY, WORKOUTS

LIME = "#c8ff51"
MUTED = "#9ba79f"
PANEL = "#1b211e"
HERO = "#202a23"
DEFAULT = {"name": "", "avatar": "", "gif": "", "food": "",
           "sessions": 0, "minutes": 0, "notes": [], "lang": "ru"}
TAB_ICONS = [ft.Icons.HOME, ft.Icons.FITNESS_CENTER, ft.Icons.RESTAURANT,
             ft.Icons.NOTES, ft.Icons.PERSON]
TAB_KEYS = ["home", "train", "nutrition", "notes", "profile"]


def fmt(seconds):
    seconds = int(seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class App:
    def __init__(self, page: ft.Page):
        self.page = page
        self.data = self.load()
        self.t = make_t(self.data["lang"])
        self.rig = Rig()
        self.rig_view = cv.Canvas(width=340, height=360)
        self.workout = TODAY[0]
        self.elapsed = 0.0
        self.running = False
        self.tab = 0
        self.pick_target = None

        page.title = "Sport Fit"
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = "#111413"
        page.padding = 0

        self.picker = ft.FilePicker(on_result=self.on_pick)
        page.overlay.append(self.picker)

        self.body = ft.Container(expand=True, padding=16)
        page.add(self.body)
        self.build_nav()
        self.show(0)
        threading.Thread(target=self.loop, daemon=True).start()

    # ----- данные -----
    def load(self):
        raw = self.page.client_storage.get("profile")
        if not raw:
            return copy.deepcopy(DEFAULT)
        try:
            return {**copy.deepcopy(DEFAULT), **json.loads(raw)}
        except json.JSONDecodeError:
            return copy.deepcopy(DEFAULT)

    def save(self):
        self.page.client_storage.set("profile", json.dumps(self.data, ensure_ascii=False))

    # ----- навигация -----
    def build_nav(self):
        self.page.navigation_bar = ft.NavigationBar(
            selected_index=self.tab,
            on_change=lambda e: self.show(e.control.selected_index),
            destinations=[ft.NavigationBarDestination(icon=icon, label=self.t(key))
                          for icon, key in zip(TAB_ICONS, TAB_KEYS)],
        )

    def show(self, index):
        self.tab = index
        builders = [self.build_home, self.build_train, self.build_nutrition,
                    self.build_notes, self.build_profile]
        self.body.content = ft.Column(builders[index](), expand=True, spacing=14,
                                      scroll=ft.ScrollMode.AUTO)
        self.page.navigation_bar.selected_index = index
        self.page.update()

    # ----- главная -----
    def stat(self, label, value, suffix):
        return ft.Container(
            expand=True, bgcolor=PANEL, border_radius=14, padding=14,
            content=ft.Column([ft.Text(label, color=MUTED, size=12),
                               ft.Text(str(value), size=24, weight=ft.FontWeight.BOLD),
                               ft.Text(suffix, color=MUTED, size=12)], spacing=2),
        )

    def build_home(self):
        t = self.t
        hero = ft.Container(
            bgcolor=HERO, border_radius=18, padding=20,
            content=ft.Column([
                ft.Text(t("hero_eyebrow"), color=LIME, size=11, weight=ft.FontWeight.BOLD),
                ft.Text(t("hero_title"), size=26, weight=ft.FontWeight.BOLD),
                ft.Text(t("tagline"), color="#bdc8bf"),
                ft.FilledButton(t("start"), on_click=lambda _: self.show(1)),
            ], spacing=10),
        )
        stats = ft.Row([
            self.stat(t("sessions"), self.data["sessions"], t("done_short")),
            self.stat(t("minutes_label"), self.data["minutes"], t("unit_min")),
        ], spacing=10)
        cards = []
        for key in TODAY:
            cards.append(ft.Container(
                bgcolor=PANEL, border_radius=14, padding=14,
                on_click=lambda _, k=key: self.open_workout(k),
                content=ft.Row([
                    ft.Column([ft.Text(t("w_" + key), size=16, weight=ft.FontWeight.BOLD),
                               ft.Text(t("d_" + key), color=MUTED, size=12)], expand=True),
                    ft.Text(f"{WORKOUTS[key]['minutes']} min", color=LIME),
                ]),
            ))
        return [hero, stats, ft.Text(t("today"), size=20, weight=ft.FontWeight.BOLD), *cards]

    def open_workout(self, key):
        self.workout = key
        self.elapsed = 0.0
        self.running = False
        self.show(1)

    # ----- тренировка -----
    def build_train(self):
        t = self.t
        self.timer_txt = ft.Text(fmt(self.elapsed), size=40, weight=ft.FontWeight.BOLD)
        self.progress = ft.ProgressBar(value=self.progress_value(), color=LIME, bgcolor="#303832")
        self.start_btn = ft.FilledButton(self.start_label(), on_click=self.toggle)
        self.gif_view = ft.Image(src_base64=self.data["gif"] or None, height=360,
                                 fit=ft.ImageFit.CONTAIN, gapless_playback=True,
                                 visible=bool(self.data["gif"]))
        self.rig_view.visible = not self.data["gif"]
        self.rig_view.shapes = []
        return [
            ft.Text(t("choose"), color=LIME, size=12, weight=ft.FontWeight.BOLD),
            ft.Dropdown(value=self.workout, on_change=self.on_select,
                        options=[ft.dropdown.Option(key=k, text=t("w_" + k)) for k in WORKOUTS]),
            ft.Container(alignment=ft.alignment.center,
                         content=ft.Stack([self.rig_view, self.gif_view])),
            ft.Text(t("d_" + self.workout), color=MUTED),
            self.timer_txt,
            self.progress,
            ft.Row([self.start_btn,
                    ft.OutlinedButton(t("reset"), on_click=self.reset)], spacing=10),
            ft.Text(t("gif_hint"), color=MUTED, size=12),
            ft.OutlinedButton(t("load_gif"), on_click=lambda _: self.pick("gif")),
        ]

    def progress_value(self):
        return min(1.0, self.elapsed / (WORKOUTS[self.workout]["minutes"] * 60))

    def start_label(self):
        if self.running:
            return self.t("pause")
        if self.elapsed >= WORKOUTS[self.workout]["minutes"] * 60:
            return "✓"
        return self.t("resume") if self.elapsed else self.t("start_btn")

    def on_select(self, e):
        self.workout = e.control.value
        self.reset()
        self.show(1)

    def toggle(self, _):
        limit = WORKOUTS[self.workout]["minutes"] * 60
        if not self.running and self.elapsed >= limit:
            self.elapsed = 0.0
        self.running = not self.running
        self.start_btn.text = self.start_label()
        self.page.update()

    def reset(self, _=None):
        self.running = False
        self.elapsed = 0.0
        if self.tab == 1:
            self.timer_txt.value = fmt(0)
            self.progress.value = 0
            self.start_btn.text = self.start_label()
            self.page.update()

    def finish(self):
        self.running = False
        self.data["sessions"] += 1
        self.data["minutes"] += WORKOUTS[self.workout]["minutes"]
        self.save()
        self.page.snack_bar = ft.SnackBar(ft.Text(self.t("done")))
        self.page.snack_bar.open = True

    def loop(self):
        """Фоновый цикл: таймер и анимация, ~12 кадров в секунду."""
        last = time.monotonic()
        while True:
            time.sleep(1 / 12)
            now = time.monotonic()
            dt, last = now - last, now
            try:
                if self.running:
                    self.elapsed += dt
                    if self.elapsed >= WORKOUTS[self.workout]["minutes"] * 60:
                        self.elapsed = WORKOUTS[self.workout]["minutes"] * 60
                        self.finish()
                        self.show(1)
                        continue
                if self.tab == 1 and not self.data["gif"]:
                    self.rig_view.shapes = self.rig.render(
                        WORKOUTS[self.workout]["pose"], self.elapsed, self.running, 340, 360)
                    self.rig_view.update()
                if self.tab == 1:
                    self.timer_txt.value = fmt(self.elapsed)
                    self.progress.value = self.progress_value()
                    self.start_btn.text = self.start_label()
                    self.page.update()
            except Exception:
                # Экран мог быть закрыт или перестроен; цикл продолжается.
                pass

    # ----- питание -----
    def build_nutrition(self):
        t = self.t
        plate = ft.Container(bgcolor=PANEL, border_radius=14, padding=16, content=ft.Column([
            ft.Text(t("plate"), color=LIME, weight=ft.FontWeight.BOLD),
            ft.Text(t("half_veg")), ft.Text(t("quarter_protein")), ft.Text(t("quarter_carb")),
        ], spacing=8))
        around = ft.Container(bgcolor=PANEL, border_radius=14, padding=16, content=ft.Column([
            ft.Text(t("around"), color=LIME, weight=ft.FontWeight.BOLD),
            ft.Text(t("before")), ft.Text(t("after")), ft.Text(t("water")),
        ], spacing=8))
        food = ft.Image(src_base64=self.data["food"] or None, height=200,
                        fit=ft.ImageFit.COVER, border_radius=12,
                        visible=bool(self.data["food"]))
        return [
            ft.Text(t("nutrition_title"), size=22, weight=ft.FontWeight.BOLD),
            plate, around, food,
            ft.Text(getattr(self, "kcal_result", ""), color=LIME, weight=ft.FontWeight.BOLD),
            ft.OutlinedButton(t("add_food"), on_click=lambda _: self.pick("food")),
            ft.Text(t("disclaimer"), color=MUTED, size=12),
        ]

    # ----- заметки -----
    def build_notes(self):
        t = self.t
        self.note_input = ft.TextField(label=t("new_note"), multiline=True, min_lines=2, max_length=2000)
        items = []
        for i, note in enumerate(self.data["notes"]):
            items.append(ft.Container(bgcolor=PANEL, border_radius=12, padding=12, content=ft.Row([
                ft.Column([ft.Text(note.get("created", ""), color=MUTED, size=11),
                           ft.Text(note.get("text", ""))], expand=True),
                ft.IconButton(ft.Icons.DELETE_OUTLINE, on_click=lambda _, idx=i: self.delete_note(idx)),
            ])))
        return [
            ft.Text(t("notes"), size=22, weight=ft.FontWeight.BOLD),
            ft.Text(t("notes_sub"), color=MUTED),
            self.note_input,
            ft.FilledButton(t("save"), on_click=self.add_note),
            *items,
        ]

    def add_note(self, _):
        text = (self.note_input.value or "").strip()
        if not text:
            return
        self.data["notes"].append({"created": time.strftime("%d.%m.%Y %H:%M"), "text": text[:2000]})
        self.save()
        self.show(3)

    def delete_note(self, index):
        del self.data["notes"][index]
        self.save()
        self.show(3)

    # ----- профиль -----
    def build_profile(self):
        t = self.t
        self.name_input = ft.TextField(label=t("name"), value=self.data["name"])
        avatar = ft.Image(src_base64=self.data["avatar"] or None, width=72, height=72,
                          border_radius=36, fit=ft.ImageFit.COVER,
                          visible=bool(self.data["avatar"]))
        stats_text = f"{t('sessions')}: {self.data['sessions']}   {t('minutes_label')}: {self.data['minutes']} {t('unit_min')}"
        return [
            ft.Text(t("profile"), size=22, weight=ft.FontWeight.BOLD),
            ft.Container(bgcolor=PANEL, border_radius=14, padding=16, content=ft.Column([
                ft.Row([avatar, ft.Text(self.data["name"] or t("athlete"), size=18)]),
                self.name_input,
                ft.Row([ft.FilledButton(t("save_name"), on_click=self.save_name),
                        ft.OutlinedButton(t("avatar"), on_click=lambda _: self.pick("avatar"))]),
                ft.Text(stats_text, color=MUTED),
                ft.Text(t("local"), color=MUTED, size=12),
            ], spacing=12)),
            ft.Dropdown(label=t("language"), value=self.data["lang"], on_change=self.on_lang,
                        options=[ft.dropdown.Option(key=k, text=n) for k, n in LANGS]),
        ]

    def save_name(self, _):
        self.data["name"] = self.name_input.value.strip()[:32]
        self.save()
        self.show(4)

    def on_lang(self, e):
        self.data["lang"] = e.control.value
        self.save()
        self.t = make_t(self.data["lang"])
        self.build_nav()
        self.show(4)

    # ----- загрузка файлов (фото, GIF) -----
    def pick(self, kind):
        self.pick_target = kind
        exts = {"avatar": ["png", "jpg", "jpeg"], "gif": ["gif"],
                "food": ["png", "jpg", "jpeg", "gif"]}[kind]
        self.picker.pick_files(allowed_extensions=exts)

    def on_pick(self, e: ft.FilePickerResultEvent):
        if not self.pick_target or not e.files or not e.files[0].path:
            return
        try:
            with open(e.files[0].path, "rb") as handle:
                raw = handle.read()
        except OSError:
            return
        if self.pick_target == "gif" and len(raw) > 3 * 1024 * 1024:
            self.page.snack_bar = ft.SnackBar(ft.Text("GIF 3 MB dan katta bo'lmasligi kerak."))
            self.page.snack_bar.open = True
            self.page.update()
            return
        encoded = base64.b64encode(raw).decode("ascii")
        self.data[self.pick_target] = encoded
        self.save()
        if self.pick_target == "food":
            self.kcal_result = "Hisoblanmoqda..."
            threading.Thread(target=self.calc_food, daemon=True).start()
        self.show(self.tab)

    def calc_food(self):
        """Fonda ovqat fotosidan kaloriyani hisoblaydi (UI qotib qolmasligi uchun)."""
        try:
            self.kcal_result = format_result(estimate_calories(self.data["food"]))
        except CalorieError as e:
            self.kcal_result = str(e)
        except Exception:
            self.kcal_result = "Kaloriyani aniqlab bo'lmadi"
        if self.tab == 2:
            self.show(2)


def main(page: ft.Page):
    App(page)


if __name__ == "__main__":
    ft.app(target=main)
