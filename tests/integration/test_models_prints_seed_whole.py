"""The `models` command run through `cli.main` with a made model whose sampling carries a large seed (DEFECTS 783).
Every model name is invented."""

import contextlib
import io

from support import harness

import config
from cli import main as cli_main
from services import chat_model_service


def test_the_models_command_prints_the_seed_it_sends_defect():
    # The defect: the line printed for a seed of 123456789 read "seed=1.23457e+08". The fix: a whole number is printed
    # as it is written.
    saved_models, saved_phases = dict(config.settings.models), dict(config.settings.phase_models)
    config.settings.models["acme-small"] = config.ModelSettings(spec="lmstudio:acme-small-vl",
                                                                sampling={"seed": 123456789})
    config.settings.phase_models = {"frames_processing": "acme-small"}
    chat_model_service.get_model.cache_clear()
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed):
            cli_main(["models"])
    finally:
        config.settings.models.clear()
        config.settings.models.update(saved_models)
        config.settings.phase_models = saved_phases
        chat_model_service.get_model.cache_clear()
    harness.check("the seed is printed whole", "seed=123456789" in printed.getvalue(), printed.getvalue()[-600:])
