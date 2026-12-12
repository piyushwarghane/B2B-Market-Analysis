import json
import os
import shutil
import subprocess

import pytest

from tests.conftest import ROOT

NODE = shutil.which("node")

SCRIPT = r"""
const fs = require('fs');
const src = fs.readFileSync('dashboard/app.js', 'utf8');
const required = eval(src.match(/const REQUIRED_FIELDS = (\[[\s\S]*?\]);/)[1]);
const { parseCSV, toRecord } = require('./dashboard/app.js');
const { header, records } = parseCSV(fs.readFileSync('data/processed/dashboard_data.csv', 'utf8'));
const edge = parseCSV('\uFEFFa,b\r\n1,"x, ""y"" z"\r\n\r\n');
console.log(JSON.stringify({
  missing: required.filter((f) => !header.includes(f)),
  rows: records.length,
  nan: records.map(toRecord).flatMap((r) => Object.entries(r).filter(([, v]) => Number.isNaN(v)).map(([k]) => k)),
  edge: edge.records,
}));
"""


@pytest.mark.skipif(NODE is None, reason="Node.js not installed")
def test_dashboard_parses_pipeline_output():
    out = subprocess.run([NODE, "-e", SCRIPT], cwd=ROOT, capture_output=True, text=True, check=True)
    result = json.loads(out.stdout)
    assert result["missing"] == []
    assert result["rows"] == 13
    assert result["nan"] == []
    assert result["edge"] == [{"a": "1", "b": 'x, "y" z'}]
