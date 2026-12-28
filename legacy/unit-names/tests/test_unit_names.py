import csv
import io
import unittest
import json
import tempfile
from pathlib import Path
from contextlib import redirect_stdout
from unittest.mock import patch
from patches import unit_names as names
from patches.unit_names import repair, START, NEXT


class UnitNames(unittest.TestCase):
    def setUp(self):
        self.bad = START + b'"type";"last\r\n' + NEXT + b'"model";;\r\n'
        self.good = START + b'"type";"last";;\r\n' + NEXT + b'"model";;\r\n'

    def test_minimal_edit(self):
        with self.assertRaises(csv.Error):
            list(csv.reader(io.StringIO(self.bad.decode()), delimiter=";", strict=True))
        self.assertEqual(repair(self.bad), self.good)
        self.assertEqual(repair(self.good), self.good)

    def test_preserve_valid_multiline_rows(self):
        other = b'"other";"a\r\nb";;\r\n'
        self.assertEqual(repair(other + self.bad + other), other + self.good + other)

    def test_unexpected_data(self):
        for raw in (b"", self.bad * 2, self.bad.replace(NEXT,b"other"),
                    self.bad.replace(b'last', b'last"')):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                repair(raw)


class BuiltInNames(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        (self.root / "client").mkdir()
        (self.root / "manifests").mkdir()
        self.target = self.root / "client" / names.NAME
        self.target.write_bytes(b"fixed language fixture")
        self.digest = names.sha(self.target.read_bytes())
        self.manifest = self.root / "manifests/client.json"
        self.manifest.write_text(json.dumps(dict(clientBuild="2.63.0.32", openwtVersion="1.0.2",
                                                 buildId=names.FIXED_BUILD)))
        (self.root / "manifests/published.json").write_text(
            json.dumps(dict(buildId=names.FIXED_BUILD, core={names.NAME: self.digest})))

    def test_102_never_writes(self):
        with patch.object(names, "UPSTREAM_FIXED", self.digest), patch.object(names, "atomic") as write:
            for action in ("deploy", "check", "verify"):
                with redirect_stdout(io.StringIO()) as out:
                    names.run(self.root, action)
                self.assertTrue(json.loads(out.getvalue())["retired"])
            with self.assertRaisesRegex(ValueError, "不能回退"):
                names.run(self.root, "rollback")
            write.assert_not_called()

    def test_unrecognized_language_or_build(self):
        with self.assertRaisesRegex(ValueError, "不匹配"):
            names.run(self.root, "deploy")
        for version in ("1.0.1", "1.0.2", "1.0.3"):
            self.manifest.write_text(json.dumps(dict(clientBuild="2.63.0.32", openwtVersion=version,
                                                     buildId="unknown")))
            for action in ("deploy", "rollback"):
                with self.assertRaises(ValueError):
                    names.run(self.root, action)
        self.assertEqual(names.sha(self.target.read_bytes()), self.digest)


if __name__ == "__main__":
    unittest.main()
