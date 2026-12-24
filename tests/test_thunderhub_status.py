"""Regression coverage for the RaspiBlitz ThunderHub status script."""

import os
import unittest
from unittest.mock import patch

from app.api.models import ProcessResult
from app.apps.models import AppId, AppOnlineStatus
from app.external.result_type.src.result import Ok


class ThunderHubStatusTests(unittest.IsolatedAsyncioTestCase):
    async def status(self, output, app_id=AppId.THUNDERHUB):
        with patch.dict(os.environ, BAPI_RB_SHELL_SCRIPT_PATH=".", BAPI_LN_NODE="none"):
            from app.apps.impl import raspiblitz

        result = Ok(ProcessResult(0, output, ""))
        with patch.object(raspiblitz, "exec_bash_command", return_value=result):
            return await raspiblitz.RaspiBlitzApps().get_app_status_single(app_id)

    async def test_configuration_survives_service_stop_and_restart(self):
        for running, expected in (
            (0, AppOnlineStatus.OFFLINE),
            (1, AppOnlineStatus.ONLINE),
            (0, AppOnlineStatus.OFFLINE),
        ):
            with self.subTest(running=running):
                result = await self.status(
                    f"installed='1'\nconfigured=1\nserviceRunning={running}\n"
                )
                app = result.unwrap()
                self.assertTrue(app.installed)
                self.assertTrue(app.configured)
                self.assertEqual(app.status, expected)

    async def test_legacy_script_without_running_flag(self):
        result = await self.status("installed='1'\n")
        self.assertEqual(result.unwrap().status, AppOnlineStatus.ONLINE)

    async def test_uninstalled_service_stays_offline(self):
        result = await self.status("installed=0\nserviceRunning=1\n")
        self.assertEqual(result.unwrap().status, AppOnlineStatus.OFFLINE)

    async def test_other_apps_keep_their_existing_status(self):
        result = await self.status("installed=1\nserviceRunning=0\n", AppId.RTL)
        self.assertEqual(result.unwrap().status, AppOnlineStatus.ONLINE)

    async def test_service_query_error_still_propagates(self):
        result = await self.status("installed=1\nerror='Status unavailable'\n")
        self.assertTrue(result.is_err())
