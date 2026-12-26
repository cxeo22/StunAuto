import io, hashlib, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import updates as u

class TestUpdate(unittest.TestCase):
    def test_release(self):
        tag="v999.0.0"
        data=b"sample"
        url=f"{u.HOME}/download/{tag}/StunAuto.exe"
        asset=dict(browser_download_url=url,size=len(data),digest="sha256:"+hashlib.sha256(data).hexdigest())
        release=dict(tag_name=tag,assets=[asset])
        info=u.candidate(release)
        self.assertTrue(info)
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(u,"fetch",return_value=io.BytesIO(data)):
                self.assertEqual(u.download(info,folder).read_bytes(),data)
            with patch.object(u,"fetch",return_value=io.BytesIO(b"broken")):
                with self.assertRaises(ValueError): u.download(info,folder)
        self.assertIsNone(u.candidate(dict(release,tag_name="v"+u.VERSION)))
        self.assertIsNone(u.candidate(dict(release,prerelease=True)))
        asset["browser_download_url"]="https://example.org/StunAuto.exe"
        self.assertIsNone(u.candidate(release))
