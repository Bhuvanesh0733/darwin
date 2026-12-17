import pytest

from darwin.cli import main


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    captured = capsys.readouterr()
    assert "0.1.0" in captured.out or "0.1.0" in captured.err

def test_config_cmd(capsys):
    assert main(["config"]) == 0
    captured = capsys.readouterr()
    assert '"population": 12' in captured.out

def test_config_cmd_missing_path(capsys):
    assert main(["config", "--path", "missing.toml"]) == 1
    captured = capsys.readouterr()
    assert "Error" in captured.err

def test_no_args():
    assert main([]) == 0
