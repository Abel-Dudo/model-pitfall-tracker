"""Custom Terminus2 subclass that loads its prompt template from a configurable
file path. Used for the v1.3 harness A/B experiment.

Usage:
    tb run --agent-import-path /home/abcreator/experiments/flash-tbench/agents/terminus_custom.py:TerminusCustom \
        --agent-kwarg model_name=deepseek/deepseek-v4-flash \
        --agent-kwarg template_path=/home/abcreator/experiments/flash-tbench/templates/terminus-A.txt
"""
from pathlib import Path

from terminal_bench.agents.terminus_2.terminus_2 import Terminus2


class TerminusCustom(Terminus2):
    """Terminus2 with a configurable prompt template path."""

    def __init__(self, template_path: str, **kwargs) -> None:
        self._custom_template_path = Path(template_path).expanduser().resolve()
        if not self._custom_template_path.is_file():
            raise FileNotFoundError(
                f"template_path does not exist: {self._custom_template_path}"
            )
        # Force JSON parser; our templates use the JSON Terminus protocol.
        kwargs.setdefault("parser_name", "json")
        super().__init__(**kwargs)

    @staticmethod
    def name() -> str:
        return "terminus-custom"

    def _get_prompt_template_path(self) -> Path:
        return self._custom_template_path
