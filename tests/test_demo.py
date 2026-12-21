"""Tests for the defense shortcuts, input and real offline analysis."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from depgraph import demo
from depgraph.plantuml import PNG_SIGNATURE, RenderError
from fake_registry import fake_fetch


class DemoTests(unittest.TestCase):
    """Verify the new menu uses actual project functions."""

    def capture(self, action, *args):
        """Collect a demonstration's exit code and printed output."""
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            status = action(*args)
        return status, output.getvalue()

    def test_config(self):
        """Configuration errors are caught without contacting npm."""
        status, output = self.capture(demo.main, ["config"])
        self.assertEqual(status, 0)
        self.assertIn("--max-depth 0", output)
        self.assertIn("package   = chalk", output)

    def test_direct(self):
        """The real registry client reads the selected version's specs."""
        status, output = self.capture(
            demo.direct_dependencies, "app", "1.0.0", fake_fetch)
        self.assertEqual(status, 0)
        self.assertIn("lib: ^1.0.0", output)
        self.assertIn("util: ~2.1.0", output)

    def test_offline_direct(self):
        """The synthetic data is visibly labelled as a teaching fixture."""
        status, output = self.capture(demo.main, ["offline-direct"])
        self.assertEqual(status, 0)
        self.assertIn("не живые данные", output)
        self.assertIn("lib: ^1.0.0", output)

    def test_graph(self):
        """The graph stage runs offline and reports cycles."""
        with patch("depgraph.app.render_png") as renderer:
            status, output = self.capture(demo.main, ["graph"])
        self.assertEqual(status, 0)
        self.assertIn("A -> B -> C -> A", output)
        self.assertIn("максимальная глубина 1", output)
        renderer.assert_not_called()

    def test_reverse(self):
        """The reverse shortcut finds the real transitive dependents."""
        status, output = self.capture(demo.main, ["reverse"])
        self.assertEqual(status, 0)
        self.assertIn("D [0] <- B, C", output)
        self.assertIn("B [1] <- A", output)

    def test_custom(self):
        """Input is parsed by the real repository and graph analyser."""
        replies = ["A: B", "B: A", "", "A", "3", "n", "n"]
        with patch("builtins.input", side_effect=replies):
            status, output = self.capture(demo.main, ["custom"])
        self.assertEqual(status, 0)
        self.assertIn("A -> B -> A", output)

    def test_custom_error(self):
        """Bad graph input reports validation failure."""
        replies = ["a: B", "", "A", "3", "n", "n"]
        with patch("builtins.input", side_effect=replies):
            status, output = self.capture(demo.main, ["custom"])
        self.assertEqual(status, 1)
        self.assertIn("Ошибка", output)

    def test_puml(self):
        """Offline rendering writes real PlantUML, never a fake PNG."""
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(demo, "OUT", Path(folder)):
                status, _ = self.capture(demo.main, ["puml"])
            path = Path(folder, "test_cycle.puml")
            self.assertIn("@startuml", path.read_text(encoding="utf-8"))
            self.assertFalse(path.with_suffix(".png").exists())
        self.assertEqual(status, 0)

    def test_image(self):
        """The image shortcut invokes the renderer and opens its output."""
        data = PNG_SIGNATURE + b"test renderer fixture"
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(demo, "OUT", Path(folder)), \
                    patch("depgraph.app.render_png", return_value=data), \
                    patch.object(demo, "open_image") as opener:
                status, _ = self.capture(demo.main, ["image"])
            self.assertEqual(Path(folder, "test_cycle.png").read_bytes(),
                             data)
            opener.assert_called_once()
        self.assertEqual(status, 0)

    def test_open_image_on_mac(self):
        """The macOS viewer is opened with a separate path argument."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "graph with spaces.png")
            path.touch()
            with patch("depgraph.demo.sys.platform", "darwin"), \
                    patch("depgraph.demo.subprocess.run") as runner:
                self.capture(demo.open_image, path)
            runner.assert_called_once_with(["open", str(path)], check=True)

    def test_failed_image_keeps_source(self):
        """A renderer error leaves the real source but no new picture."""
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(demo, "OUT", Path(folder)), \
                    patch("depgraph.app.render_png",
                          side_effect=RenderError("offline")):
                status, _ = self.capture(demo.main, ["image"])
            self.assertTrue(Path(folder, "test_cycle.puml").exists())
            self.assertFalse(Path(folder, "test_cycle.png").exists())
        self.assertEqual(status, 1)

    def test_test_shortcut(self):
        """The shortcut preserves the real test runner exit code."""
        with patch("depgraph.demo.subprocess.run") as runner:
            runner.return_value.returncode = 1
            status, _ = self.capture(demo.main, ["test"])
        self.assertEqual(status, 1)
        self.assertIn("unittest", runner.call_args.args[0])

    def test_help_on_mac(self):
        """Show portable command examples on macOS."""
        with patch("depgraph.demo.os.name", "posix"):
            status, output = self.capture(demo.main, ["help"])
        self.assertEqual(status, 0)
        self.assertIn("bash run.sh test", output)

    def test_original_cli(self):
        """Existing options are still forwarded unchanged."""
        args = ["--package", "chalk", "--repo", demo.URL,
                "--version", "2.4.2"]
        with patch("depgraph.app.main", return_value=0) as original:
            self.assertEqual(demo.main(args), 0)
        original.assert_called_once_with(args)
