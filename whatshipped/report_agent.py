"""Pydantic AI investigation over a bounded, immutable batch of selected evidence."""

import asyncio
import json
import re
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Literal

from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai import Agent, AgentRunError, ModelRetry, RunContext, UsageLimits
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.deepseek import DeepSeekProvider

from . import evidence, store
from .source import digest

PROTOCOL = "report-research-v2"
BATCH_SIZE = 16
MAX_BATCHES = 4


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: int
    category: Literal["Feature", "Fix", "Refactor", "DevOps", "Docs", "Tests", "Other"]
    detail: str = Field(min_length=1, max_length=360)
    refs: list[str] = Field(min_length=1, max_length=12)


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    overview: str = Field(min_length=1, max_length=520)
    overview_refs: list[str] = Field(min_length=1, max_length=24)
    closing: str = Field(min_length=1, max_length=400)
    closing_refs: list[str] = Field(min_length=1, max_length=24)
    items: list[Finding] = Field(min_length=1, max_length=BATCH_SIZE)


@dataclass
class Investigation:
    records: dict
    context: dict
    seen: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)

    def manifest(self):
        return json.dumps(
            dict(
                self.context,
                required_output_ids=list(self.records),
                items=[
                    dict(
                        id=n, stage=parts["activity"][0]["stage"], available=list(parts)
                    )
                    for n, parts in self.records.items()
                ],
            ),
            ensure_ascii=False,
        )

    def read(self, section, ids):
        if not ids or any(type(n) is not int or n not in self.records for n in ids):
            raise ModelRetry("Choose item numbers from this report batch.")
        result = []
        for n in dict.fromkeys(ids):
            for record in self.records[n].get(section, []):
                ref = record["ref"]
                self.seen[ref] = (n, record)
                result.append(
                    {k: v for k, v in record.items() if k not in ("url", "related")}
                )
        self.trace.append(
            dict(
                tool="read_" + section,
                items=list(dict.fromkeys(ids)),
                refs=[v["ref"] for v in result],
            )
        )
        return result

    def citations(self, refs, number=None):
        if len(set(refs)) != len(refs) or any(ref not in self.seen for ref in refs):
            raise ValueError("Cite distinct refs returned by your tools.")
        owners = {self.seen[ref][0] for ref in refs}
        if number is not None and owners != {number}:
            raise ValueError("Each detail can cite only its own item.")
        # A supplementary ref pins the same item's primary actions, only if the agent read them.
        primary = [f"A{n}" for n in sorted(owners)]
        if any(ref not in self.seen for ref in primary):
            raise ValueError("Read the primary activity for every item cited.")
        citations = []
        for ref in dict.fromkeys(primary + refs):
            record = self.seen[ref][1]
            citations.append({k: record[k] for k in ("ref", "label", "url")})
            citations.extend(
                dict(ref=ref, **link) for link in record.get("related", [])
            )
        return citations

    def checked(self, draft):
        from .edition import validate

        batch = [
            dict(id=n, stage=v["activity"][0]["stage"]) for n, v in self.records.items()
        ]
        if sorted(i.id for i in draft.items) != sorted(self.records):
            raise ValueError(
                f"Return exactly {len(batch)} item objects, with ids {list(self.records)} once each. Combine all commits with the same id into ONE short detail."
            )
        result = validate(batch, draft.model_dump())
        for item in draft.items:
            result["items"][str(item.id)]["citations"] = self.citations(
                item.refs, item.id
            )
        result["overviewCitations"] = self.citations(draft.overview_refs)
        result["closingCitations"] = self.citations(draft.closing_refs)
        for text, refs in [
            (draft.overview, draft.overview_refs),
            (draft.closing, draft.closing_refs),
            *((i.detail, i.refs) for i in draft.items),
        ]:
            if re.search(
                r"@\w|#\d|\b(?:in production|went live|rolled out|now live|delivered|published|all tests green|resolved the issue|passed CI|closed the ticket)\b",
                text,
                re.I,
            ):
                raise ValueError("Omit identifiers and unsupported delivery claims.")
            for ref in refs:
                n = self.seen[ref][0]
                action = self.records[n]["activity"][0]
                if action["stage"] != "landed" and re.search(
                    r"\b(?:merged|landed|integrated|shipped)\b", text, re.I
                ):
                    raise ValueError(
                        "Do not treat participation or open work as integration."
                    )
                if {e["kind"] for e in action["actions"]} == {"review"} and re.search(
                    r"\b(?:implemented|authored|built|added|fixed|wrote)\b", text, re.I
                ):
                    raise ValueError("Report the review only.")
        return result


agent = Agent(
    deps_type=Investigation,
    output_type=Draft,
    name="whatshipped",
    retries=2,
    tool_timeout=5,
    end_strategy="early",
)


async def available(ctx, definition):
    section = definition.name.removeprefix("read_")
    if any(section in parts for parts in ctx.deps.records.values()):
        return definition
    return None


@agent.tool(prepare=available)
async def read_activity(ctx: RunContext[Investigation], ids: list[int]):
    """Read the primary dated actions (A refs) and supporting PR or author context for item numbers."""
    return ctx.deps.read("activity", ids)


@agent.tool(prepare=available)
async def read_tickets(ctx: RunContext[Investigation], ids: list[int]):
    """Get linked issue intent and state (T refs). Supply item numbers, never GitHub issue numbers."""
    return ctx.deps.read("tickets", ids)


@agent.tool(prepare=available)
async def read_discussion(ctx: RunContext[Investigation], ids: list[int]):
    """Read dated PR reviews, comments and issue history (D refs) for selected items."""
    return ctx.deps.read("discussion", ids)


@agent.tool(prepare=available)
async def read_plan(ctx: RunContext[Investigation], ids: list[int]):
    """Inspect the public, accepted milestone criteria (M refs) attached to selected items."""
    return ctx.deps.read("plan", ids)


@agent.tool(prepare=available)
async def read_delivery(ctx: RunContext[Investigation], ids: list[int]):
    """Inspect exact-commit workflow and production observations (R refs). An empty list means unknown."""
    return ctx.deps.read("delivery", ids)


@agent.output_validator
async def check_output(ctx: RunContext[Investigation], draft: Draft) -> Draft:
    try:
        ctx.deps.checked(draft)
    except ValueError as exc:
        raise ModelRetry(
            f"{exc} Rewrite with plain action verbs. Remove PR numbers, handles, status terms (including verified, passed, merged, deployed, released, completed), and URLs from ALL text including closing. Leave status to the host. Cite exact refs."
        ) from None
    return draft


@asynccontextmanager
async def provider(editor):
    if isinstance(editor, Model):
        yield editor
        return
    if not editor.key:
        raise ValueError("DeepSeek key missing")
    async with AsyncOpenAI(
        api_key=editor.key,
        base_url="https://api.deepseek.com",
        timeout=42,
        max_retries=0,
    ) as client:
        yield OpenAIChatModel(
            editor.selected,
            provider=DeepSeekProvider(openai_client=client),
            settings={
                "extra_body": {"thinking": {"type": "disabled"}},
                "max_tokens": 3600,
                "temperature": 0.1,
            },
        )


async def investigate(editor, deps, instructions):
    async with asyncio.timeout(75), provider(editor) as model:
        run = await agent.run(
            deps.manifest(),
            deps=deps,
            model=model,
            instructions=instructions,
            usage_limits=UsageLimits(
                request_limit=7, tool_calls_limit=12, total_tokens_limit=60000
            ),
        )
    result = deps.checked(run.output)
    result["trace"] = deps.trace
    result["receipts"] = [
        dict(
            purpose="Report agent",
            mode="generated",
            receipt=dict(
                model=m.model_name,
                id=m.provider_response_id,
                tokens=m.usage.total_tokens,
                status=200 if m.provider_response_id else None,
            ),
        )
        for m in run.new_messages()
        if isinstance(m, ModelResponse)
    ]
    return result


def compose(view, db, editor, items, supplemental, decisions):
    names, instructions = evidence.instructions(view["audience"])
    context = dict(
        repo=view["repo"],
        branch=view["branch"],
        time_zone=view["zone"],
        period=view["period"],
        scope=view["scope"],
        audience=view["audience"],
        contributor=view["contributor"]
        or (view["viewer"] if view["scope"] == "mine" else None),
        objective=view["goal"]["objective"],
        coverage=supplemental.get("coverage", {}),
    )
    records = evidence.catalog(view, items, supplemental)
    info = dict(
        runtime="Pydantic AI",
        skills=names,
        skillVersion=digest(instructions)[:12],
        coverage=context["coverage"],
        trace=[],
        excluded=0,
    )
    for item in items:
        n = item["number"]
        facts = records[n]
        item["checks"] = [
            dict(label=v["label"], url=v["url"], at=v["at"])
            for v in facts.get("delivery", [])
        ]
        reason = decisions.get(item["fingerprint"])
        if reason:
            item.update(
                dispute=reason,
                detail="",
                category="Other",
                title="Source activity under review",
            )
            del records[n]
            info["excluded"] += 1
    if not records:
        return None, False, [], info
    if len(records) > BATCH_SIZE * MAX_BATCHES:
        view["alerts"].append(
            "Report research budget exceeded. Choose a day or a contributor."
        )
        return None, False, [], info
    # Hash only the selected records. A new snapshot with identical evidence reuses the analysis.
    batches, receipts = [], []
    numbers = list(records)
    for i in range(0, len(numbers), BATCH_SIZE):
        subset = {n: records[n] for n in numbers[i : i + BATCH_SIZE]}
        key = "agent/" + digest(
            [
                PROTOCOL,
                instructions,
                view["sync"]["model"],
                context,
                subset,
                info["excluded"],
            ]
        )
        part = store.get(db, key) if db is not None else None
        if part is None:
            if editor is None:
                return None, True, [], info
            try:
                deps = Investigation(subset, context)
                part = asyncio.run(investigate(editor, deps, instructions))
            except (
                AgentRunError,
                OpenAIError,
                TimeoutError,
                ValueError,
                ConnectionError,
            ) as exc:
                info["trace"].extend(deps.trace)
                view["alerts"].append(
                    f"Report agent unavailable · {type(exc).__name__}"
                )
                return None, False, receipts, info
            if db is not None:
                with db:
                    store.put(db, key, part)
            receipts.extend(part["receipts"])
        else:
            receipts.extend(dict(v, mode="cached") for v in part["receipts"])
        info["trace"].extend(part["trace"])
        batches.append(part)
    # Keep highlights short. No ungrounded second pass over generated summaries.
    return (
        dict(
            overview=batches[0]["overview"],
            overviewCitations=batches[0]["overviewCitations"],
            closing=batches[-1]["closing"],
            closingCitations=batches[-1]["closingCitations"],
            items={k: v for b in batches for k, v in b["items"].items()},
        ),
        False,
        receipts,
        info,
    )
