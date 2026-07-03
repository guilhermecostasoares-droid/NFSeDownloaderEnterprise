import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.config import ConfigManager
from app.ui.bridge import UIEventBridge
from app.ui.windows.main_window import MainWindow


def main():
    """
    Ponto de entrada da aplicação.
    """

    # ==========================================================
    # Inicializa ConfigManager
    # ==========================================================

    config = ConfigManager()

    # ==========================================================
    # Inicializa aplicação Qt
    # ==========================================================

    app = QApplication(sys.argv)

    # ==========================================================
    # Inicializa ponte entre Backend e Interface
    # ==========================================================

    bridge = UIEventBridge()

    # Evita aviso do linter
    _ = bridge

    # ==========================================================
    # Carrega tema salvo
    # ==========================================================

    theme = config.get("theme", "light")

    theme_path = Path("app") / "resources" / "themes" / f"{theme}.qss"

    if theme_path.exists():

        with open(theme_path, "r", encoding="utf-8") as file:

            app.setStyleSheet(file.read())

    else:

        print(f"Tema '{theme}' não encontrado.")

    # ==========================================================
    # Cria janela principal
    # ==========================================================

    window = MainWindow()

    # ==========================================================
    # Aplica tamanho salvo
    # ==========================================================

    window_config = config.get("window", {})

    width = window_config.get("width", 1500)
    height = window_config.get("height", 900)

    window.resize(width, height)

    # ==========================================================
    # Exibe janela
    # ==========================================================

    window.show()

    # ==========================================================
    # Loop principal
    # ==========================================================

    sys.exit(app.exec())


if __name__ == "__main__":
    main()