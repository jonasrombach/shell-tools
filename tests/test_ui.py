"""Regression checks for stable terminal redraws and prompt handling."""
import importlib.util
import io
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

from rich.console import Console

spec = importlib.util.spec_from_file_location(
    'magic_repair_ui', Path(__file__).resolve().parents[1] / 'scripts/lib/magic-repair/ui.py')
ui = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ui
spec.loader.exec_module(ui)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.output = io.StringIO()
        self.console = Console(file=self.output, width=80, height=24, color_system=None)
        self.model = ui.Dashboard(clock=lambda: self.now)
        self.view = ui.TerminalView(self.console, self.model)

    def test_state_polls_do_not_change_or_redraw_visible_progress(self):
        self.model.consume({'event': 'selection', 'devices': [{'address': 'keyboard', 'name': 'Magic Keyboard'}]})
        self.model.consume({'event': 'device', 'address': 'keyboard', 'round': 1})
        self.model.consume({'event': 'call_start', 'address': 'keyboard', 'action': '--connect', 'limit_s': 8})
        with patch.object(ui, 'Live') as live:
            self.view.refresh()
            self.now = 0.5
            self.model.consume({'event': 'call_end'})
            self.view.refresh()
            self.model.consume({'event': 'call_start', 'address': 'keyboard', 'action': '--info', 'limit_s': 2})
            self.view.refresh()
            live.return_value.update.assert_not_called()
            self.now = 1.5
            self.view.refresh()
            live.return_value.update.assert_called_once()
            self.console.print(self.model.render())
            output = self.output.getvalue()
            self.assertEqual(output.count('1s elapsed'), 1)
            self.assertIn('Opening the Bluetooth link.', output)
            self.assertNotIn('Up to', output)

    def test_only_open_prompt_pauses_redraws(self):
        with patch.object(ui, 'Live') as live:
            self.view.refresh()
            self.view.raw(b'Bluetooth returned a temporary error.\n')
            live.return_value.stop.assert_not_called()
            self.assertIn('temporary error', self.output.getvalue())
            stderr = Mock(buffer=io.BytesIO())
            with patch.object(sys, 'stderr', stderr):
                self.view.raw(b'Confirm matching passkey (yes/no)? ')
                self.assertIn(b'(yes/no)? ', stderr.buffer.getvalue())
                live.return_value.stop.assert_called_once()
                self.view.refresh()
                live.assert_called_once()
                self.view.resume()
                self.view.refresh()
                self.assertEqual(live.call_count, 2)
