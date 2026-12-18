"""Network-free model exercising the same Pydantic AI tool and validation loop as DeepSeek."""

import json
from pydantic_ai.messages import (
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
    UserPromptPart,
)
from pydantic_ai.models.function import FunctionModel


class ResearchModel:
    def __init__(self, *, broken=False):
        self.calls = 0
        self.model = FunctionModel(self.respond)
        self.broken = broken
        self.runs = []

    def respond(self, messages, info):
        self.calls += 1
        parts = [p for m in messages for p in m.parts]
        manifest = json.loads(
            next(p.content for p in parts if isinstance(p, UserPromptPart))
        )
        ids = [i["id"] for i in manifest["items"]]
        if not any(isinstance(p, ToolReturnPart) for p in parts):
            self.runs.append((manifest, info.instructions))
            return ModelResponse(parts=[ToolCallPart("read_activity", {"ids": ids})])
        refs = [f"A{ids[0]}"]
        payload = dict(
            overview="Deployed!" if self.broken else "Adds a report and a fix.",
            overview_refs=refs,
            closing="One draft remains open.",
            closing_refs=refs,
            items=[
                dict(
                    id=n,
                    category="Fix" if n == 2 else "Feature",
                    detail="Scopes data to each verified account.",
                    refs=[f"A{n}"],
                )
                for n in ids
            ],
        )
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, payload)])
