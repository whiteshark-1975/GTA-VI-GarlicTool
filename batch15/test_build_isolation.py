"""Offline regression checks for private data and rebuild isolation."""
import ast
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import build_exe as builder


class BuildIsolationTests(unittest.TestCase):
    def test_public_templates_do_not_carry_an_identity(self):
        source=Path(__file__).resolve().parents[1]
        settings=json.loads((source/"config.example.json").read_text(encoding="utf-8"))
        self.assertFalse(settings["display"]["host_id"])
        self.assertFalse(any(settings["active"].values()))
        self.assertEqual(set(settings["garlic"]),{"server"})
        template=ast.parse((source/"shuttle/config.example.py").read_text(encoding="utf-8"))
        values={stmt.targets[0].id:stmt.value for stmt in template.body
                if isinstance(stmt,ast.Assign) and isinstance(stmt.targets[0],ast.Name)}
        for key in ("GARLIC_KEY","INSTALL_ID","DONOR_KEY","PS5_HOST","CONSOLE_ID",
                    "ACCOUNTS","DEFAULT_OWNER","ENGINE_TOKEN","FORBIDDEN_OWNERS"):
            self.assertFalse(ast.literal_eval(values[key]),key)

    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.zip=self.root/"release"/"tool.zip"
        self.live=self.zip.parent/builder.PACKAGE/"batch15/private/save-archive/checkpoint"
        self.live.parent.mkdir(parents=True)
        self.live.write_bytes(b"untouched")
        self.zip.write_bytes(b"previous")
        self.public=self.root/builder.PUBLIC_SAVE
        self.public.parent.mkdir(parents=True)
        self.public.write_bytes(b"example")
        self.public.with_name("SARC0002").write_bytes(b"personal")
        for key,value in (("ROOT",self.root),("ZIP",self.zip)):
            change=patch.object(builder,key,value)
            change.start()
            self.addCleanup(change.stop)

    def test_isolated_rebuild(self):
        def simulate(stage):
            output=stage/builder.PACKAGE
            builder.copy_public_save(output)
            archive=stage/self.zip.name
            builder.zip_out(output,archive)
            return archive
        with patch.object(builder,"build",side_effect=simulate):
            builder.main()
        with ZipFile(self.zip) as archive:
            self.assertEqual(archive.namelist(),[builder.PACKAGE+"/saves/999/SARC0001"])
        self.assertEqual(self.live.read_bytes(),b"untouched")

    def test_failed_build_preserves_installed_files_and_old_zip(self):
        with patch.object(builder,"build",side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                builder.main()
        self.assertEqual(self.zip.read_bytes(),b"previous")
        self.assertEqual(self.live.read_bytes(),b"untouched")

    def test_extract_over_install_preserves_both_configs_and_library(self):
        output=self.root/"stage"
        builder.copy_public_save(output)
        installed=self.zip.parent/builder.PACKAGE
        configs={"config.json":"config.example.json","shuttle/config.py":"shuttle/config.example.py"}
        for active,template in configs.items():
            path=installed/active
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(b"personal")
            sample=output/template
            sample.parent.mkdir(parents=True,exist_ok=True)
            sample.write_bytes(b"defaults")
        archive=self.root/"update.zip"
        builder.zip_out(output,archive)
        with ZipFile(archive) as package:
            package.extractall(self.zip.parent)
        for active,template in configs.items():
            self.assertEqual((installed/active).read_bytes(),b"personal")
            self.assertEqual((installed/template).read_bytes(),b"defaults")
        self.assertEqual(self.live.read_bytes(),b"untouched")

    def test_reject_private_data_in_staging(self):
        for i,name in enumerate(("batch15/private/draft.json","saves/999/SARC0002","shuttle/data/user",
                                 "backend/session.dpapi","shuttle/runtime/engine/SARC0009",
                                 "config.json","shuttle/config.py","config.json.tmp","shuttle/config.py.bak",
                                 "donors/orig/info","presets/file","metadata.db","param.sfo",
                                 "shuttle/runtime/vendor/poc/templates/single-save.db-wal","download-entry.txt")):
            out=self.root/str(i)
            builder.copy_public_save(out)
            file=out/name
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_bytes(b"private")
            with self.assertRaises(SystemExit):
                builder.zip_out(out,self.root/f"{i}.zip")
