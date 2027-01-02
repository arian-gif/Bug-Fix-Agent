"""Everything both agents share: asking the model, its tools, and the spending cap."""

import os
import sys
from pathlib import Path

import litellm
from agents import Agent, ModelSettings, RunHooks, Runner, set_tracing_disabled
from agents.extensions.models.litellm_model import LitellmModel
from agents.mcp import MCPServerStdio
from agents.models.interface import Model

DEFAULT_MODEL = "anthropic/claude-haiku-5-5"
MAX_STEPS = 20
PROJECT = Path(__file__).resolve().parent.parent

# Traces go to OpenAI's dashboard, which needs an OpenAI key.
set_tracing_disabled(not os.environ.get("OPENAI_API_KEY"))


class OverBudget(Exception):
    """The run has spent its limit."""


class Budget(RunHooks):
    """Adds up the cost of each reply, and refuses new requests once the limit is reached.

    The last request can go slightly over, since its cost is only known afterwards.
    """

    def __init__(self, limit: float, model_name: str):
        self.limit = limit
        self.model_name = model_name
        self.spent = 0.0
        self._cost(1, 1)  # fail now, not halfway, if this model has no known price

    async def on_llm_start(self, *args, **kwargs) -> None:
        if self.spent >= self.limit:
            raise OverBudget(f"Spent ${self.spent:.4f} of a ${self.limit:.2f} limit.")

    async def on_llm_end(self, context, agent, response) -> None:
        self.spent += self._cost(response.usage.input_tokens, response.usage.output_tokens)

    def _cost(self, tokens_in: int, tokens_out: int) -> float:
        return sum(
            litellm.cost_per_token(
                model=self.model_name, prompt_tokens=tokens_in, completion_tokens=tokens_out
            )
        )


async def ask(
    name: str,
    instructions: str,
    message: str,
    *,
    code: Path,
    budget: Budget,
    allow_edits: bool = False,
    model: Model | None = None,
) -> str:
    """Run one agent until it has an answer. It can use our MCP tools on `code`."""
    command = ["-m", "bugfix.mcp_server", str(code)]
    if allow_edits:
        command.append("--allow-edits")

    # The server runs as a separate program and is not given our environment.
    async with MCPServerStdio(
        {"command": sys.executable, "args": command, "cwd": PROJECT},
        cache_tools_list=True,
        client_session_timeout_seconds=30,
    ) as tools:
        agent = Agent(
            name=name,
            instructions=instructions,
            model=model or LitellmModel(model=budget.model_name),
            model_settings=ModelSettings(max_tokens=4096, include_usage=True),
            mcp_servers=[tools],
        )
        result = await Runner.run(agent, message, max_turns=MAX_STEPS, hooks=budget)
        return str(result.final_output)
