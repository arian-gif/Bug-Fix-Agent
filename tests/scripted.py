"""A stand-in for Claude that follows a script, so tests are free and repeatable."""

import json
from pathlib import Path

from agents import ModelResponse, Usage
from agents.models.interface import Model
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

PRACTICE = Path(__file__).resolve().parent.parent / "practice"
BROKEN_TEST = "tests/test_cart.py::test_total_with_large_price"
BAD_FIX = 'float(text.split(",")[0])'
GOOD_FIX = 'float(text.replace(",", ""))'


class ScriptedModel(Model):
    """Each step is either text to say, or a (tool, arguments) pair to call."""

    def __init__(self, *steps):
        self.steps = list(steps)
        self.seen = []  # what was sent to the model each time
        self.tools = []  # which tools it was offered each time

    async def get_response(self, system_instructions, input, model_settings, tools, *args, **kwargs):
        self.seen.append(json.dumps(input, default=str))
        self.tools.append({tool.name for tool in tools})
        step = self.steps.pop(0)
        if isinstance(step, str):
            text = ResponseOutputText(text=step, type="output_text", annotations=[])
            output = ResponseOutputMessage(
                id="m", role="assistant", status="completed", type="message", content=[text]
            )
        else:
            name, arguments = step
            output = ResponseFunctionToolCall(
                call_id=f"call{len(self.seen)}",
                name=name,
                arguments=json.dumps(arguments),
                type="function_call",
            )
        usage = Usage(requests=1, input_tokens=1000, output_tokens=100, total_tokens=1100)
        return ModelResponse(output=[output], usage=usage, response_id=None)

    def stream_response(self, *args, **kwargs):
        raise NotImplementedError


def edit(new: str, path: str = "shop/prices.py") -> tuple:
    return "edit_file", {"path": path, "old": "float(text)", "new": new}
