# ZMK Keyboard Widget для OBS

<div align="center">
  <a href="README.md"><img src="assets/flags/gb.svg" width="18" height="12" alt=""> English</a>&nbsp;&nbsp;&nbsp;
  <a href="README.ru.md"><img src="assets/flags/ru.svg" width="18" height="12" alt=""> Русский</a>
</div>

![Нажатия на Corne и переключение слоёв](assets/banner.svg)

Показывает ZMK-клавиатуру на стриме: клавиши загораются при нажатии, а легенды меняются вместе с активным слоем. Разметка строится из вашего `.keymap`, поэтому клавиатуру не нужно рисовать вручную.

- **Ваш keymap**: слои, легенды, hold-tap, combo и mouse keys читаются из `.keymap`.
- **Ваша клавиатура**: в комплекте 72 раскладки; свою физическую раскладку можно добавить.
- **Темы**: 11 встроенных тем и редактор с live-preview.
- **Раскладка ОС**: английские, русские и Colemak-легенды следуют за niri и Hyprland.
- **Приватность**: нажатия не логируются и не сохраняются.

## Требования

- Linux и Python 3.11+.
- OBS Studio с Browser source.
- ZMK-клавиатура по USB или Bluetooth.
- Файл `.keymap`, из которого собирается прошивка.

Приложение не привязано к конкретному дистрибутиву. Установщик автоматически распознаёт Arch,
Debian/Ubuntu, Fedora и openSUSE. На других Linux-дистрибутивах он покажет общую подсказку по
зависимостям. Используются стандартные интерфейсы Linux: `udev`, `systemd --user` при наличии и
`/dev/input`. Без пользовательской сессии systemd bridge запускается вручную.

Для компиляции Python-зависимости нужен компилятор и системные заголовки:

| Система | Команда |
|---|---|
| Arch | `sudo pacman -S --needed python gcc linux-api-headers` |
| Debian, Ubuntu 24.04+ | `sudo apt install python3-venv python3-dev gcc linux-libc-dev` |
| Fedora | `sudo dnf install python3-devel gcc kernel-headers` |
| openSUSE | `sudo zypper install python3-devel gcc linux-glibc-devel` |

## Установка

Склонируйте репозиторий и передайте путь к вашему keymap:

```bash
git clone https://github.com/NoFilterA1/obs-zmk-widget
cd obs-zmk-widget
./install.sh ~/zmk-config/config/corne.keymap
```

Скрипт:

1. создаст Python-окружение в `venv/`;
2. установит зависимости;
3. создаст `config.toml`;
4. добавит udev-правило для ZMK-клавиатур;
5. запустит bridge как пользовательский сервис;
6. покажет готовый URL и путь к OBS Browser source.

`sudo` нужен только для установки правила udev. Повторный запуск безопасен: `config.toml` и тема
сохраняются.

Если systemd user session недоступна, bridge можно запустить вручную:

```bash
PYTHONPATH=src venv/bin/python -m obs_zmk_widget.bridge
```

## Добавление в OBS

В OBS откройте **Sources → + → Browser**:

1. включите **Local file**;
2. выберите `web/obs-widget.html` в каталоге проекта;
3. установите ширину `680` и высоту `260`;
4. оставьте фон прозрачным.

![Виджет клавиатуры](assets/widget.png)

Если OBS не показывает локальные Browser sources, проверьте [Troubleshooting](docs/troubleshooting.md).

## Настройка темы

Откройте редактор:

<http://127.0.0.1:8765/editor>

Изменения применяются к виджету сразу. В редакторе можно менять цвета слоёв, idle-состояние,
анимацию и trail. Для OBS обычно достаточно локального файла `web/obs-widget.html`; URL bridge нужен
редактору и диагностике.

![Редактор тем](assets/theme-editor.png)

## Проверка конфигурации

```bash
PYTHONPATH=src venv/bin/python -m obs_zmk_widget.bridge --check
```

Основные параметры находятся в `config.toml`:

```toml
keymap = "~/zmk-config/config/corne.keymap"
geometry = "foostan/corne/6column"
device = "auto"
base_layer = 0
```

Подробно: [docs/configuration.md](docs/configuration.md).

## Что определяется точно, а что предполагается

Клавиатура передаёт key codes, но не номер активного слоя. Bridge восстанавливает слой по кодам:

- key code и Shift определяются точно;
- уникальная клавиша определяется точно;
- слой предполагается по базовому слою и совпадениям кодов;
- `&to`, `&tog`, combo и удержание одной layer-клавиши не всегда видны через input events.

Виджет показывает состояние файла `.keymap`. Изменения, сделанные в ZMK Studio и сохранённые только
в клавиатуре, здесь не появятся.

## Запуск вместе с OBS

По умолчанию bridge стартует при входе пользователя в систему. Чтобы запускать его только вместе
с OBS:

```bash
systemctl --user disable --now zmk-bridge
```

Затем добавьте `integrations/obs-script.py` в OBS через **Tools → Scripts → +**. Flatpak-версия OBS не может
управлять пользовательскими systemd-сервисами.

## Обновление и удаление

```bash
git pull
./install.sh
./uninstall.sh
```

`config.toml` и пользовательские темы не удаляются автоматически.

## Документация

- [Конфигурация](docs/configuration.md)
- [Диагностика](docs/troubleshooting.md)
- [Как это работает](docs/how-it-works.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)

## Лицензия

[MIT](LICENSE). Файлы в `layouts/` взяты из [ZMK](https://github.com/zmkfirmware/zmk), MIT,
Copyright (c) 2020 The ZMK Contributors.
