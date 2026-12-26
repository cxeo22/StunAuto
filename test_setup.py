import io
import unittest
from unittest.mock import patch
import driver_setup as driver


class TestSetup(unittest.TestCase):
    @patch.object(driver, "fetch_installer")
    @patch.object(driver, "installed", return_value=True)
    def test_existing(self, installed, fetch):
        self.assertEqual(driver.prepare(print), "")
        fetch.assert_not_called()

    @patch.object(driver, "installed", return_value=False)
    @patch.object(driver, "launch")
    def test_block_bad_download(self, launch, installed):
        with patch.object(driver.urllib.request,"urlopen",return_value=io.BytesIO(b"wrong")):
            self.assertIn("blocked",driver.prepare(lambda _: None))
        launch.assert_not_called()

    @patch.object(driver, "installed", side_effect=[False,True])
    @patch.object(driver, "fetch_installer", return_value="mock.exe")
    @patch.object(driver, "launch", return_value=0)
    def test_resume(self, launch, fetch, installed):
        self.assertEqual(driver.prepare(lambda _: None),"")
        launch.assert_called_once_with("mock.exe")

    @patch.object(driver, "installed", return_value=False)
    @patch.object(driver, "fetch_installer", return_value="mock.exe")
    @patch.object(driver, "launch", return_value=1)
    def test_cancel(self, launch, fetch, installed):
        self.assertIn("Retry",driver.prepare(lambda _: None))
