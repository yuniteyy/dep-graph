"""Short commands and interactive demonstrations for the defense."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from . import app
from .cli import ConfigError, format_config, parse_args
from .errors import ToolError
from .plantuml import to_plantuml, write_file
from .registry import NpmRegistry, fetch_json

ROOT = Path(__file__).resolve().parents[2]
REPOS = ROOT / "examples" / "repos"
OUT = ROOT / "out"
URL = "https://registry.npmjs.org"
DEMO_PACKAGES = (("chalk", "2.4.2"), ("react-dom", "18.2.0"),
                 ("ansi-styles", "3.2.1"))
DEMO_TIMEOUT = 10


def quick_fetch(url):
    """Use a shorter timeout for interactive registry requests."""
    return fetch_json(url, timeout=DEMO_TIMEOUT)


def remote_args(name, version, depth="3"):
    """Build validated-by-CLI options for an npm package."""
    return ["--package", name, "--repo", URL, "--version", version,
            "--max-depth", str(depth)]


def test_args(path, package="A", depth="10", reverse=False):
    """Build options for a local graph file."""
    args = ["--repo-mode", "test", "--repo", str(path),
            "--package", package, "--max-depth", str(depth)]
    if reverse:
        args.append("--reverse")
    return args


def show_config():
    """Stage 1: configuration and validation, without network."""
    print("\nЭтап 1. Параметры командной строки")
    args = remote_args("chalk", "2.4.2")
    print("Параметры:", " ".join(args))
    print("\n".join(format_config(parse_args(args))))
    print("\nПроверка неправильных параметров (ошибки ожидаются):")
    bad = (("--package", "BAD!"), ("--repo", "wrong-url"),
           ("--version", "latest"), ("--max-depth", "0"),
           ("--output", "graph.txt"), ("--repo-mode", "test"))
    failed = False
    for flag, value in bad:
        try:
            parse_args([*args, flag, value])
        except ConfigError as error:
            print(f"{flag} {value}: {error}")
        else:
            print(f"Ошибка не выявлена: {flag} {value}")
            failed = True
    return int(failed)


def direct_dependencies(name, version, fetch=quick_fetch):
    """Stage 2: call the original registry client, no visualization."""
    config = parse_args(remote_args(name, version))
    registry = NpmRegistry(config.repo, fetch)
    deps = registry.direct_dependencies(config.package, config.version)
    print(f"Прямые зависимости {name}@{version}:")
    for dep, spec in sorted(deps.items()):
        print(f"  {dep}: {spec}")
    if not deps:
        print("  (нет зависимостей)")
    return 0


def show_direct():
    """Show actual npm metadata for chalk."""
    print("\nЭтап 2. Прямые зависимости из реестра npm (интернет)")
    return direct_dependencies(*DEMO_PACKAGES[0])


def prompt(label, default):
    """Read a value; an empty line selects the displayed default."""
    return input(f"{label} [{default}]: ").strip() or default


def own_direct():
    """Get direct dependencies for a user-selected package/version."""
    name = prompt("Пакет npm", "chalk")
    version = prompt("Версия", "2.4.2")
    return direct_dependencies(name, version)


def offline_fetch(url):
    """Return explicitly synthetic npm-format metadata for offline demo."""
    return {"versions": {"1.0.0": {"dependencies": {
        "lib": "^1.0.0", "util": "~2.1.0"}}}}


def offline_direct():
    """Exercise the same registry client on a labelled local fixture."""
    print("\nЭтап 2. Учебный ответ npm (без интернета, не живые данные)")
    return direct_dependencies("demo", "1.0.0", fetch=offline_fetch)


def local_report(filename, package="A", depth="10", reverse=False):
    """Print a real graph report without contacting PlantUML."""
    path = REPOS / filename
    print(f"\nФайл: {filename}\n{path.read_text(encoding='utf-8-sig')}")
    config = parse_args(test_args(path, package, depth, reverse))
    app.analyse(config, quick_fetch)
    return 0


def show_graph():
    """Stage 3: breadth-first search, depth limit and cycle detection."""
    print("\nЭтап 3. BFS: глубина и циклические зависимости")
    local_report("simple.txt", depth="3")
    for depth in ("1", "3", "10"):
        local_report("chain.txt", depth=depth)
    local_report("cycle.txt")
    local_report("self_loop.txt")
    return 0


def show_reverse():
    """Stage 4: reverse traversal using the original repository."""
    print("\nЭтап 4. Кто зависит от выбранного пакета")
    local_report("simple.txt", package="D", reverse=True)
    local_report("simple.txt", package="A", reverse=True)
    local_report("cycle.txt", reverse=True)
    return 0


def open_image(path):
    """Open a freshly generated PNG on macOS/Windows; print its path."""
    if not path.is_file():
        print(f"Файл не найден: {path}")
        return
    try:
        if sys.platform == "darwin":
            subprocess.run(["open", str(path)], check=True)
        elif os.name == "nt":
            os.startfile(str(path))
    except (OSError, subprocess.SubprocessError) as error:
        print(f"Открой изображение вручную: {error}")
    print(f"Изображение: {path}")


def diagram(args, name, png=False, open_png=False):
    """Analyse and save PlantUML; render only on explicit request."""
    OUT.mkdir(exist_ok=True)
    image = OUT / f"{name}.png"
    config = parse_args([*args, "--output", str(image), "--print-puml"])
    graph, title = app.analyse(config, quick_fetch)
    if png:
        print("Отрисовка PlantUML (интернет или локальный plantuml.jar)",
              flush=True)
        app.visualize(graph, title, config, app.render_png)
        if open_png:
            open_image(image)
    else:
        text = to_plantuml(graph, title, config.reverse)
        path = image.with_suffix(".puml")
        write_file(str(path), text)
        print(text, end="")
        print(f"Исходник PlantUML: {path} (PNG не запрашивался)")
    return 0


def show_puml():
    """Stage 5 offline: generate actual PlantUML text."""
    print("\nЭтап 5. Исходник PlantUML (без интернета)")
    return diagram(test_args(REPOS / "cycle.txt"), "test_cycle")


def show_image():
    """Stage 5: generate and open a real PNG via PlantUML."""
    print("\nЭтап 5. Визуализация тестового цикла")
    return diagram(test_args(REPOS / "cycle.txt"), "test_cycle",
                   png=True, open_png=True)


def show_packages():
    """Stage 5: render graphs of three real npm packages."""
    print("\nЭтап 5. Три реальных npm-пакета (нужен интернет)")
    results = []
    for name, version in DEMO_PACKAGES:
        print(f"\n--- {name}@{version} ---")
        args = remote_args(name, version, "10")
        results.append(safe_call(diagram, args, name, True, True))
    return int(any(results))


def own_package():
    """Analyse a package and depth entered interactively."""
    name = prompt("Пакет npm", "chalk")
    version = prompt("Версия", "2.4.2")
    depth = prompt("Макс. глубина", "2")
    args = remote_args(name, version, depth)
    if prompt("Создать PNG? y/n", "n").lower() in ("y", "yes", "д"):
        return diagram(args, "custom_npm", png=True, open_png=True)
    app.analyse(parse_args(args), quick_fetch)
    return 0


def read_graph():
    """Read graph definitions line by line until a blank line."""
    print("Вводи по строкам: A: B C, затем B: D и т.д.")
    print("Пустая строка завершает ввод.")
    lines = []
    while True:
        line = input("graph> ")
        if not line.strip():
            return "\n".join(lines)
        lines.append(line)


def own_graph():
    """Analyse a custom graph using a temporary test repository file."""
    source = read_graph()
    if not source:
        return 0
    package = prompt("Корневой пакет", "A")
    depth = prompt("Макс. глубина", "3")
    reverse = prompt("Обратные зависимости? y/n", "n").lower() == "y"
    png = prompt("Создать PNG? y/n", "n").lower() == "y"
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "custom.txt"
        path.write_text(source, encoding="utf-8")
        args = test_args(path, package, depth, reverse)
        if png:
            return diagram(args, "custom", png=True, open_png=True)
        app.analyse(parse_args(args), quick_fetch)
    return 0


def run_tests(extra=()):
    """Run actual existing and new tests, preserving failure status."""
    print("\nАвтоматические тесты", flush=True)
    command = [sys.executable, "-m", "unittest", "discover", "-s",
               str(ROOT / "tests"), "-v", *extra]
    return subprocess.run(command, cwd=ROOT, check=False).returncode


def compare_npm(spec=None):
    """Run the original comparison script (npm is the reference only)."""
    if not shutil.which("npm") and not shutil.which("npm.cmd"):
        print("Для сравнения установи Node.js с npm.")
        return 1
    if spec is None:
        name = prompt("Пакет npm", "chalk")
        version = prompt("Версия", "2.4.2")
    else:
        name, _, version = spec.rpartition("@")
    parse_args(remote_args(name, version))
    print("Сравнение с npm ls (нужен интернет; может занять время).",
          flush=True)
    script = ROOT / "scripts" / "compare_with_npm.py"
    command = [sys.executable, str(script), f"{name}@{version}"]
    return subprocess.run(command, cwd=ROOT, check=False).returncode


def safe_call(action, *args):
    """Report validation/network/input failures without losing the menu."""
    try:
        return action(*args)
    except (ConfigError, ToolError, OSError, ValueError) as error:
        print(f"Ошибка: {error}", file=sys.stderr)
        return 1
    except SystemExit as error:
        return error.code
    except (EOFError, KeyboardInterrupt):
        print("\nДействие отменено.")
        return 1


def show_all():
    """Run a complete offline demonstration, including real tests."""
    print("Автодемонстрация без сети: этап 2 на учебных данных, "
          "этап 5 до PlantUML. Живой npm и PNG — отдельно.")
    actions = (show_config, offline_direct, show_graph, show_reverse,
               show_puml, run_tests)
    results = [safe_call(action) for action in actions]
    status = int(any(results))
    print("\nИтог: " + ("есть ошибки" if status else "все проверки прошли"))
    return status


MENU = """
=== dep-graph | Вариант 14 ===
1. Этап 1 — параметры и ошибки
2. Этап 2 — прямые зависимости chalk (npm)
3. Этап 3 — BFS, глубина и циклы (без сети)
4. Этап 4 — обратные зависимости (без сети)
5. Этап 5 — PlantUML и PNG тестового графа
6. Автоматические тесты
7. Ввести собственный тестовый граф
8. Ввести свой npm-пакет, версию и глубину
9. Все этапы и тесты (офлайн, без PNG)
10. Этап 5 — PNG трёх реальных npm-пакетов
11. Сравнить с npm ls (нужен npm)
12. Только PlantUML (без сети)
13. Этап 2 — ввести пакет для прямых зависимостей
0. Выход
"""

ACTIONS = {
    "1": show_config, "config": show_config,
    "2": show_direct, "direct": show_direct,
    "3": show_graph, "graph": show_graph,
    "4": show_reverse, "reverse": show_reverse,
    "5": show_image, "image": show_image,
    "6": run_tests, "test": run_tests, "tests": run_tests,
    "7": own_graph, "custom": own_graph,
    "8": own_package, "npm": own_package,
    "9": show_all, "all": show_all,
    "10": show_packages, "packages": show_packages,
    "11": compare_npm, "compare": compare_npm,
    "12": show_puml, "puml": show_puml,
    "13": own_direct, "own-direct": own_direct,
    "offline-direct": offline_direct,
}


def menu():
    """Select actions by number; Enter returns to the menu."""
    while True:
        print(MENU)
        try:
            choice = input("Выбери номер: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if choice == "0":
            return 0
        action = ACTIONS.get(choice)
        if action is None:
            print("Выбери число от 0 до 13.")
            continue
        status = safe_call(action)
        if status:
            print(f"Код завершения: {status}")
        try:
            input("\nEnter — вернуться в меню...")
        except (EOFError, KeyboardInterrupt):
            return 0


def show_help():
    """Print shortcut examples for the current operating system."""
    print(MENU)
    command = "run" if os.name == "nt" else "bash run.sh"
    for name in ("test", "all", "custom", "npm", "image"):
        print(f"{command} {name}")
    print(f"{command} --help — исходные параметры CLI")
    return 0


def main(argv=None):
    """Dispatch shortcuts; retain all original command-line options."""
    args = sys.argv[1:] if argv is None else argv
    if not args:
        return menu()
    if args[0].lower() in ("test", "tests"):
        return safe_call(run_tests, args[1:])
    if len(args) == 2 and args[0].lower() == "compare":
        return safe_call(compare_npm, args[1])
    if len(args) == 1:
        name = args[0].lower()
        if name in ACTIONS:
            return safe_call(ACTIONS[name])
        if name == "help":
            return show_help()
    return app.main(args)


if __name__ == "__main__":
    sys.exit(main())
