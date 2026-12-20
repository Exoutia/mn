from typer.testing import CliRunner

from mn.cli import app

runner = CliRunner()


def test_first_time_setup_and_list(tmp_path, monkeypatch):
    fake_config_dir = tmp_path / "config"
    fake_notes_dir = tmp_path / "my_notes"
    monkeypatch.setenv("MN_CONFIG_DIR", str(fake_config_dir))

    # Simulate first-time user answering the single notes directory prompt
    result = runner.invoke(app, ["list"], input=f"{fake_notes_dir}\n")

    assert result.exit_code == 0
    assert "Setup complete!" in result.output
    assert (fake_config_dir / "config.toml").exists()
    assert (fake_notes_dir / ".templates").is_dir()

    # Second run should skip setup and work immediately
    second_run = runner.invoke(app, ["list"])
    assert second_run.exit_code == 0
    assert "Setup complete!" not in second_run.output
    assert "Listing all todos..." in second_run.output
