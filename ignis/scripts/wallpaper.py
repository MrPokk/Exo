from i18n import tr
import os
import asyncio
import json
from ignis import utils
from user_settings import user_settings
from .send_notification import send_notification
from ignis.css_manager import CssManager, CssInfoPath
from ignis.command_manager import CommandManager

css_manager = CssManager.get_default()
command_manager = CommandManager.get_default()


def _color_hex(value):
    if isinstance(value, dict):
        return value.get("color")
    return value


class Wallpaper:
    @command_manager.command(name="set-wallpaper")
    def setWall(path):
        schemes = [
            "content",
            "expressive",
            "fidelity",
            "fruit-salad",
            "monochrome",
            "neutral",
            "rainbow",
            "tonal-spot",
        ]
        colorScheme = user_settings.appearance.wallcolors.color_scheme
        if user_settings.appearance.wallcolors.dark_mode:
            mode = "dark"
        else:
            mode = "light"

        if colorScheme in schemes:
            asyncio.create_task(
                utils.exec_sh_async(
                    f"matugen image --source-color-index 0 -t scheme-{colorScheme} '{path}' -m '{mode}'"
                )
            )
        else:
            asyncio.create_task(
                utils.exec_sh_async(
                    f"matugen image --source-color-index 0 -t scheme-tonal-spot '{path}' -m '{mode}'"
                )
            )

        send_notification(tr('text.wallpaper_set'), str(os.path.basename(path)))
        user_settings.appearance.wallcolors.set_wallpaper_path(path)
        Wallpaper.generatePreviews()
        utils.Timeout(ms=3000, target=lambda: css_manager.reload_all_css())

    def setColors(colorScheme):
        schemes = [
            "content",
            "expressive",
            "fidelity",
            "fruit-salad",
            "monochrome",
            "neutral",
            "rainbow",
            "tonal-spot",
        ]
        path = user_settings.appearance.wallcolors.wallpaper_path
        if user_settings.appearance.wallcolors.dark_mode:
            mode = "dark"
        else:
            mode = "light"

        if colorScheme in schemes:
            asyncio.create_task(
                utils.exec_sh_async(
                    f"matugen image --source-color-index 0 -t scheme-{colorScheme} '{path}' -m '{mode}'"
                )
            )
        else:
            asyncio.create_task(
                utils.exec_sh_async(
                    f"matugen image --source-color-index 0 -t scheme-tonal-spot '{path}' -m '{mode}'"
                )
            )

        user_settings.appearance.wallcolors.set_color_scheme(colorScheme)
        Wallpaper.generatePreviews()
        utils.Timeout(ms=3000, target=lambda: css_manager.reload_all_css())

    def setDarkMode(active):
        schemes = [
            "content",
            "expressive",
            "fidelity",
            "fruit-salad",
            "monochrome",
            "neutral",
            "rainbow",
            "tonal-spot",
        ]
        colorScheme = user_settings.appearance.wallcolors.color_scheme
        path = user_settings.appearance.wallcolors.wallpaper_path
        if active:
            mode = "dark"
            if "lightthemeoverrides" in css_manager.list_css_info_names():
                css_manager.remove_css("lightthemeoverrides")
        else:
            mode = "light"
            if "lightthemeoverrides" not in css_manager.list_css_info_names():
                css_manager.apply_css(
                    CssInfoPath(
                        name="lightthemeoverrides",
                        path=os.path.expanduser(
                            "~/.config/ignis/styles/lightthemeoverrides.scss"
                        ),
                        compiler_function=lambda path: utils.sass_compile(path=path),
                        priority="user",
                    )
                )

        if colorScheme in schemes:
            asyncio.create_task(
                utils.exec_sh_async(
                    f"matugen image --source-color-index 0 -t scheme-{colorScheme} '{path}' -m '{mode}'"
                )
            )
            asyncio.create_task(
                utils.exec_sh_async(
                    f"gsettings set org.gnome.desktop.interface color-scheme 'prefer-{mode}'"
                )
            )
        else:
            asyncio.create_task(
                utils.exec_sh_async(
                    f"matugen image --source-color-index 0 -t scheme-tonal-spot '{path}' -m '{mode}'"
                )
            )
            asyncio.create_task(
                utils.exec_sh_async(
                    f"gsettings set org.gnome.desktop.interface color-scheme 'prefer-{mode}'"
                )
            )

        user_settings.appearance.wallcolors.set_dark_mode(active)
        Wallpaper.generatePreviews()
        utils.Timeout(ms=2000, target=lambda: css_manager.reload_all_css())

    @staticmethod
    def generatePreviews():
        async def do_generate():
            schemes = [
                "content",
                "expressive",
                "fidelity",
                "fruit-salad",
                "monochrome",
                "neutral",
                "rainbow",
                "tonal-spot",
            ]
            path = user_settings.appearance.wallcolors.wallpaper_path
            if not path or not os.path.exists(path):
                return

            current_mode = (
                "dark" if user_settings.appearance.wallcolors.dark_mode else "light"
            )
            current_scheme = user_settings.appearance.wallcolors.color_scheme
            if current_scheme not in schemes:
                current_scheme = "tonal-spot"

            scss_file_path = os.path.expanduser(
                "~/.config/ignis/styles/preview-colors.scss"
            )
            meta_file_path = os.path.expanduser(
                "~/.config/ignis/styles/.preview-colors.meta.json"
            )
            try:
                stat = os.stat(path)
                cache_key = {
                    "path": os.path.abspath(path),
                    "mtime_ns": stat.st_mtime_ns,
                    "size": stat.st_size,
                    "mode": current_mode,
                    "scheme": current_scheme,
                }
                if os.path.exists(scss_file_path):
                    with open(meta_file_path) as f:
                        cached_key = json.load(f)
                    if cached_key == cache_key:
                        return
            except (OSError, ValueError):
                cache_key = None

            scss_content = ""

            tasks_palette = []
            for scheme in schemes:
                command = f"matugen image --source-color-index 0 -t scheme-{scheme} '{path}' -m {current_mode} --json hex --dry-run"
                tasks_palette.append(utils.exec_sh_async(command))

            tasks_theme = []
            for mode in ["light", "dark"]:
                command = f"matugen image --source-color-index 0 -t scheme-{current_scheme} '{path}' -m {mode} --json hex --dry-run"
                tasks_theme.append(utils.exec_sh_async(command))

            all_results = await asyncio.gather(*(tasks_palette + tasks_theme))

            results_palette = all_results[: len(schemes)]
            results_theme = all_results[len(schemes) :]

            for i, result in enumerate(results_palette):
                scheme = schemes[i]
                if result.stdout:
                    try:
                        data = json.loads(result.stdout)
                        # matugen-bin
                        if isinstance(data.get("colors", {}).get(current_mode), dict):
                            for color_name, raw_value in data["colors"][
                                current_mode
                            ].items():
                                color_value = _color_hex(raw_value)
                                if not isinstance(color_value, str):
                                    continue
                                variable_name = (
                                    f"palette-{scheme}-{color_name.replace('_', '-')}"
                                )
                                scss_content += f"${variable_name}: {color_value};\n"
                        # matugen-git (as of r107.ga49399b) and matugen 4.2+
                        else:
                            for color_name, values in data["colors"].items():
                                if isinstance(values, dict) and current_mode in values:
                                    color_value = _color_hex(values[current_mode])
                                    if not isinstance(color_value, str):
                                        continue
                                    variable_name = f"palette-{scheme}-{color_name.replace('_', '-')}"
                                    scss_content += (
                                        f"${variable_name}: {color_value};\n"
                                    )
                    except json.JSONDecodeError as e:
                        stderr = result.stderr if result.stderr else ""
                        print(
                            f"Failed to decode json for palette {scheme}: {stderr} | {e}"
                        )
                        pass

            for i, result in enumerate(results_theme):
                mode = ["light", "dark"][i]
                if result.stdout:
                    try:
                        # matugen-bin
                        data = json.loads(result.stdout)
                        if isinstance(data.get("colors", {}).get(mode), dict):
                            for color_name, raw_value in data["colors"][mode].items():
                                color_value = _color_hex(raw_value)
                                if not isinstance(color_value, str):
                                    continue
                                variable_name = (
                                    f"theme-{mode}-{color_name.replace('_', '-')}"
                                )
                                scss_content += f"${variable_name}: {color_value};\n"
                        # matugen-git (as of r107.ga49399b) and matugen 4.2+
                        else:
                            for color_name, values in data["colors"].items():
                                if isinstance(values, dict) and mode in values:
                                    color_value = _color_hex(values[mode])
                                    if not isinstance(color_value, str):
                                        continue
                                    variable_name = (
                                        f"theme-{mode}-{color_name.replace('_', '-')}"
                                    )
                                    scss_content += (
                                        f"${variable_name}: {color_value};\n"
                                    )
                    except json.JSONDecodeError as e:
                        stderr = result.stderr if result.stderr else ""
                        print(
                            f"Failed to decode json for theme preview {mode}: {stderr} | {e}"
                        )
                        pass
            if not scss_content:
                return
            os.makedirs(os.path.dirname(scss_file_path), exist_ok=True)
            with open(scss_file_path, "w") as f:
                f.write(scss_content)
            if cache_key is not None:
                try:
                    with open(meta_file_path, "w") as f:
                        json.dump(cache_key, f)
                except OSError:
                    pass

        asyncio.create_task(do_generate())