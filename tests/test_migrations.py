import pkgutil
import sys
from importlib import import_module
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from newsletter import migrations


class MigrationsWithoutSorlTestCase(SimpleTestCase):
    @override_settings(NEWSLETTER_THUMBNAIL='no-thumbnail')
    def test_migrations_import_without_sorl(self):
        """
        Migrations import when another thumbnailer is used and sorl-thumbnail
        is not installed (#426).
        """
        # Import the migrations and the field they use again, without sorl
        modules = {
            name: module for name, module in sys.modules.items()
            if not name.startswith('newsletter.migrations.')
            and name != 'newsletter.fields'
        }
        modules.update({
            'sorl': None,
            'sorl.thumbnail': None,
            'sorl.thumbnail.fields': None,
        })

        names = [
            name for _, name, _ in pkgutil.iter_modules(migrations.__path__)
        ]
        self.assertIn('0001_initial', names)

        with patch.dict(sys.modules, modules, clear=True):
            for name in names:
                with self.subTest(migration=name):
                    import_module('newsletter.migrations.' + name)
