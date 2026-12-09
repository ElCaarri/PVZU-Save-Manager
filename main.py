import sys
import os
import shutil
import json
import subprocess
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPushButton, QLabel, QFileDialog, 
                             QTextEdit, QMessageBox, QLineEdit, QTabWidget, 
                             QSpinBox, QFormLayout, QGroupBox, QDialog, 
                             QComboBox, QToolButton, QScrollArea, QCheckBox, 
                             QGridLayout)
from PyQt6.QtCore import Qt

# --- LOAD EXTERNAL TRANSLATIONS ---
def get_base_dir():
    """Obtiene el directorio base, compatible con el .exe de PyInstaller"""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def load_translations():
    base_dir = get_base_dir()
    lang_path = os.path.join(base_dir, "lang.json")
    
    try:
        with open(lang_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"ADVERTENCIA: No se pudo cargar lang.json ({e}).")
        return {
            "es": {
                "title": "Error: Falta lang.json", 
                "settings_title": "Error", 
                "set_lang": "Idioma", 
                "btn_save": "Ok", 
                "btn_cancel": "Cancelar"
            }
        }

TRANSLATIONS = load_translations()

# Upgrades (id used in "upgradeprogress", lang key, default text).
# Taken from the items with "kind": "upgrade" in LOOTALMANAC.json.
UPGRADES = [
    ("upgrade_7_slots", "upg_7_slots", "7 Espacios para Plantas"),
    ("upgrade_8_slots", "upg_8_slots", "8 Espacios para Plantas"),
    ("upgrade_starting_sun_lvl1", "upg_start_sun", "Sol Inicial Extra (Nivel 1)"),
    ("upgrade_starting_sun_lvl2", "upg_start_sun_2", "Sol Inicial Extra (Nivel 2)"),
    ("upgrade_sunshovel_lvl1", "upg_sunshovel_1", "Pala de Sol (Nivel 1)"),
    ("upgrade_sunshovel_lvl2", "upg_sunshovel_2", "Pala de Sol (Nivel 2)"),
    ("upgrade_sunshovel_lvl3", "upg_sunshovel_3", "Pala de Sol (Nivel 3)"),
    ("upgrade_sunshovel_lvl4", "upg_sunshovel_4", "Pala de Sol (Nivel 4)"),
    ("upgrade_sunshovel_lvl5", "upg_sunshovel_5", "Pala de Sol (Nivel 5)"),
    ("upgrade_valuablemowers_lvl1", "upg_valuablemowers_1", "Cortacéspedes Valiosos (Nivel 1)"),
    ("upgrade_valuablemowers_lvl2", "upg_valuablemowers_2", "Cortacéspedes Valiosos (Nivel 2)"),
    ("upgrade_mowerlaunch", "upg_mowerlaunch", "Lanzacéspedes"),
    ("upgrade_firstaid", "upg_firstaid", "Primeros Auxilios"),
    ("upgrade_instantrecharge", "upg_instantrecharge", "Recarga Instantánea"),
    ("upgrade_pf_slots_lvl1", "upg_pf_slots_1", "Espacios de Fertilizante (Nivel 1)"),
    ("upgrade_pf_slots_lvl2", "upg_pf_slots_2", "Espacios de Fertilizante (Nivel 2)"),
]

# Worlds that can be completed with one click.
# "gate" is the prefix of the world's keys inside "gateprogress".
WORLD_COMPLETE_INFO = {
    "egypt": {"gate": "EGYPTIAN_GATE_"},
    "pirate": {"gate": "PIRATE_GATE_"},
    "cowboy": {"gate": "COWBOY_GATE_"},
    "kungfu": {"gate": "KUNGFU_GATE_"},
    "future": {"gate": "FUTURE_GATE_"},
    "mausoleum": {"gate": "MAUSOLEUM_GATE_"},
    "palace": {"gate": "PALACE_GATE_"},
    "dark": {"gate": "DARK_GATE_"},
    "beach": {"gate": "BEACH_GATE_"},
}

class SettingsDialog(QDialog):
    def __init__(self, parent=None, current_format="sav", current_lang="es"):
        super().__init__(parent)
        tr = TRANSLATIONS.get(current_lang, TRANSLATIONS["es"])
        self.setWindowTitle(tr.get("settings_title", "Configuración"))
        self.setFixedSize(300, 200)
        
        layout = QVBoxLayout(self)
        
        layout.addWidget(QLabel(tr.get("set_lang", "Idioma:")))
        self.combo_lang = QComboBox()
        self.combo_lang.addItem("Español", "es")
        self.combo_lang.addItem("English", "en")
        self.combo_lang.addItem("中文", "zh")
        
        idx = self.combo_lang.findData(current_lang)
        if idx >= 0:
            self.combo_lang.setCurrentIndex(idx)
            
        layout.addWidget(self.combo_lang)

        layout.addWidget(QLabel(tr.get("set_export_format", "Formato:")))
        self.combo_format = QComboBox()
        self.combo_format.addItem(".sav (Original)", "sav")
        self.combo_format.addItem(".json (Estructurado)", "json")
        
        index = self.combo_format.findData(current_format)
        if index >= 0:
            self.combo_format.setCurrentIndex(index)
            
        layout.addWidget(self.combo_format)
        
        btn_layout = QHBoxLayout()
        btn_save = QPushButton(tr.get("btn_save", "Guardar"))
        btn_save.clicked.connect(self.accept)
        btn_cancel = QPushButton(tr.get("btn_cancel", "Cancelar"))
        btn_cancel.clicked.connect(self.reject)
        
        btn_layout.addWidget(btn_save)
        btn_layout.addWidget(btn_cancel)
        layout.addLayout(btn_layout)

    def get_selected_format(self):
        return self.combo_format.currentData()

    def get_selected_lang(self):
        return self.combo_lang.currentData()

class PVZSaveManager(QMainWindow):
    def __init__(self):
        super().__init__()
        
        self.current_data = {} 
        self.is_updating_ui = False 
        
        local_appdata = os.environ.get('LOCALAPPDATA')
        self.save_dir = os.path.join(local_appdata, 'PVZUniverse2')
        self.save_file_path = os.path.join(self.save_dir, 'savefile.sav')
        
        self.config_file = "manager_config.json"
        self.config_data = self.load_config()
        self.game_exe_path = self.config_data.get("exe_path", "")
        self.export_format = self.config_data.get("export_format", "sav")
        self.current_lang = self.config_data.get("language", "es") 

        # Variables for dynamic plant handling
        self.plant_checkboxes = {}
        self.plant_grid_row = 0
        self.plant_grid_col = 0

        self.init_ui()
        self.load_save_data_from_file()

    def init_ui(self):
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        layout = QVBoxLayout(main_widget)
        self.resize(900, 650)

        exe_layout = QHBoxLayout()
        self.exe_label = QLabel("Ruta del Juego:")
        self.exe_input = QLineEdit(self.game_exe_path)
        self.exe_input.setReadOnly(True)
        
        self.btn_search_exe = QPushButton("Buscar .exe")
        self.btn_search_exe.clicked.connect(self.select_exe)
        
        self.btn_settings = QToolButton()
        self.btn_settings.setText("⚙️ Configuración")
        self.btn_settings.setToolTip("Opciones de exportación")
        self.btn_settings.clicked.connect(self.open_settings)
        
        exe_layout.addWidget(self.exe_label)
        exe_layout.addWidget(self.exe_input)
        exe_layout.addWidget(self.btn_search_exe)
        exe_layout.addWidget(self.btn_settings)
        layout.addLayout(exe_layout)

        btn_layout = QHBoxLayout()
        
        self.btn_play = QPushButton("▶ JUGAR")
        self.btn_play.setObjectName("btnPlay")
        self.btn_play.clicked.connect(self.play_game)
        
        self.btn_import = QPushButton("📥 Importar")
        self.btn_import.clicked.connect(self.import_save)
        
        self.btn_export = QPushButton("📤 Exportar")
        self.btn_export.clicked.connect(self.export_save)

        btn_layout.addWidget(self.btn_play)
        btn_layout.addWidget(self.btn_import)
        btn_layout.addWidget(self.btn_export)
        layout.addLayout(btn_layout)

        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self.on_tab_changed)
        
        self.tab_basic = QWidget()
        self.init_basic_tab()
        self.tabs.addTab(self.tab_basic, "🛠️ Modo Básico")
        
        self.tab_advanced = QWidget()
        self.init_advanced_tab()
        self.tabs.addTab(self.tab_advanced, "💻 Modo Avanzado (JSON)")
        
        layout.addWidget(self.tabs)

        self.btn_save_changes = QPushButton("💾 Guardar Cambios en el Juego")
        self.btn_save_changes.clicked.connect(self.save_to_game_file)
        layout.addWidget(self.btn_save_changes)

        self.apply_css()
        self.retranslate_ui()

    def init_basic_tab(self):
        main_basic_layout = QHBoxLayout(self.tab_basic)
        
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setStyleSheet("QScrollArea { border: none; background-color: transparent; }") 
        
        left_widget = QWidget()
        left_column = QVBoxLayout(left_widget)
        left_column.setContentsMargins(0, 0, 15, 0)
        
        # Resources
        self.group_resources = QGroupBox("Recursos Principales")
        form_resources = QFormLayout(self.group_resources)
        
        self.spin_coins = self.create_spinbox(999999999)
        self.spin_diamonds = self.create_spinbox(999999999)
        self.spin_tacos = self.create_spinbox(9999999) 
        
        self.lbl_coins = QLabel("Monedas:")
        self.lbl_diamonds = QLabel("Gemas (Diamonds):")
        self.lbl_tacos = QLabel("Tacos:")

        form_resources.addRow(self.lbl_coins, self.spin_coins)
        form_resources.addRow(self.lbl_diamonds, self.spin_diamonds)
        form_resources.addRow(self.lbl_tacos, self.spin_tacos)
        
        # World Keys
        self.group_keys = QGroupBox("Llaves de Mundo (World Keys)")
        form_keys = QFormLayout(self.group_keys)
        
        self.world_keys_spins = {}
        self.lbl_keys = {}
        
        worlds = ["egypt", "pirate", "cowboy", "kungfu", "future", "mausoleum", "palace", "dark", "beach", "worldkey"]
        
        for world_key in worlds:
            spin = self.create_spinbox(999)
            self.world_keys_spins[world_key] = spin
            lbl = QLabel(f"Llaves de {world_key}:")
            self.lbl_keys[world_key] = lbl
            form_keys.addRow(lbl, spin)
            
        # Events (Travel Log)
        self.group_events = QGroupBox("Eventos - Tronco del Viaje")
        form_events = QFormLayout(self.group_events)
        
        self.spin_valentines = self.create_spinbox(5)
        self.spin_feastivus = self.create_spinbox(6)
        self.spin_tangerine = self.create_spinbox(5)
        self.spin_birthday = self.create_spinbox(5)
        self.spin_lunar = self.create_spinbox(4) 
        self.spin_birthday2026 = self.create_spinbox(5)
        self.spin_summer = self.create_spinbox(5)
        self.spin_halloween = self.create_spinbox(5)
        
        self.lbl_val = QLabel("San Valentín 2026 (Progreso 0-5):")
        self.lbl_fea = QLabel("Navidad 2025 (Progreso 0-6):")
        self.lbl_tan = QLabel("Tangerine Batter (Progreso 0-5):")
        self.lbl_bday = QLabel("Fiesta de Cumpleaños (Progreso 0-5):")
        self.lbl_lun = QLabel("Año Lunar 2026 (Progreso 0-4):") 
        self.lbl_bday2026 = QLabel("Fiesta Cumpleaños 2026 (Progreso 0-5):")
        self.lbl_summer = QLabel("Noche de Verano 2026 (Progreso 0-5):")
        self.lbl_halloween = QLabel("Halloween 2026 (Progreso 0-5):")

        form_events.addRow(self.lbl_val, self.spin_valentines)
        form_events.addRow(self.lbl_fea, self.spin_feastivus)
        form_events.addRow(self.lbl_tan, self.spin_tangerine)
        form_events.addRow(self.lbl_bday, self.spin_birthday)
        form_events.addRow(self.lbl_lun, self.spin_lunar) 
        form_events.addRow(self.lbl_bday2026, self.spin_birthday2026)
        form_events.addRow(self.lbl_summer, self.spin_summer)
        form_events.addRow(self.lbl_halloween, self.spin_halloween)
        
        # --- Upgrades group ---
        self.group_upgrades = QGroupBox("Mejoras / Potenciadores")
        form_upgrades = QVBoxLayout(self.group_upgrades)
        
        self.upgrade_checks = {}
        for upgrade_id, lang_key, default_text in UPGRADES:
            cb = QCheckBox(default_text)
            self.upgrade_checks[upgrade_id] = cb
            form_upgrades.addWidget(cb)

        # --- Complete worlds ---
        self.group_worlds = QGroupBox("Completar Mundos")
        worlds_layout = QVBoxLayout(self.group_worlds)

        self.chk_world_levels = QCheckBox("Niveles")
        self.chk_world_paths = QCheckBox("Caminos")
        self.chk_world_gates = QCheckBox("Puertas")
        self.chk_world_rewards = QCheckBox("Recompensas")
        for chk in (self.chk_world_levels, self.chk_world_paths,
                    self.chk_world_gates, self.chk_world_rewards):
            chk.setChecked(True)

        world_checks_layout = QGridLayout()
        world_checks_layout.addWidget(self.chk_world_levels, 0, 0)
        world_checks_layout.addWidget(self.chk_world_paths, 0, 1)
        world_checks_layout.addWidget(self.chk_world_gates, 1, 0)
        world_checks_layout.addWidget(self.chk_world_rewards, 1, 1)
        worlds_layout.addLayout(world_checks_layout)

        self.world_buttons = {}
        world_buttons_layout = QGridLayout()
        for idx, world in enumerate(WORLD_COMPLETE_INFO):
            btn = QPushButton(world)
            btn.clicked.connect(lambda checked=False, w=world: self.complete_world(w))
            self.world_buttons[world] = btn
            world_buttons_layout.addWidget(btn, idx // 2, idx % 2)
        worlds_layout.addLayout(world_buttons_layout)

        self.btn_complete_all = QPushButton("Completar TODOS los mundos")
        self.btn_complete_all.clicked.connect(self.complete_all_worlds)
        worlds_layout.addWidget(self.btn_complete_all)

        # --- Profile & progress ---
        self.group_profile = QGroupBox("Perfil y Progreso")
        form_profile = QFormLayout(self.group_profile)

        self.edit_username = QLineEdit()
        self.spin_travel_level = self.create_spinbox(999)
        self.spin_travel_pts = self.create_spinbox(99999999)

        self.lbl_username = QLabel("Nombre de usuario:")
        self.lbl_travel_level = QLabel("Nivel del Tronco del Viaje:")
        self.lbl_travel_pts = QLabel("Puntos del Tronco del Viaje:")

        form_profile.addRow(self.lbl_username, self.edit_username)
        form_profile.addRow(self.lbl_travel_level, self.spin_travel_level)
        form_profile.addRow(self.lbl_travel_pts, self.spin_travel_pts)

        # --- Game settings (difficulty + toggles; hotkeys not included yet) ---
        self.group_settings = QGroupBox("Ajustes del Juego")
        form_settings = QFormLayout(self.group_settings)

        self.edit_difficulty = QLineEdit()
        self.edit_difficulty.setMaxLength(16)
        self.lbl_difficulty = QLabel("Dificultad:")
        form_settings.addRow(self.lbl_difficulty, self.edit_difficulty)

        self.settings_toggles = {}
        self.settings_toggle_lang = {
            "hard_mode": "set_hard_mode",
            "hover_collect": "set_hover_collect",
            "healthbars": "set_healthbars",
            "damage_numbers": "set_damage_numbers",
            "offscreen_zombie_acceleration": "set_offscreen_accel",
            "pause_on_focus_lost": "set_pause_focus",
            "replay_level_dialogue": "set_replay_dialogue",
            "allow_drag_planting": "set_drag_planting",
        }
        for setting_key, lang_key in self.settings_toggle_lang.items():
            cb = QCheckBox(setting_key)
            self.settings_toggles[setting_key] = cb
            form_settings.addRow(cb)

        left_column.addWidget(self.group_resources)
        left_column.addWidget(self.group_profile)
        left_column.addWidget(self.group_keys)
        left_column.addWidget(self.group_events)
        left_column.addWidget(self.group_upgrades)
        left_column.addWidget(self.group_worlds)
        left_column.addWidget(self.group_settings)
        left_column.addStretch() 
        
        left_scroll.setWidget(left_widget) 
        
        # Right Column (Plants)
        right_column = QVBoxLayout()
        
        self.group_plants = QGroupBox("Desbloqueo de Plantas")
        plants_layout = QVBoxLayout(self.group_plants)
        
        plants_btn_layout = QHBoxLayout()
        self.btn_unlock_all = QPushButton("Desbloquear Todas")
        self.btn_unlock_all.clicked.connect(self.unlock_all_plants)
        self.btn_lock_all = QPushButton("Bloquear Todas")
        self.btn_lock_all.clicked.connect(self.lock_all_plants)
        plants_btn_layout.addWidget(self.btn_unlock_all)
        plants_btn_layout.addWidget(self.btn_lock_all)
        plants_layout.addLayout(plants_btn_layout)
        
        self.plants_scroll = QScrollArea()
        self.plants_scroll.setWidgetResizable(True)
        self.plants_scroll_widget = QWidget()
        self.plants_grid_layout = QGridLayout(self.plants_scroll_widget)
        self.plants_scroll.setWidget(self.plants_scroll_widget)
        
        plants_layout.addWidget(self.plants_scroll)
        right_column.addWidget(self.group_plants, stretch=2)

        # --- Achievements ---
        self.achievement_checkboxes = {}
        self.ach_grid_row = 0
        self.ach_grid_col = 0

        self.group_achievements = QGroupBox("Logros")
        ach_layout = QVBoxLayout(self.group_achievements)

        ach_btn_layout = QHBoxLayout()
        self.btn_unlock_all_ach = QPushButton("Desbloquear Todos")
        self.btn_unlock_all_ach.clicked.connect(self.unlock_all_achievements)
        self.btn_lock_all_ach = QPushButton("Bloquear Todos")
        self.btn_lock_all_ach.clicked.connect(self.lock_all_achievements)
        ach_btn_layout.addWidget(self.btn_unlock_all_ach)
        ach_btn_layout.addWidget(self.btn_lock_all_ach)
        ach_layout.addLayout(ach_btn_layout)

        self.ach_scroll = QScrollArea()
        self.ach_scroll.setWidgetResizable(True)
        self.ach_scroll_widget = QWidget()
        self.ach_grid_layout = QGridLayout(self.ach_scroll_widget)
        self.ach_scroll.setWidget(self.ach_scroll_widget)
        ach_layout.addWidget(self.ach_scroll)

        right_column.addWidget(self.group_achievements, stretch=1)

        main_basic_layout.addWidget(left_scroll, stretch=1) 
        main_basic_layout.addLayout(right_column, stretch=2) 

    def init_advanced_tab(self):
        layout = QVBoxLayout(self.tab_advanced)
        self.json_editor = QTextEdit()
        layout.addWidget(self.json_editor)

    def create_spinbox(self, max_val):
        spin = QSpinBox()
        spin.setRange(0, max_val)
        spin.setButtonSymbols(QSpinBox.ButtonSymbols.PlusMinus)
        return spin

    def apply_css(self):
        stylesheet = """
        QWidget { background-color: #2c3e50; color: #ecf0f1; font-family: 'Segoe UI', Arial; font-size: 13px; }
        QLineEdit, QTextEdit, QSpinBox, QComboBox { 
            background-color: #34495e; border: 1px solid #7f8c8d; border-radius: 4px; padding: 5px; color: #2ecc71; 
        }
        QSpinBox::up-button, QSpinBox::down-button { width: 20px; background-color: #7f8c8d; }
        QPushButton, QToolButton { 
            background-color: #3498db; color: white; border: none; padding: 8px 15px; border-radius: 4px; font-weight: bold; 
        }
        QPushButton:hover, QToolButton:hover { background-color: #2980b9; }
        QPushButton#btnPlay { background-color: #27ae60; font-size: 15px; }
        QPushButton#btnPlay:hover { background-color: #2ecc71; }
        QTabWidget::pane { border: 1px solid #7f8c8d; border-radius: 4px; top: -1px; }
        QTabBar::tab { background: #34495e; border: 1px solid #7f8c8d; padding: 8px 15px; border-top-left-radius: 4px; border-top-right-radius: 4px; }
        QTabBar::tab:selected { background: #2c3e50; border-bottom-color: #2c3e50; font-weight: bold; color: #3498db; }
        QGroupBox { border: 1px solid #7f8c8d; border-radius: 5px; margin-top: 15px; font-weight: bold; padding-top: 15px; }
        QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top center; padding: 0 5px; }
        QScrollArea { border: 1px solid #7f8c8d; border-radius: 4px; }
        QCheckBox { padding: 5px; }
        QCheckBox::indicator { width: 15px; height: 15px; background-color: #34495e; border: 1px solid #7f8c8d; border-radius: 3px; }
        QCheckBox::indicator:checked { background-color: #2ecc71; }
        """
        self.setStyleSheet(stylesheet)

    def retranslate_ui(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])

        self.setWindowTitle(tr.get("title", "PVZ Universe - Administrador"))
        self.exe_label.setText(tr.get("exe_label", "Ruta del Juego:"))
        self.btn_search_exe.setText(tr.get("btn_search", "Buscar .exe"))
        self.btn_settings.setText(tr.get("btn_settings", "⚙️ Configuración"))
        self.btn_play.setText(tr.get("btn_play", "▶ JUGAR"))
        self.btn_import.setText(tr.get("btn_import", "📥 Importar"))
        self.btn_export.setText(tr.get("btn_export", "📤 Exportar"))
        self.tabs.setTabText(0, tr.get("tab_basic", "🛠️ Modo Básico"))
        self.tabs.setTabText(1, tr.get("tab_adv", "💻 Modo Avanzado (JSON)"))
        self.btn_save_changes.setText(tr.get("btn_save_game", "💾 Guardar Cambios en el Juego"))

        self.group_resources.setTitle(tr.get("grp_res", "Recursos Principales"))
        self.lbl_coins.setText(tr.get("lbl_coins", "Monedas:"))
        self.lbl_diamonds.setText(tr.get("lbl_gems", "Gemas:"))
        self.lbl_tacos.setText(tr.get("lbl_tacos", "Tacos:"))

        self.group_keys.setTitle(tr.get("grp_keys", "Llaves de Mundo"))
        for world_key in self.lbl_keys:
            dict_key = f"key_{world_key}"
            self.lbl_keys[world_key].setText(tr.get(dict_key, dict_key))

        self.group_events.setTitle(tr.get("grp_evt", "Eventos - Tronco del Viaje"))
        self.lbl_val.setText(tr.get("lbl_val", "San Valentín:"))
        self.lbl_fea.setText(tr.get("lbl_fea", "Navidad:"))
        self.lbl_tan.setText(tr.get("lbl_tan", "Tangerine Batter:"))
        self.lbl_bday.setText(tr.get("lbl_bday", "Fiesta de Cumpleaños:"))
        self.lbl_lun.setText(tr.get("lbl_lun", "Año Lunar 2026 (Progreso 0-4):")) 
        self.lbl_bday2026.setText(tr.get("lbl_bday2026", "Fiesta Cumpleaños 2026 (Progreso 0-5):"))
        self.lbl_summer.setText(tr.get("lbl_summer", "Noche de Verano 2026 (Progreso 0-5):"))
        self.lbl_halloween.setText(tr.get("lbl_halloween", "Halloween 2026 (Progreso 0-5):"))

        self.group_upgrades.setTitle(tr.get("grp_upgrades", "Mejoras / Potenciadores"))
        for upgrade_id, lang_key, default_text in UPGRADES:
            self.upgrade_checks[upgrade_id].setText(tr.get(lang_key, default_text))

        self.group_plants.setTitle(tr.get("grp_plants", "Desbloqueo de Plantas"))
        self.btn_unlock_all.setText(tr.get("btn_unlock_all", "Desbloquear Todas"))
        self.btn_lock_all.setText(tr.get("btn_lock_all", "Bloquear Todas"))

        self.group_profile.setTitle(tr.get("grp_profile", "Perfil y Progreso"))
        self.lbl_username.setText(tr.get("lbl_username", "Nombre de usuario:"))
        self.lbl_travel_level.setText(tr.get("lbl_travel_level", "Nivel del Tronco del Viaje:"))
        self.lbl_travel_pts.setText(tr.get("lbl_travel_pts", "Puntos del Tronco del Viaje:"))

        self.group_settings.setTitle(tr.get("grp_settings", "Ajustes del Juego"))
        self.lbl_difficulty.setText(tr.get("lbl_difficulty", "Dificultad:"))
        for setting_key, lang_key in self.settings_toggle_lang.items():
            self.settings_toggles[setting_key].setText(tr.get(lang_key, setting_key))

        self.group_achievements.setTitle(tr.get("grp_achievements", "Logros"))
        self.btn_unlock_all_ach.setText(tr.get("btn_unlock_all_ach", "Desbloquear Todos"))
        self.btn_lock_all_ach.setText(tr.get("btn_lock_all_ach", "Bloquear Todos"))

        self.group_worlds.setTitle(tr.get("grp_worlds", "Completar Mundos"))
        self.chk_world_levels.setText(tr.get("chk_world_levels", "Niveles"))
        self.chk_world_paths.setText(tr.get("chk_world_paths", "Caminos"))
        self.chk_world_gates.setText(tr.get("chk_world_gates", "Puertas"))
        self.chk_world_rewards.setText(tr.get("chk_world_rewards", "Recompensas"))
        for world, btn in self.world_buttons.items():
            world_name = tr.get(f"world_{world}", world)
            btn.setText(tr.get("btn_complete_world", "Completar: {name}").format(name=world_name))
        self.btn_complete_all.setText(tr.get("btn_complete_all", "Completar TODOS los mundos"))

    def load_config(self):
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {}

    def save_config(self):
        self.config_data["exe_path"] = self.game_exe_path
        self.config_data["export_format"] = self.export_format
        self.config_data["language"] = self.current_lang
        with open(self.config_file, 'w') as f:
            json.dump(self.config_data, f)

    def open_settings(self):
        dialog = SettingsDialog(self, self.export_format, self.current_lang)
        if dialog.exec():
            self.export_format = dialog.get_selected_format()
            new_lang = dialog.get_selected_lang()
            
            if new_lang != self.current_lang:
                self.current_lang = new_lang
                self.retranslate_ui()

            self.save_config()
            tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
            QMessageBox.information(self, tr.get("settings_title", "Configuración"), tr.get("msg_settings_saved", "Guardado."))

    def select_exe(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        file_path, _ = QFileDialog.getOpenFileName(self, tr.get("fd_exe", "Seleccionar .exe"), "", "Ejecutables (*.exe)")
        if file_path:
            self.game_exe_path = file_path
            self.exe_input.setText(file_path)
            self.save_config()

    def play_game(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        if not self.game_exe_path or not os.path.exists(self.game_exe_path):
            QMessageBox.warning(self, tr.get("msg_error", "Error"), tr.get("msg_no_exe", "Falta .exe"))
            return
        try:
            game_dir = os.path.dirname(self.game_exe_path)
            subprocess.Popen([self.game_exe_path], cwd=game_dir) 
            QApplication.quit()
        except Exception as e:
            QMessageBox.critical(self, tr.get("msg_error", "Error"), f"{tr.get('msg_cant_start', 'Error:')} {str(e)}")

    def load_save_data_from_file(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        if not os.path.exists(self.save_file_path):
            self.json_editor.setText(tr.get("msg_no_save", "Archivo no encontrado."))
            self.tab_basic.setEnabled(False)
            return
            
        try:
            with open(self.save_file_path, 'r', encoding='utf-8') as f:
                raw_data = f.read().strip()
                if raw_data:
                    self.current_data = json.loads(raw_data)
                    self.tab_basic.setEnabled(True)
                    self.update_ui_from_data()
        except Exception as e:
            self.json_editor.setText(f"{tr.get('msg_json_error', 'Error:')}{str(e)}")
            self.tab_basic.setEnabled(False)

    def unlock_all_plants(self):
        for cb in self.plant_checkboxes.values():
            cb.setChecked(True)

    def lock_all_plants(self):
        for cb in self.plant_checkboxes.values():
            cb.setChecked(False)

    def unlock_all_achievements(self):
        for cb in self.achievement_checkboxes.values():
            cb.setChecked(True)

    def lock_all_achievements(self):
        for cb in self.achievement_checkboxes.values():
            cb.setChecked(False)

    def update_ui_from_data(self):
        self.is_updating_ui = True
        
        self.spin_coins.setValue(int(self.current_data.get("coins", 0)))
        self.spin_diamonds.setValue(int(self.current_data.get("diamonds", 0)))
        self.spin_tacos.setValue(int(self.current_data.get("tacos", 0))) 
        
        worldkeys = self.current_data.get("worldkey", {})
        for world, spin in self.world_keys_spins.items():
            spin.setValue(int(worldkeys.get(world, 0)))

        travellog = self.current_data.get("travellog", {})
        mainquests = travellog.get("mainquests", {})
        
        valentines_quest = mainquests.get("valentinespinata2026", {})
        self.spin_valentines.setValue(int(valentines_quest.get("progress", 0)))

        feastivus_quest = mainquests.get("feastivuspinata2025", {})
        self.spin_feastivus.setValue(int(feastivus_quest.get("progress", 0)))

        tangerine_quest = mainquests.get("orangequest0", {})
        self.spin_tangerine.setValue(int(tangerine_quest.get("progress", 0)))

        birthday_quest = mainquests.get("birthdayparty0", {})
        self.spin_birthday.setValue(int(birthday_quest.get("progress", 0)))

        lunar_quest = mainquests.get("lunar2026", {}) 
        self.spin_lunar.setValue(int(lunar_quest.get("progress", 0)))

        birthday2026_quest = mainquests.get("birthdayparty2026", {})
        self.spin_birthday2026.setValue(int(birthday2026_quest.get("progress", 0)))

        summer_quest = mainquests.get("summernight2026", {})
        self.spin_summer.setValue(int(summer_quest.get("progress", 0)))

        halloween_quest = mainquests.get("halloween2026", {})
        self.spin_halloween.setValue(int(halloween_quest.get("progress", 0)))

        # --- UPGRADES LOGIC ---
        upgrades = self.current_data.get("upgradeprogress", [])
        for upgrade_id, cb in self.upgrade_checks.items():
            cb.setChecked(upgrade_id in upgrades)

        # --- PLANTS LOGIC ---
        plants_data = self.current_data.get("plant", {})
        
        for plant_key, plant_info in plants_data.items():
            if plant_key not in self.plant_checkboxes:
                cb = QCheckBox(plant_key)
                self.plant_checkboxes[plant_key] = cb
                self.plants_grid_layout.addWidget(cb, self.plant_grid_row, self.plant_grid_col)
                
                self.plant_grid_col += 1
                if self.plant_grid_col > 2:
                    self.plant_grid_col = 0
                    self.plant_grid_row += 1

            is_owned = (plant_info.get("owned", 0.0) == 1.0)
            self.plant_checkboxes[plant_key].setChecked(is_owned)

        # --- PROFILE & PROGRESS LOGIC ---
        self.edit_username.setText(str(self.current_data.get("username", "")))
        travellog_data = self.current_data.get("travellog", {})
        self.spin_travel_level.setValue(int(travellog_data.get("level", 0)))
        self.spin_travel_pts.setValue(int(travellog_data.get("pts", 0)))

        # --- SETTINGS LOGIC ---
        settings_data = self.current_data.get("settings", {})
        self.edit_difficulty.setText(str(settings_data.get("difficulty", "")))
        for setting_key, cb in self.settings_toggles.items():
            cb.setChecked(bool(settings_data.get(setting_key, 0)))

        # --- ACHIEVEMENTS LOGIC ---
        achievements_data = self.current_data.get("achievements", {})
        for ach_key, ach_value in achievements_data.items():
            if ach_key not in self.achievement_checkboxes:
                cb = QCheckBox(ach_key)
                self.achievement_checkboxes[ach_key] = cb
                self.ach_grid_layout.addWidget(cb, self.ach_grid_row, self.ach_grid_col)

                self.ach_grid_col += 1
                if self.ach_grid_col > 1:
                    self.ach_grid_col = 0
                    self.ach_grid_row += 1

            self.achievement_checkboxes[ach_key].setChecked(bool(ach_value))

        pretty_json = json.dumps(self.current_data, indent=4)
        self.json_editor.setText(pretty_json)
        
        self.is_updating_ui = False

    def update_data_from_basic_ui(self):
        self.current_data["coins"] = float(self.spin_coins.value())
        self.current_data["diamonds"] = float(self.spin_diamonds.value())
        self.current_data["tacos"] = float(self.spin_tacos.value()) 
        
        if "worldkey" not in self.current_data:
            self.current_data["worldkey"] = {}
            
        for world, spin in self.world_keys_spins.items():
            self.current_data["worldkey"][world] = float(spin.value())

        val_progress = float(self.spin_valentines.value())
        fea_progress = float(self.spin_feastivus.value())
        tan_progress = float(self.spin_tangerine.value())
        bday_progress = float(self.spin_birthday.value())
        lun_progress = float(self.spin_lunar.value()) 
        bday2026_progress = float(self.spin_birthday2026.value())
        
        if "travellog" not in self.current_data:
            self.current_data["travellog"] = {"mainquests": {}}
        elif "mainquests" not in self.current_data["travellog"]:
            self.current_data["travellog"]["mainquests"] = {}
            
        val_quest = self.current_data["travellog"]["mainquests"].get("valentinespinata2026", {})
        val_quest["progress"] = val_progress
        val_quest["finished"] = 1.0 if val_progress >= 5.0 else 0.0
        val_quest["anim"] = "new"
        if "displaynum" not in val_quest:
            val_quest["displaynum"] = 0.0
        self.current_data["travellog"]["mainquests"]["valentinespinata2026"] = val_quest

        fea_quest = self.current_data["travellog"]["mainquests"].get("feastivuspinata2025", {})
        fea_quest["progress"] = fea_progress
        fea_quest["finished"] = 1.0 if fea_progress >= 6.0 else 0.0
        fea_quest["anim"] = "new"
        if "displaynum" not in fea_quest:
            fea_quest["displaynum"] = 0.0
        self.current_data["travellog"]["mainquests"]["feastivuspinata2025"] = fea_quest

        tan_quest = self.current_data["travellog"]["mainquests"].get("orangequest0", {})
        tan_quest["progress"] = tan_progress
        tan_quest["finished"] = 1.0 if tan_progress >= 5.0 else 0.0
        tan_quest["anim"] = "new"
        if "displaynum" not in tan_quest:
            tan_quest["displaynum"] = 0.0
        self.current_data["travellog"]["mainquests"]["orangequest0"] = tan_quest

        bday_quest = self.current_data["travellog"]["mainquests"].get("birthdayparty0", {})
        bday_quest["progress"] = bday_progress
        bday_quest["finished"] = 1.0 if bday_progress >= 5.0 else 0.0
        bday_quest["anim"] = "new"
        if "displaynum" not in bday_quest:
            bday_quest["displaynum"] = 0.0
        self.current_data["travellog"]["mainquests"]["birthdayparty0"] = bday_quest

        lun_quest = self.current_data["travellog"]["mainquests"].get("lunar2026", {})
        lun_quest["progress"] = lun_progress
        lun_quest["finished"] = 1.0 if lun_progress >= 4.0 else 0.0
        lun_quest["anim"] = "new"
        if "displaynum" not in lun_quest:
            lun_quest["displaynum"] = 0.0
        self.current_data["travellog"]["mainquests"]["lunar2026"] = lun_quest

        bday2026_quest = self.current_data["travellog"]["mainquests"].get("birthdayparty2026", {})
        bday2026_quest["progress"] = bday2026_progress
        bday2026_quest["finished"] = 1.0 if bday2026_progress >= 5.0 else 0.0
        bday2026_quest["anim"] = "new"
        if "displaynum" not in bday2026_quest:
            bday2026_quest["displaynum"] = 0.0
        self.current_data["travellog"]["mainquests"]["birthdayparty2026"] = bday2026_quest

        if "levelprogress" not in self.current_data:
            self.current_data["levelprogress"] = {}
            
        for i in range(1, 6):
            lvl_key = f"valentines20260{i}"
            lvl_data = self.current_data["levelprogress"].get(lvl_key, {"unlocked": 0.0, "anim": "locked", "finished": 0.0})
            if i <= int(val_progress):
                lvl_data["finished"] = 1.0
            else:
                lvl_data["finished"] = 0.0
            self.current_data["levelprogress"][lvl_key] = lvl_data

        for i in range(1, 7):
            lvl_key = f"feastivus20250{i}"
            lvl_data = self.current_data["levelprogress"].get(lvl_key, {"unlocked": 0.0, "anim": "locked", "finished": 0.0})
            if i <= int(fea_progress):
                lvl_data["finished"] = 1.0
            else:
                lvl_data["finished"] = 0.0
            self.current_data["levelprogress"][lvl_key] = lvl_data

        for i in range(1, 6):
            lvl_key = f"orange{i}"
            lvl_data = self.current_data["levelprogress"].get(lvl_key, {"unlocked": 1.0, "anim": "locked", "finished": 0.0})
            if i <= int(tan_progress):
                lvl_data["finished"] = 1.0
                lvl_data["anim"] = "finished"
            else:
                lvl_data["finished"] = 0.0
            self.current_data["levelprogress"][lvl_key] = lvl_data

        for i in range(1, 6):
            lvl_key = f"birthday{i}"
            lvl_data = self.current_data["levelprogress"].get(lvl_key, {"unlocked": 1.0, "anim": "unlocked", "finished": 0.0})
            if i <= int(bday_progress):
                lvl_data["finished"] = 1.0
            else:
                lvl_data["finished"] = 0.0
            self.current_data["levelprogress"][lvl_key] = lvl_data

        for i in range(1, 5):
            lvl_key = f"lunar20260{i}"
            lvl_data = self.current_data["levelprogress"].get(lvl_key, {"unlocked": 0.0, "anim": "locked", "finished": 0.0})
            if i <= int(lun_progress):
                lvl_data["finished"] = 1.0
            else:
                lvl_data["finished"] = 0.0
            self.current_data["levelprogress"][lvl_key] = lvl_data

        for i in range(1, 6):
            lvl_key = f"birthday20260{i}"
            lvl_data = self.current_data["levelprogress"].get(lvl_key, {"unlocked": 0.0, "anim": "locked", "finished": 0.0})
            if i <= int(bday2026_progress):
                lvl_data["finished"] = 1.0
            else:
                lvl_data["finished"] = 0.0
            self.current_data["levelprogress"][lvl_key] = lvl_data

        # --- SUMMER NIGHT 2026 & HALLOWEEN 2026 (quest + levels) ---
        new_events = [
            ("summernight2026", "summer20260", float(self.spin_summer.value()), 5),
            ("halloween2026", "halloween20260", float(self.spin_halloween.value()), 5),
        ]
        for quest_key, level_prefix, progress, total in new_events:
            quest = self.current_data["travellog"]["mainquests"].get(quest_key, {})
            quest["progress"] = progress
            quest["finished"] = 1.0 if progress >= float(total) else 0.0
            quest["anim"] = "new"
            if "displaynum" not in quest:
                quest["displaynum"] = 0.0
            self.current_data["travellog"]["mainquests"][quest_key] = quest

            for i in range(1, total + 1):
                lvl_key = f"{level_prefix}{i}"
                lvl_data = self.current_data["levelprogress"].get(lvl_key, {"unlocked": 0.0, "anim": "locked", "finished": 0.0})
                lvl_data["finished"] = 1.0 if i <= int(progress) else 0.0
                self.current_data["levelprogress"][lvl_key] = lvl_data

        # --- PROFILE & PROGRESS LOGIC (Save to JSON) ---
        self.current_data["username"] = self.edit_username.text()
        self.current_data["travellog"]["level"] = float(self.spin_travel_level.value())
        self.current_data["travellog"]["pts"] = float(self.spin_travel_pts.value())

        # --- SETTINGS LOGIC (Save to JSON) ---
        if "settings" not in self.current_data:
            self.current_data["settings"] = {}
        settings_data = self.current_data["settings"]

        difficulty_text = self.edit_difficulty.text().strip()
        if difficulty_text or "difficulty" in settings_data:
            settings_data["difficulty"] = difficulty_text

        for setting_key, cb in self.settings_toggles.items():
            if setting_key in settings_data or cb.isChecked():
                original = settings_data.get(setting_key)
                if isinstance(original, bool):
                    settings_data[setting_key] = cb.isChecked()
                else:
                    settings_data[setting_key] = 1.0 if cb.isChecked() else 0.0

        # --- ACHIEVEMENTS LOGIC (Save to JSON) ---
        if "achievements" in self.current_data:
            for ach_key, cb in self.achievement_checkboxes.items():
                if ach_key in self.current_data["achievements"]:
                    original = self.current_data["achievements"][ach_key]
                    if isinstance(original, bool):
                        self.current_data["achievements"][ach_key] = cb.isChecked()
                    else:
                        self.current_data["achievements"][ach_key] = 1.0 if cb.isChecked() else 0.0

        # --- UPGRADES LOGIC (Save to JSON) ---
        self.current_data["upgradeprogress"] = self._build_upgrade_list()

        # --- PLANTS LOGIC (Save to JSON) ---
        if "plant" in self.current_data:
            for plant_key, cb in self.plant_checkboxes.items():
                if plant_key in self.current_data["plant"]:
                    self.current_data["plant"][plant_key]["owned"] = 1.0 if cb.isChecked() else 0.0

    def _build_upgrade_list(self):
        """Builds "upgradeprogress" from the checkboxes.
        Ids that have no checkbox are kept as they are, and the existing order is respected."""
        checked = {uid for uid, cb in self.upgrade_checks.items() if cb.isChecked()}
        existing = self.current_data.get("upgradeprogress", [])
        if not isinstance(existing, list):
            existing = []
        result = []
        for uid in existing:
            if uid in result:
                continue
            if uid not in self.upgrade_checks or uid in checked:
                result.append(uid)
        for uid in self.upgrade_checks:
            if uid in checked and uid not in result:
                result.append(uid)
        return result

    # --- COMPLETE WORLDS ---
    @staticmethod
    def _set_flag(entry, key, value):
        """Sets a flag keeping the type already used in the save (bool or 1.0/0.0)."""
        if isinstance(entry.get(key), bool):
            entry[key] = bool(value)
        else:
            entry[key] = 1.0 if value else 0.0

    def _unlock_entry(self, entry, finished=False):
        """Unlocks (and optionally finishes) an entry. Returns True if it changed."""
        if not isinstance(entry, dict):
            return False
        before = json.dumps(entry, sort_keys=True)
        self._set_flag(entry, "unlocked", True)
        if finished:
            self._set_flag(entry, "finished", True)
            entry["anim"] = "finished"
        else:
            entry["anim"] = "unlocked"
        return json.dumps(entry, sort_keys=True) != before

    def _complete_world_data(self, world):
        """Completes one world inside current_data using the checked categories. Returns the counts."""
        counts = {"levels": 0, "paths": 0, "gates": 0, "rewards": 0}
        gate_prefix = WORLD_COMPLETE_INFO[world]["gate"]

        if self.chk_world_levels.isChecked():
            for key, entry in self.current_data.get("levelprogress", {}).items():
                if key.startswith(world) and self._unlock_entry(entry, finished=True):
                    counts["levels"] += 1

        if self.chk_world_paths.isChecked():
            for key, entry in self.current_data.get("pathprogress", {}).items():
                # Branch beams are left untouched: they only exist for real branches
                if key.startswith(f"{world}_") and "_beam_branch_" not in key:
                    if self._unlock_entry(entry):
                        counts["paths"] += 1

        if self.chk_world_gates.isChecked():
            for key, entry in self.current_data.get("gateprogress", {}).items():
                if key.startswith(gate_prefix) and self._unlock_entry(entry):
                    counts["gates"] += 1

        if self.chk_world_rewards.isChecked():
            for key, entry in self.current_data.get("rewardprogress", {}).items():
                if key.startswith(f"{world}_reward_") and self._unlock_entry(entry):
                    counts["rewards"] += 1

        return counts

    def complete_world(self, world):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        if not self.current_data:
            QMessageBox.warning(self, tr.get("msg_error", "Error"), tr.get("msg_no_data", "Sin datos"))
            return

        world_name = tr.get(f"world_{world}", world)
        answer = QMessageBox.question(
            self, tr.get("grp_worlds", "Completar Mundos"),
            tr.get("msg_world_confirm", "¿Completar {name}?").format(name=world_name))
        if answer != QMessageBox.StandardButton.Yes:
            return

        # Keep any pending edits from the basic tab before touching the data
        self.update_data_from_basic_ui()
        counts = self._complete_world_data(world)
        self.update_ui_from_data()

        if sum(counts.values()) == 0:
            QMessageBox.information(self, tr.get("msg_success", "Éxito"),
                                    tr.get("msg_world_nothing", "Nada que completar en {name}.").format(name=world_name))
        else:
            QMessageBox.information(self, tr.get("msg_success", "Éxito"),
                                    tr.get("msg_world_done", "{name} completado.").format(name=world_name, **counts))

    def complete_all_worlds(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        if not self.current_data:
            QMessageBox.warning(self, tr.get("msg_error", "Error"), tr.get("msg_no_data", "Sin datos"))
            return

        answer = QMessageBox.question(
            self, tr.get("grp_worlds", "Completar Mundos"),
            tr.get("msg_world_all_confirm", "¿Completar TODOS los mundos?"))
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.update_data_from_basic_ui()
        totals = {"levels": 0, "paths": 0, "gates": 0, "rewards": 0}
        for world in WORLD_COMPLETE_INFO:
            counts = self._complete_world_data(world)
            for key in totals:
                totals[key] += counts[key]
        self.update_ui_from_data()

        if sum(totals.values()) == 0:
            QMessageBox.information(self, tr.get("msg_success", "Éxito"),
                                    tr.get("msg_world_all_nothing", "Nada que completar."))
        else:
            QMessageBox.information(self, tr.get("msg_success", "Éxito"),
                                    tr.get("msg_world_all_done", "Mundos completados.").format(**totals))

    def update_data_from_advanced_ui(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        text_data = self.json_editor.toPlainText()
        if text_data.startswith('//'):
            return False
        try:
            self.current_data = json.loads(text_data)
            return True
        except json.JSONDecodeError as e:
            QMessageBox.warning(self, tr.get("msg_error", "Error"), f"{tr.get('msg_json_invalid', 'Inválido:')}{str(e)}")
            return False

    def on_tab_changed(self, index):
        if self.is_updating_ui or not self.current_data:
            return
            
        if index == 1: 
            self.update_data_from_basic_ui()
            self.update_ui_from_data() 
        elif index == 0: 
            success = self.update_data_from_advanced_ui()
            if success:
                self.update_ui_from_data()
            else:
                self.tabs.setCurrentIndex(1)

    def import_save(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        file_path, _ = QFileDialog.getOpenFileName(self, tr.get("fd_import", "Importar"), "", "Save Files (*.sav *.json)")
        if file_path:
            try:
                os.makedirs(self.save_dir, exist_ok=True)
                shutil.copy2(file_path, self.save_file_path)
                QMessageBox.information(self, tr.get("msg_success", "Éxito"), tr.get("msg_imported", "Importado"))
                self.load_save_data_from_file()
            except Exception as e:
                QMessageBox.critical(self, tr.get("msg_error", "Error"), f"{tr.get('msg_error', 'Error')}: {str(e)}")

    def export_save(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        if not self.current_data:
            QMessageBox.warning(self, tr.get("msg_error", "Error"), tr.get("msg_no_data", "Sin datos"))
            return

        if self.tabs.currentIndex() == 0:
            self.update_data_from_basic_ui()
        else:
            if not self.update_data_from_advanced_ui():
                return

        if self.export_format == "json":
            default_name = "pvz_save_export.json"
            file_filter = "JSON Files (*.json)"
        else:
            default_name = "pvz_save_export.sav"
            file_filter = "Save Files (*.sav)"

        file_path, _ = QFileDialog.getSaveFileName(self, tr.get("fd_export", "Exportar"), default_name, file_filter)
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    if self.export_format == "json":
                        json.dump(self.current_data, f, indent=4)
                    else:
                        json.dump(self.current_data, f, separators=(',', ':'))
                QMessageBox.information(self, tr.get("msg_success", "Éxito"), f"{tr.get('msg_exported', 'Exportado')}.{self.export_format}")
            except Exception as e:
                QMessageBox.critical(self, tr.get("msg_error", "Error"), f"{tr.get('msg_error', 'Error')}: {str(e)}")

    def save_to_game_file(self):
        tr = TRANSLATIONS.get(self.current_lang, TRANSLATIONS["es"])
        if not self.current_data:
            return

        if self.tabs.currentIndex() == 0:
            self.update_data_from_basic_ui()
        else:
            if not self.update_data_from_advanced_ui():
                return

        try:
            single_line_json = json.dumps(self.current_data, separators=(',', ':'))
            
            os.makedirs(self.save_dir, exist_ok=True)
            with open(self.save_file_path, 'w', encoding='utf-8') as f:
                f.write(single_line_json)
                
            QMessageBox.information(self, tr.get("msg_success", "Éxito"), tr.get("msg_saved", "Guardado"))
            self.update_ui_from_data() 
        except Exception as e:
            QMessageBox.critical(self, tr.get("msg_error", "Error"), f"{tr.get('msg_error', 'Error')}: {str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    window = PVZSaveManager()
    window.show()
    sys.exit(app.exec())
