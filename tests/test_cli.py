from darwin.cli import main
import pytest

def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    captured = capsys.readouterr()
    assert "0.1.0" in captured.out or "0.1.0" in captured.err

def test_config_cmd(capsys):
    # This assumes darwin.toml exists in the root, which it does
    assert main(["config"]) == 0
    captured = capsys.readouterr()
    assert '"population": 12' in captured.out
